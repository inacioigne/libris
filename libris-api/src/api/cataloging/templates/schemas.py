from pydantic import AwareDatetime, BaseModel, ConfigDict, Field

class Template(BaseModel):
    id: str
    name: str
    version: int
    resource_class: str
    ontology: str
    status: str
    sections: list