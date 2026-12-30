"""Tài khoản và hồ sơ người khám (hợp đồng mục 8.2)."""

from typing import Annotated, Any, ClassVar, Literal

from pydantic import StringConstraints

from app.enums import Gender, OtpPurpose, Relation, Role
from app.schemas.base import (
    BhytNumber,
    DateStr,
    Email,
    FullName,
    Iso,
    NewPassword,
    Password,
    PatchModel,
    Phone,
    RequestModel,
    ResponseModel,
)

OtpCode = Annotated[str, StringConstraints(pattern=r"^[0-9]{6}$")]


class MeOut(ResponseModel):
    id: str
    email: str
    full_name: str
    phone_masked: str | None
    role: Role
    doctor_id: str | None
    booking_locked_until: Iso | None
    ai_consent: bool
    unread_notifications: int
    google_linked: bool
    must_change_password: bool
    home_path: str


class RegisterIn(RequestModel):
    full_name: FullName
    email: Email
    phone: Phone
    password: NewPassword
    consent: Literal[True]
    health_consent: Literal[True]


class SendOtpIn(RequestModel):
    email: Email
    purpose: OtpPurpose


class OtpSent(ResponseModel):
    email: str
    expires_in: int
    resend_after: int


class VerifyOtpIn(RequestModel):
    email: Email
    purpose: OtpPurpose
    code: OtpCode
    remember: bool = False


class VerifyOtpOut(ResponseModel):
    me: MeOut | None
    reset_token: str | None


class LoginIn(RequestModel):
    email: Email
    password: Password
    remember: bool


class StaffLoginIn(RequestModel):
    email: Email
    password: Password


class ResetPasswordIn(RequestModel):
    reset_token: Annotated[str, StringConstraints(min_length=1, max_length=500)]
    new_password: NewPassword


class GoogleSignup(ResponseModel):
    email: str
    full_name: str


class GoogleState(ResponseModel):
    enabled: bool
    signup: GoogleSignup | None


class GoogleCompleteIn(RequestModel):
    full_name: FullName
    phone: Phone
    consent: Literal[True]
    health_consent: Literal[True]


class MeEnvelope(ResponseModel):
    me: MeOut


class CurrentMe(ResponseModel):
    me: MeOut | None
    server_now: Iso


class UpdateMeIn(PatchModel):
    nullable: ClassVar[frozenset[str]] = frozenset({"phone"})

    full_name: FullName | None = None
    phone: Phone | None = None


class ChangePasswordIn(RequestModel):
    current_password: Password
    new_password: NewPassword


class AiConsentIn(RequestModel):
    accepted: bool


class ExportOut(ResponseModel):
    account: dict[str, Any]
    consents: list[dict[str, Any]]
    patients: list[dict[str, Any]]
    appointments: list[dict[str, Any]]
    reviews: list[dict[str, Any]]
    conversations: list[dict[str, Any]]


class PatientOut(ResponseModel):
    id: str
    full_name: str
    relation: Relation
    dob: DateStr
    age: int
    gender: Gender
    phone_masked: str | None
    bhyt_masked: str | None
    upcoming_count: int


class PatientList(ResponseModel):
    items: list[PatientOut]
    limit: int


class PatientCreate(RequestModel):
    full_name: FullName
    relation: Relation
    dob: DateStr
    gender: Gender
    phone: Phone | None = None
    bhyt_number: BhytNumber | None = None


class PatientUpdate(PatchModel):
    nullable: ClassVar[frozenset[str]] = frozenset({"phone", "bhyt_number"})

    full_name: FullName | None = None
    relation: Relation | None = None
    dob: DateStr | None = None
    gender: Gender | None = None
    phone: Phone | None = None
    bhyt_number: BhytNumber | None = None


class DeleteAccountIn(RequestModel):
    password: Annotated[str, StringConstraints(min_length=1, max_length=128)]
