"""Select the configured ``ObjectStore`` implementation.

Kept as a single-function module so tests can monkeypatch the result
without importing the heavy adapters themselves.
"""

from __future__ import annotations

import logging
from functools import lru_cache

from app.application.drive.ports import ObjectStore
from app.config import get_settings
from app.infrastructure.storage.local import LocalFilesystemObjectStore

logger = logging.getLogger(__name__)


@lru_cache
def build_object_store() -> ObjectStore:
    settings = get_settings()
    backend = (settings.storage_backend or "local").lower()

    if backend == "s3":
        if not settings.s3_bucket:
            logger.warning(
                "storage.s3.misconfigured — falling back to local",
                extra={"reason": "s3_bucket unset"},
            )
            return LocalFilesystemObjectStore(settings.storage_local_root)
        from app.infrastructure.storage.s3 import S3ObjectStore

        return S3ObjectStore(
            bucket=settings.s3_bucket,
            region=settings.s3_region,
            endpoint_url=settings.s3_endpoint_url,
            access_key_id=settings.s3_access_key_id,
            secret_access_key=settings.s3_secret_access_key,
            prefix=settings.s3_prefix,
        )

    if backend != "local":
        logger.warning(
            "storage.unknown_backend — falling back to local",
            extra={"configured": backend},
        )
    return LocalFilesystemObjectStore(settings.storage_local_root)
