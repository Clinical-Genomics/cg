from pydantic import BaseModel


class ApplyLabPrepMethodRequest(BaseModel):
    method_name: str
    sample_internal_ids: list[str]
