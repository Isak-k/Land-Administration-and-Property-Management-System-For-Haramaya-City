"""Canonical, seeded role codes.

The backend is the source of truth for role identity. These codes are seeded as
system ``Role`` rows (``is_system=True``) and are the vocabulary the frontend
must map to. Display names live in the database and may be localised later; the
codes themselves are stable identifiers and must not be renamed.

Import-safe: this module depends only on Django, not on ``accounts.models``, so
it can be used by permission classes and serializers without import cycles.
"""

from django.db import models


class RoleCode(models.TextChoices):
    ADMINISTRATOR = "ADMINISTRATOR", "Administrator"
    MANAGER = "MANAGER", "Manager"
    REGISTRATION_OFFICER = "REGISTRATION_OFFICER", "Registration Officer"
    CADASTRAL_SURVEYOR = "CADASTRAL_SURVEYOR", "Cadastral Surveyor"
    APPLICANT = "APPLICANT", "Applicant"
