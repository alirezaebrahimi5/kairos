"""Object store backed by any S3-compatible service.

Works against AWS S3, MinIO, Cloudflare R2 and Wasabi — the operator
only needs to set ``S3_ENDPOINT_URL`` when targeting a non-AWS provider.

``boto3`` is loaded lazily so installs that stick with the local adapter
never pay the import cost.
"""

from __future__ import annotations

import asyncio
import hashlib
import logging
from typing import Any, AsyncIterator
from uuid import UUID

from app.application.drive.ports import ObjectStore, StoredObject

logger = logging.getLogger(__name__)


def _import_boto() -> Any:  # noqa: ANN401 — deliberately untyped
    try:
        import boto3  # type: ignore[import-not-found]
    except ImportError as err:  # pragma: no cover — only hit when misconfigured
        raise RuntimeError(
            "The S3 object store requires ``boto3``. Install with "
            "``uv add boto3`` or switch ``STORAGE_BACKEND`` back to "
            "``local``."
        ) from err
    return boto3


class S3ObjectStore(ObjectStore):
    def __init__(
        self,
        *,
        bucket: str,
        region: str | None = None,
        endpoint_url: str | None = None,
        access_key_id: str | None = None,
        secret_access_key: str | None = None,
        prefix: str = "drive/",
    ) -> None:
        boto3 = _import_boto()
        self._bucket = bucket
        self._prefix = prefix.rstrip("/") + "/" if prefix else ""
        self._client = boto3.client(
            "s3",
            region_name=region,
            endpoint_url=endpoint_url,
            aws_access_key_id=access_key_id,
            aws_secret_access_key=secret_access_key,
        )

    def _key(self, space_id: UUID, item_id: UUID, filename: str) -> str:
        return f"{self._prefix}{space_id}/{item_id}/{filename}"

    async def put(
        self,
        *,
        space_id: UUID,
        item_id: UUID,
        data: bytes,
        mime_type: str,
        filename: str,
    ) -> StoredObject:
        checksum = hashlib.sha256(data).hexdigest()
        key = self._key(space_id, item_id, filename)

        def _put() -> None:
            self._client.put_object(
                Bucket=self._bucket,
                Key=key,
                Body=data,
                ContentType=mime_type,
                Metadata={"checksum-sha256": checksum},
            )

        await asyncio.to_thread(_put)
        return StoredObject(
            storage_key=key,
            size_bytes=len(data),
            checksum_sha256=checksum,
            mime_type=mime_type,
        )

    async def stream(self, storage_key: str) -> AsyncIterator[bytes]:
        def _get() -> bytes:
            obj = self._client.get_object(Bucket=self._bucket, Key=storage_key)
            return obj["Body"].read()

        payload = await asyncio.to_thread(_get)

        async def _iter() -> AsyncIterator[bytes]:
            chunk_size = 64 * 1024
            for i in range(0, len(payload), chunk_size):
                yield payload[i : i + chunk_size]

        return _iter()

    async def get_bytes(self, storage_key: str) -> bytes:
        def _get() -> bytes:
            obj = self._client.get_object(Bucket=self._bucket, Key=storage_key)
            return obj["Body"].read()

        return await asyncio.to_thread(_get)

    async def delete(self, storage_key: str) -> None:
        def _del() -> None:
            try:
                self._client.delete_object(Bucket=self._bucket, Key=storage_key)
            except Exception:  # noqa: BLE001 — never fail a domain delete
                logger.warning("storage.s3.delete.failed", extra={"key": storage_key})

        await asyncio.to_thread(_del)

    async def presign_upload_url(
        self,
        *,
        space_id: UUID,
        item_id: UUID,
        filename: str,
        mime_type: str,
        expires_in_seconds: int = 900,
    ) -> str | None:
        key = self._key(space_id, item_id, filename)

        def _presign() -> str:
            return self._client.generate_presigned_url(
                ClientMethod="put_object",
                Params={
                    "Bucket": self._bucket,
                    "Key": key,
                    "ContentType": mime_type,
                },
                ExpiresIn=expires_in_seconds,
                HttpMethod="PUT",
            )

        return await asyncio.to_thread(_presign)
