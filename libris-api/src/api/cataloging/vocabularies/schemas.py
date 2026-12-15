from pydantic import BaseModel


class VocabularySummary(BaseModel):
    id: str
    label: str
    scheme_uri: str


class VocabularyList(BaseModel):
    items: list[VocabularySummary]


class VocabularyConceptOption(BaseModel):
    uri: str
    code: str | None
    label: str
    label_lang: str | None
    status: str


class VocabularyConceptList(BaseModel):
    items: list[VocabularyConceptOption]
    limit: int
    offset: int
    has_more: bool
