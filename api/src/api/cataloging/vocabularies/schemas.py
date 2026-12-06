from pydantic import BaseModel


class VocabularySummary(BaseModel):
    id: str
    label: str
    scheme_uri: str


class VocabularyList(BaseModel):
    items: list[VocabularySummary]
