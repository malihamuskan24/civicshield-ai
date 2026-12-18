import uuid

from pydantic import BaseModel, ConfigDict


class CitizenRegister(BaseModel):
    email: str
    full_name: str
    password: str


class CitizenLogin(BaseModel):
    email: str
    password: str


class CitizenToken(BaseModel):
    access_token: str
    token_type: str = "bearer"


class CitizenOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    email: str
    full_name: str
