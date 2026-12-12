"""Test settings.

Tests must never run against production data. ``DATABASE_URL`` is expected to
point at an isolated PostGIS database (created by CI or a local emulator).
"""

from .base import *  # noqa: F401,F403

DEBUG = False

# Fast, non-secret hashing is acceptable for the test suite only.
PASSWORD_HASHERS = ["django.contrib.auth.hashers.MD5PasswordHasher"]

# Deterministic, small page size keeps pagination tests cheap.
REST_FRAMEWORK = {**REST_FRAMEWORK, "PAGE_SIZE": 10}  # noqa: F405
