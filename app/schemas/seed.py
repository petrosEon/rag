from pydantic import BaseModel


class SeedResponse(BaseModel):
    users_created: int
    documents_indexed: int
