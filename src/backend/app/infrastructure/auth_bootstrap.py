"""Bootstrap a predictable admin user from environment variables.

Kairos is intended to be self-hostable with a single ``.env`` file. When
``AUTH_ENABLED=true`` there must be *at least one* account that can log
in — otherwise a fresh deployment has no way to authenticate. This
module ensures that invariant.

Behaviour:

* If ``KAIROS_ADMIN_EMAIL`` and ``KAIROS_ADMIN_PASSWORD`` are both set
  and the email has no row in ``users`` yet, the account is created.
* If the email *does* exist but its password hash no longer matches the
  configured one, we rehash + persist so the operator can rotate the
  admin password simply by redeploying with a new env value.
* Otherwise this is a strict no-op.

This runs once on boot from ``main.py``'s lifespan and is safe to call
again at any time.
"""

from __future__ import annotations

import logging

from app.application.auth.passwords import hash_password, verify_password
from app.domain.auth.entities import User, normalize_email
from app.domain.shared.ids import new_id
from app.infrastructure.unit_of_work import sqlalchemy_uow_factory

logger = logging.getLogger(__name__)


async def bootstrap_admin_user(
    *,
    email: str | None,
    password: str | None,
    display_name: str = "Admin",
) -> None:
    if not email or not password:
        return

    normalized = normalize_email(email)

    async with sqlalchemy_uow_factory() as uow:
        existing = await uow.users.get_by_email(normalized)
        if existing is None:
            user = User.create(
                id=new_id(),
                email=normalized,
                password_hash=hash_password(password),
                name=display_name,
            )
            await uow.users.add(user)
            await uow.commit()
            logger.info("auth.bootstrap.admin_created", extra={"email": normalized})
            return

        # Account exists — opportunistically sync password + name so env
        # changes roll forward without manual intervention.
        changed = False
        if not verify_password(password, existing.password_hash):
            existing.password_hash = hash_password(password)
            changed = True
        if display_name and existing.name != display_name:
            existing.name = display_name
            changed = True
        if changed:
            await uow.users.update(existing)
            await uow.commit()
            logger.info("auth.bootstrap.admin_synced", extra={"email": normalized})
