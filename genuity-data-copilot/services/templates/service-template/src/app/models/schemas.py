from pydantic import BaseModel

class InputSchema(BaseModel):
    data: str

class OutputSchema(BaseModel):
    result: str
