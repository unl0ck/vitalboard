from datetime import datetime
from typing import Annotated, Any
from uuid import UUID

from pydantic import AfterValidator, BaseModel, ConfigDict, Field, StringConstraints

from vitalboard.config import get_settings

Username = Annotated[
    str,
    StringConstraints(
        strip_whitespace=True, to_lower=True, pattern=r"^[a-zA-Z0-9][a-zA-Z0-9._-]{1,39}$"
    ),
]
DisplayName = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=80)]


def _check_password(value: str) -> str:
    minimum = get_settings().min_password_length
    if len(value) < minimum:
        raise ValueError(f"Das Passwort braucht mindestens {minimum} Zeichen")
    return value


# Länge schlägt Sonderzeichen-Regeln (NIST SP 800-63B).
NewPassword = Annotated[str, Field(max_length=256), AfterValidator(_check_password)]
Password = Annotated[str, Field(min_length=1, max_length=256)]


class Out(BaseModel):
    model_config = ConfigDict(from_attributes=True)


class AppConfig(BaseModel):
    passkeys: bool
    # Noch kein Konto: Die Startseite legt dann das erste an.
    setup: bool
    min_password_length: int


class SetupIn(BaseModel):
    username: Username
    display_name: DisplayName
    password: NewPassword


class LoginIn(BaseModel):
    username: Annotated[str, Field(max_length=80)]
    password: Password


class Preferences(BaseModel):
    pinned: Annotated[list[Annotated[str, Field(max_length=60)]], Field(max_length=60)] | None = (
        None
    )


class MeOut(Out):
    username: str
    display_name: str
    is_admin: bool
    preferences: Preferences


class MeUpdate(BaseModel):
    display_name: DisplayName | None = None
    preferences: Preferences | None = None


class PasswordChange(BaseModel):
    current_password: Password
    new_password: NewPassword


class PasswordConfirm(BaseModel):
    password: Password


class SessionOut(Out):
    id: UUID
    user_agent: str
    created_at: datetime
    last_seen_at: datetime
    current: bool = False


class PasskeyOut(Out):
    id: UUID
    name: str
    created_at: datetime
    last_used_at: datetime | None


class PasskeyOptions(BaseModel):
    flow_id: UUID
    options: dict[str, Any]


class PasskeyLoginIn(BaseModel):
    flow_id: UUID
    credential: dict[str, Any]


class PasskeyRegisterIn(PasskeyLoginIn):
    name: DisplayName


class InviteToken(BaseModel):
    token: Annotated[str, Field(max_length=100)]


class InviteInfo(BaseModel):
    # Gesetzt, wenn der Link ein Passwort zurücksetzt statt ein Konto anzulegen.
    username: str | None


class InviteAccept(InviteToken):
    # Nur bei neuen Konten nötig.
    username: Username | None = None
    display_name: DisplayName | None = None
    password: NewPassword


class InviteCreate(BaseModel):
    note: Annotated[str, Field(max_length=80)] = ""
    is_admin: bool = False


class InviteLink(BaseModel):
    url: str
    expires_at: datetime


class InviteOut(Out):
    id: UUID
    note: str
    is_admin: bool
    created_at: datetime
    expires_at: datetime


class UserOut(Out):
    id: int
    username: str
    display_name: str
    is_admin: bool
    is_active: bool
    created_at: datetime
    last_seen_at: datetime | None = None
    is_me: bool = False


class UserUpdate(BaseModel):
    is_admin: bool | None = None
    is_active: bool | None = None
