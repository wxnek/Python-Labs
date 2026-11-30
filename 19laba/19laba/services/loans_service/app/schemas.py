from datetime import date, timedelta
from pydantic import BaseModel, ConfigDict, Field, model_validator


class LoanCreate(BaseModel):
    reader_id: int = Field(gt=0)
    book_id: int = Field(gt=0)
    due_date: date = Field(default_factory=lambda: date.today() + timedelta(days=14))

    @model_validator(mode="after")
    def due_date_must_not_be_in_past(self):
        if self.due_date < date.today():
            raise ValueError("Дата возврата не может быть в прошлом")
        return self


class LoanOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    reader_id: int
    reader_name: str
    book_id: int
    book_title: str
    issue_date: date
    due_date: date
    return_date: date | None
    status: str
    event_published: bool
