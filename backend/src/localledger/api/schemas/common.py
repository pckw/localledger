from pydantic import BaseModel, ConfigDict


class ApiModel(BaseModel):
    model_config = ConfigDict(from_attributes=True)


class ErrorResponse(ApiModel):
    """Body of all error responses (messages are German, for display)."""

    detail: str
    problems: list[str] = []


class CountResponse(ApiModel):
    count: int
