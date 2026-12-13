"""Test settings.

Tests must never run against production data. The ``DB_*`` variables are
expected to point at an isolated PostGIS database (created by CI or a local
emulator).
"""

from pathlib import Path
from tempfile import gettempdir

from .base import *  # noqa: F401,F403

DEBUG = False

MEDIA_ROOT = Path(gettempdir()) / "haramaya_test_media"
PRIVATE_MEDIA_ROOT = Path(gettempdir()) / "haramaya_test_private"

# Fast, non-secret hashing is acceptable for the test suite only.
PASSWORD_HASHERS = ["django.contrib.auth.hashers.MD5PasswordHasher"]

# Deterministic, small page size keeps pagination tests cheap.
# Effectively disable the login throttle so repeated logins in tests never trip
# it. Merge (rather than replace) the base rates so every scope stays defined.
REST_FRAMEWORK = {  # noqa: F405
    **REST_FRAMEWORK,  # noqa: F405
    "PAGE_SIZE": 10,
    "DEFAULT_THROTTLE_RATES": {
        **REST_FRAMEWORK["DEFAULT_THROTTLE_RATES"],  # noqa: F405
        "login": "100000/min",
    },
}
