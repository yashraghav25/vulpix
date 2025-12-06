from app.models.schemas import InputSchema, OutputSchema

def process_request(payload: InputSchema) -> OutputSchema:
    # Business logic here
    return OutputSchema(result="success")
