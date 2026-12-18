"""Compatibilidade da exportação LOC distribuída e dos binds BIBFRAME."""
import hashlib
import os
import unittest
from pathlib import Path

from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from api.cataloging.vocabularies.import_vocabulary import read_vocabulary
from api.cataloging.vocabularies.import_vocabulary import import_vocabulary
from api.database import engine, get_session
from api.main import app


API_ROOT = Path(__file__).resolve().parents[2]
VOCABULARY = API_ROOT / "cataloging_profiles/vocabularies/relators.madsrdf.ttl"
SCHEME = "http://id.loc.gov/vocabulary/relators"


class LocRelatorsDistributionTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.concepts, cls.warnings = read_vocabulary(VOCABULARY.read_bytes(), SCHEME)
        cls.by_code = {concept["code"]: concept for concept in cls.concepts}

    def test_distributed_export_is_readable_and_scoped(self):
        self.assertEqual(self.warnings, [])
        self.assertEqual(len(self.concepts), 271)
        self.assertEqual(sum(c["status"] == "active" for c in self.concepts), 268)
        self.assertEqual(sum(c["status"] == "deprecated" for c in self.concepts), 3)
        self.assertTrue(all(c["uri"].startswith(SCHEME + "/") for c in self.concepts))

    def test_representative_codes_preserve_source_identity_and_labels(self):
        expected = {
            "aut": "Author", "edt": "Editor", "trl": "Translator",
            "ill": "Illustrator", "pht": "Photographer", "ctb": "Contributor",
            "com": "Compiler", "cre": "Creator", "ths": "Thesis advisor",
            "dgg": "Degree granting institution", "pbl": "Publisher",
        }
        for code, label in expected.items():
            with self.subTest(code=code):
                concept = self.by_code[code]
                self.assertEqual(concept["uri"], f"{SCHEME}/{code}")
                self.assertEqual(concept["status"], "active")
                self.assertEqual(concept["labels"]["und"]["preferred"], label)

    def test_export_label_language_and_profile_template_lookup(self):
        languages = {language for c in self.concepts for language in c["labels"]}
        self.assertEqual(languages, {"und"})
        profile = (API_ROOT / "cataloging_profiles/work/profiles/bibframe-work-default/2.0.0.json").read_text()
        template = (API_ROOT / "cataloging_profiles/work/templates/work-monograph/1.0.0.json").read_text()
        self.assertIn('"id": "loc-relators"', profile)
        self.assertIn('"bind": "roles"', template)
        self.assertIn('"component": "vocabulary-autocomplete"', template)


@unittest.skipUnless(os.getenv("LIBRIS_TEST_DATABASE") == "1", "requer PostgreSQL de teste migrado")
class LocRelatorsEndpointTest(unittest.TestCase):
    def setUp(self):
        self.connection = engine.connect()
        self.transaction = self.connection.begin()
        self.session = Session(bind=self.connection)
        data = VOCABULARY.read_bytes()
        concepts, _ = read_vocabulary(data, SCHEME)
        import_vocabulary(self.session, "loc-relators", "1.0.0", "Papéis de contribuição",
                          SCHEME, "local-test-fixture", hashlib.sha256(data).hexdigest(), concepts)
        app.dependency_overrides[get_session] = lambda: self.session
        self.client = TestClient(app)

    def tearDown(self):
        app.dependency_overrides.clear()
        self.session.close()
        self.transaction.rollback()
        self.connection.close()

    def test_listing_search_and_resolve_keep_loc_concept_contract(self):
        listing = self.client.get("/vocabularies")
        self.assertEqual(listing.status_code, 200)
        self.assertIn({"id": "loc-relators", "label": "Papéis de contribuição", "scheme_uri": SCHEME},
                      listing.json()["items"])

        search_url = "/vocabularies/loc-relators/concepts"
        for term, code, label in (("aut", "aut", "Author"), ("translator", "trl", "Translator")):
            response = self.client.get(search_url, params={"version": "1.0.0", "q": term, "lang": "pt-BR"})
            self.assertEqual(response.status_code, 200)
            item = next(item for item in response.json()["items"] if item["code"] == code)
            self.assertEqual(item["uri"], f"{SCHEME}/{code}")
            self.assertEqual((item["label"], item["label_lang"], item["status"]), (label, "und", "active"))

        uri = f"{SCHEME}/aut"
        resolved = self.client.get(f"{search_url}/resolve", params={"version": "1.0.0", "uri": uri, "lang": "pt-BR"})
        self.assertEqual(resolved.json(), {"uri": uri, "code": "aut", "label": "Author",
                                           "label_lang": "und", "status": "active"})
        self.assertEqual(self.client.get(f"{search_url}/resolve", params={"version": "1.0.0",
                                                                          "uri": f"{SCHEME}/missing"}).status_code, 404)


if __name__ == "__main__":
    unittest.main()
