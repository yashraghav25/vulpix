from pydantic import BaseModel

class ProcessRequest(BaseModel):
    dataset_url: str
    user_id: str
    user_specification: str
