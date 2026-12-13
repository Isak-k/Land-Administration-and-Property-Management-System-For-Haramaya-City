"""Seed the five canonical system roles.

Idempotent: ``get_or_create`` keyed on the immutable ``code``. This is an
additive data migration; no existing migration is modified. The reverse is
intentionally a no-op so roles referenced by accounts are never deleted.
"""

from django.db import migrations

SYSTEM_ROLES = [
    ("ADMINISTRATOR", "Administrator"),
    ("MANAGER", "Manager"),
    ("REGISTRATION_OFFICER", "Registration Officer"),
    ("CADASTRAL_SURVEYOR", "Cadastral Surveyor"),
    ("APPLICANT", "Applicant"),
]


def seed_roles(apps, schema_editor):
    Role = apps.get_model("accounts", "Role")
    for code, name in SYSTEM_ROLES:
        Role.objects.get_or_create(code=code, defaults={"name": name, "is_system": True})


def unseed_roles(apps, schema_editor):
    # Never delete roles on rollback; accounts may reference them.
    pass


class Migration(migrations.Migration):
    dependencies = [
        ("accounts", "0001_initial"),
    ]

    operations = [
        migrations.RunPython(seed_roles, unseed_roles),
    ]
