from typing import Annotated

from pydantic import BaseModel, ConfigDict, StringConstraints

AreaName = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=100)]


class AreaWrite(BaseModel):
    name: AreaName


class AreaRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    name: str
    employee_count: int = 0
