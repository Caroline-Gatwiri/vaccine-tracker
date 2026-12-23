from datetime import date, datetime
from typing import Annotated, Literal
from zoneinfo import ZoneInfo

from pydantic import BaseModel, EmailStr, Field, StringConstraints, field_validator
from app.engine import add_months

Name = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=100)]

# "Today" for the date of birth check is today in Kenya, not on the server
KENYA_TZ = ZoneInfo("Africa/Nairobi")


def check_not_future(value: date) -> date:
    if value > datetime.now(KENYA_TZ).date():
        raise ValueError("Date of birth cannot be in the future")
    return value

MAX_AGE_MONTHS = 60  # scope: birth to 59 months


def check_child_dob(value: date) -> date:
    check_not_future(value)
    if add_months(value, MAX_AGE_MONTHS) <= datetime.now(KENYA_TZ).date():
        raise ValueError("This app covers children from birth to 59 months")
    return value

# ---- accounts ----
class RegisterIn(BaseModel):
    full_name: Name
    email: EmailStr
    password: str = Field(min_length=8, max_length=128)


class LoginIn(BaseModel):
    email: EmailStr
    password: str = Field(min_length=1, max_length=128)
    role: Literal["parent", "provider"]


class TokenOut(BaseModel):
    access_token: str
    token_type: str = "bearer"
    role: str


class UserOut(BaseModel):
    user_id: int
    full_name: str
    email: str
    role: str
    facility_id: int | None = None


# ---- children ----
class ChildIn(BaseModel):
    name: Name
    date_of_birth: date
    sex: Literal["female", "male"] | None = None
    regional_vaccines_enabled: bool = False

    @field_validator("date_of_birth")
    @classmethod
    def dob_not_future(cls, value: date) -> date:
            return check_child_dob(value)


class ChildUpdate(BaseModel):
    name: Name | None = None
    date_of_birth: date | None = None
    sex: Literal["female", "male"] | None = None
    regional_vaccines_enabled: bool | None = None

    @field_validator("name", "regional_vaccines_enabled")
    @classmethod
    def not_null(cls, value):
        if value is None:
            raise ValueError("This field cannot be null")
        return value

    @field_validator("date_of_birth")
    @classmethod
    def dob_ok(cls, value):
        if value is None:
            raise ValueError("This field cannot be null")
        return check_child_dob(value)


class ChildOut(BaseModel):
    child_id: int
    name: str
    date_of_birth: date
    sex: str | None = None
    country_code: str
    regional_vaccines_enabled: bool
    created_at: datetime
