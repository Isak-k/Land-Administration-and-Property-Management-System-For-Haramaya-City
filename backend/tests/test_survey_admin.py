"""Survey admin governance (Phase 3 remediation — L4 + final hardening).

The Django admin must not become an unaudited side door around the workflow and
audit protections: every survey-task field is read-only and create/change/delete
are denied, so scheduling, reassignment and lifecycle moves go through the
audited API + workflow service. GIS files cannot be added, replaced or deleted
through the inline or the standalone admin. Listing, searching, filtering and
viewing remain available for inspection.
"""

import pytest
from django.contrib.admin.sites import AdminSite
from django.test import RequestFactory

from apps.accounts.roles import RoleCode
from apps.surveying.admin import GISFileAdmin, GISFileInline, SurveyTaskAdmin
from apps.surveying.models import GISFile, SurveyTask
from tests.helpers import make_user_for_role


def _staff_request():
    """A request carrying a staff/superuser, as the admin permission checks need."""
    request = RequestFactory().get("/")
    request.user = make_user_for_role(
        RoleCode.ADMINISTRATOR,
        email="admin.verify@example.com",
        is_staff=True,
        is_superuser=True,
    )
    return request


@pytest.mark.django_db
def test_survey_task_admin_denies_add_change_delete():
    admin = SurveyTaskAdmin(SurveyTask, AdminSite())
    request = _staff_request()

    # Tasks are created through the audited API, never the admin.
    assert admin.has_add_permission(request) is False
    # Editing (scheduling/reassignment/lifecycle) is denied for both the
    # list-level and object-level checks, so no change form is writable.
    assert admin.has_change_permission(request) is False
    assert admin.has_change_permission(request, obj=None) is False
    assert admin.has_delete_permission(request) is False
    assert admin.has_delete_permission(request, obj=None) is False


@pytest.mark.django_db
def test_survey_task_admin_fields_are_inspectable():
    admin = SurveyTaskAdmin(SurveyTask, AdminSite())
    request = _staff_request()

    readonly = set(admin.get_readonly_fields(request))
    # Every model field is read-only (inspectable); nothing is editable.
    assert {
        "application",
        "assigned_surveyor",
        "scheduled_date",
        "status",
        "instructions",
        "submitted_at",
        "reviewed_by",
        "reviewed_at",
        "review_remarks",
        "created_at",
        "updated_at",
    } <= readonly
    # Viewing/listing/filtering/searching are preserved for staff inspection.
    assert admin.has_view_permission(request) is True
    assert admin.list_display
    assert admin.list_filter
    assert admin.search_fields


@pytest.mark.django_db
def test_gis_inline_is_inspection_only():
    inline = GISFileInline(SurveyTask, AdminSite())
    request = RequestFactory().get("/")

    assert inline.has_add_permission(request) is False
    assert inline.can_delete is False
    readonly = set(inline.get_readonly_fields(request))
    assert {"file", "file_type", "notes", "uploaded_by"} <= readonly


@pytest.mark.django_db
def test_gis_file_admin_denies_add_change_delete():
    admin = GISFileAdmin(GISFile, AdminSite())
    request = RequestFactory().get("/")

    assert admin.has_add_permission(request) is False
    assert admin.has_change_permission(request) is False
    assert admin.has_delete_permission(request) is False
    assert {"file", "file_type", "notes"} <= set(admin.get_readonly_fields(request))
