"""Storage backends shared across the project."""

from django.conf import settings
from django.core.files.storage import FileSystemStorage


class PrivateFileSystemStorage(FileSystemStorage):
    """Filesystem storage for sensitive files.

    Used for supporting documents, certificates and GIS uploads. Files are
    written under ``PRIVATE_MEDIA_ROOT`` and ``base_url`` is ``None`` so the
    backend never produces a public URL. Files must be streamed to clients
    through an authorization-checked view rather than served directly.
    """

    def __init__(self, **kwargs):
        kwargs.setdefault("location", str(settings.PRIVATE_MEDIA_ROOT))
        kwargs.setdefault("base_url", None)
        super().__init__(**kwargs)


def private_storage():
    """Return the private storage instance.

    Passed as a callable to ``FileField(storage=...)`` so the backend is resolved
    lazily and the same backend is used consistently across models.
    """
    from django.core.files.storage import storages

    return storages["private"]
