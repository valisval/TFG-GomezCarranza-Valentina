from datetime import date

from pydantic import BaseModel, ConfigDict

from app.schemas.balance import BalanceRead


class MeEmployee(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    legajo: str
    first_name: str
    last_name: str
    area: str


class NextHoliday(BaseModel):
    date: date
    name: str
    kind: str
    days_until: int  # 0 = hoy


class MeSummary(BaseModel):
    employee: MeEmployee
    pending_absences: int
    vacation: BalanceRead | None
    next_holiday: NextHoliday | None
    warnings: list[str] = []
