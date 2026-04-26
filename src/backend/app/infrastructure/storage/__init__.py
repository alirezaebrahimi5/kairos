"""Object-store adapters for Drive.

Two concrete backends:

* :class:`LocalFilesystemObjectStore` — the zero-config default.
* :class:`S3ObjectStore` — optional; activated by setting
  ``STORAGE_BACKEND=s3`` and the ``S3_*`` env vars.

Selection happens through :func:`build_object_store`, which the
``dependencies`` module uses to inject the port into use cases.
"""

from app.infrastructure.storage.factory import build_object_store
from app.infrastructure.storage.local import LocalFilesystemObjectStore
from app.infrastructure.storage.s3 import S3ObjectStore

__all__ = [
    "build_object_store",
    "LocalFilesystemObjectStore",
    "S3ObjectStore",
]
