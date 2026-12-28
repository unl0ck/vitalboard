import json
from datetime import timedelta
from uuid import UUID, uuid4

from fastapi import HTTPException
from sqlalchemy import delete, select
from sqlalchemy.ext.asyncio import AsyncSession
from webauthn import (
    generate_authentication_options,
    generate_registration_options,
    options_to_json,
    verify_authentication_response,
    verify_registration_response,
)
from webauthn.helpers import base64url_to_bytes
from webauthn.helpers.exceptions import WebAuthnException
from webauthn.helpers.structs import (
    AuthenticatorSelectionCriteria,
    PublicKeyCredentialDescriptor,
    ResidentKeyRequirement,
    UserVerificationRequirement,
)

from vitalboard.accounts.models import Passkey, PasskeyChallenge, User
from vitalboard.accounts.schemas import PasskeyLoginIn, PasskeyOptions, PasskeyRegisterIn
from vitalboard.accounts.service import now
from vitalboard.config import Settings

CHALLENGE_LIFETIME = timedelta(minutes=5)


def require_available(settings: Settings) -> None:
    if not settings.passkeys_available:
        raise HTTPException(409, "Passkeys brauchen eine HTTPS-Adresse mit Domain")


async def _remember(
    db: AsyncSession, challenge: bytes, options_json: str, user_id: int | None
) -> PasskeyOptions:
    await db.execute(delete(PasskeyChallenge).where(PasskeyChallenge.expires_at < now()))
    flow = PasskeyChallenge(
        id=uuid4(), challenge=challenge, user_id=user_id, expires_at=now() + CHALLENGE_LIFETIME
    )
    db.add(flow)
    return PasskeyOptions(flow_id=flow.id, options=json.loads(options_json))


async def _consume(db: AsyncSession, flow_id: UUID, user_id: int | None) -> bytes:
    challenge: bytes | None = await db.scalar(
        delete(PasskeyChallenge)
        .where(
            PasskeyChallenge.id == flow_id,
            PasskeyChallenge.user_id.is_not_distinct_from(user_id),
            PasskeyChallenge.expires_at > now(),
        )
        .returning(PasskeyChallenge.challenge)
    )
    # Sofort festschreiben: Auch nach einem Fehlversuch ist die Challenge verbraucht.
    await db.commit()
    if challenge is None:
        raise HTTPException(400, "Die Anfrage ist abgelaufen. Bitte noch einmal versuchen.")
    return challenge


async def registration_options(db: AsyncSession, user: User, settings: Settings) -> PasskeyOptions:
    require_available(settings)
    existing = await db.scalars(select(Passkey.credential_id).where(Passkey.user_id == user.id))
    options = generate_registration_options(
        rp_id=settings.rp_id,
        rp_name="Vitalboard",
        user_id=str(user.id).encode(),
        user_name=user.username,
        user_display_name=user.display_name,
        exclude_credentials=[PublicKeyCredentialDescriptor(id=c) for c in existing],
        authenticator_selection=AuthenticatorSelectionCriteria(
            resident_key=ResidentKeyRequirement.REQUIRED,
            user_verification=UserVerificationRequirement.REQUIRED,
        ),
    )
    return await _remember(db, options.challenge, options_to_json(options), user.id)


async def register(
    db: AsyncSession, user: User, data: PasskeyRegisterIn, settings: Settings
) -> Passkey:
    challenge = await _consume(db, data.flow_id, user.id)
    try:
        verified = verify_registration_response(
            credential=data.credential,
            expected_challenge=challenge,
            expected_rp_id=settings.rp_id,
            expected_origin=settings.public_url,
            require_user_verification=True,
        )
    except (WebAuthnException, ValueError, KeyError) as error:
        raise HTTPException(400, "Der Passkey konnte nicht geprüft werden") from error
    passkey = Passkey(
        user_id=user.id,
        credential_id=verified.credential_id,
        public_key=verified.credential_public_key,
        sign_count=verified.sign_count,
        name=data.name,
    )
    db.add(passkey)
    await db.flush()
    await db.refresh(passkey)
    return passkey


async def login_options(db: AsyncSession, settings: Settings) -> PasskeyOptions:
    require_available(settings)
    options = generate_authentication_options(
        rp_id=settings.rp_id, user_verification=UserVerificationRequirement.REQUIRED
    )
    return await _remember(db, options.challenge, options_to_json(options), None)


async def login(db: AsyncSession, data: PasskeyLoginIn, settings: Settings) -> User:
    challenge = await _consume(db, data.flow_id, None)
    denied = HTTPException(401, "Dieser Passkey ist hier nicht bekannt")
    try:
        credential_id = base64url_to_bytes(str(data.credential["id"]))
        passkey = await db.scalar(
            select(Passkey).where(Passkey.credential_id == credential_id).with_for_update()
        )
        if passkey is None or not passkey.user.is_active:
            raise denied
        verified = verify_authentication_response(
            credential=data.credential,
            expected_challenge=challenge,
            expected_rp_id=settings.rp_id,
            expected_origin=settings.public_url,
            credential_public_key=passkey.public_key,
            credential_current_sign_count=passkey.sign_count,
            require_user_verification=True,
        )
    except (WebAuthnException, ValueError, KeyError) as error:
        raise denied from error
    passkey.sign_count = verified.new_sign_count
    passkey.last_used_at = now()
    return passkey.user
