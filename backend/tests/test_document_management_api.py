"""Document Management API: requirements, uploads, review, security and audit.

Exercises the Phase 3 document endpoints end-to-end through the DRF test client
(session auth): role/ownership enforcement, private-storage behaviour, file
validation, verification workflow, terminal-application restrictions and atomic
audit logging.
"""

import threading
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import pytest
from django.conf import settings
from django.core.files.uploadedfile import SimpleUploadedFile
from django.db import connections
from django.test import Client
from django.urls import reverse

from apps.accounts.roles import RoleCode
from apps.applications.models import (
    ApplicationParticipant,
    ApplicationStatus,
    ParticipantRole,
)
from apps.audit.models import ActivityLog
from apps.documents.models import (
    ApplicationDocument,
    DocumentRequirement,
    DocumentVerificationStatus,
    SupportingDocument,
)
from tests.helpers import (
    authenticated_client,
    make_application,
    make_application_type,
    make_user_for_role,
)


# --- helpers ------------------------------------------------------------------


def _make_requirement(**kwargs) -> DocumentRequirement:
    defaults = {"name": "National ID", "code": "ID_CARD"}
    defaults.update(kwargs)
    return DocumentRequirement.objects.create(**defaults)


def _owned_application(owner, **kwargs):
    application = make_application(**kwargs)
    ApplicationParticipant.objects.create(
        application=application,
        person=owner.person,
        participant_role=ParticipantRole.APPLICANT,
        is_primary=True,
    )
    return application


def _upload(
    client,
    application,
    *,
    filename="id.pdf",
    content=b"%PDF-1.4 document-bytes",
    requirement=None,
    title=None,
    content_type="application/pdf",
):
    payload = {
        "application": application.pk,
        "file": SimpleUploadedFile(filename, content, content_type=content_type),
    }
    if title is not None:
        payload["title"] = title
    if requirement is not None:
        payload["document_requirement"] = requirement.pk
    return client.post(reverse("document-list"), payload)


def _private_files() -> set[Path]:
    """Every regular file currently stored under the private media root."""
    root = Path(settings.PRIVATE_MEDIA_ROOT)
    if not root.exists():
        return set()
    return {path for path in root.rglob("*") if path.is_file()}


# --- document requirements ----------------------------------------------------


@pytest.mark.django_db
def test_any_authenticated_user_can_list_requirements():
    _make_requirement()
    applicant = make_user_for_role(RoleCode.APPLICANT)
    response = authenticated_client(applicant).get(reverse("document-requirement-list"))
    assert response.status_code == 200
    body = response.json()
    rows = body["results"] if isinstance(body, dict) else body
    assert len(rows) == 1


@pytest.mark.django_db
def test_requirements_route_is_not_shadowed_by_document_detail():
    # /api/documents/requirements/ must resolve to the requirement list, not the
    # document detail route with pk="requirements".
    _make_requirement(name="Transfer form", code="TRANSFER_FORM")
    officer = make_user_for_role(RoleCode.REGISTRATION_OFFICER)
    response = authenticated_client(officer).get(reverse("document-requirement-list"))
    assert response.status_code == 200
    body = response.json()
    rows = body["results"] if isinstance(body, dict) else body
    assert rows[0]["code"] == "TRANSFER_FORM"


@pytest.mark.django_db
def test_admin_can_create_and_update_requirement_and_it_is_audited():
    admin = make_user_for_role(RoleCode.ADMINISTRATOR)
    app_type = make_application_type()
    client = authenticated_client(admin)

    created = client.post(
        reverse("document-requirement-list"),
        {
            "name": "Survey map",
            "code": "SURVEY_MAP",
            "application_type": app_type.pk,
            "is_mandatory": True,
            "requires_original_verification": True,
        },
        content_type="application/json",
    )
    assert created.status_code == 201
    body = created.json()
    assert body["application_type"] == app_type.pk
    assert body["application_type_name"] == app_type.name
    assert body["is_mandatory"] is True

    updated = client.patch(
        reverse("document-requirement-detail", args=[body["id"]]),
        {"is_active": False},
        content_type="application/json",
    )
    assert updated.status_code == 200
    assert updated.json()["is_active"] is False
    assert ActivityLog.objects.filter(
        entity_type="DocumentRequirement", entity_id=str(body["id"])
    ).count() == 2


@pytest.mark.django_db
@pytest.mark.parametrize("code", [RoleCode.APPLICANT, RoleCode.REGISTRATION_OFFICER])
def test_non_admin_cannot_create_requirement(code):
    client = authenticated_client(make_user_for_role(code))
    response = client.post(
        reverse("document-requirement-list"),
        {"name": "X", "code": "XCODE"},
        content_type="application/json",
    )
    assert response.status_code == 403


@pytest.mark.django_db
def test_requirement_optional_flag_round_trips():
    admin = make_user_for_role(RoleCode.ADMINISTRATOR)
    created = authenticated_client(admin).post(
        reverse("document-requirement-list"),
        {"name": "Optional photo", "code": "PHOTO", "is_mandatory": False},
        content_type="application/json",
    )
    assert created.status_code == 201
    assert created.json()["is_mandatory"] is False
    # A NULL application_type means the requirement is global.
    assert created.json()["application_type"] is None


@pytest.mark.django_db
def test_requirements_filter_by_application_type():
    app_type = make_application_type()
    _make_requirement(name="Type scoped", code="TYPE_SCOPED", application_type=app_type)
    _make_requirement(name="Global", code="GLOBAL")
    officer = make_user_for_role(RoleCode.REGISTRATION_OFFICER)

    response = authenticated_client(officer).get(
        reverse("document-requirement-list"), {"application_type": app_type.pk}
    )
    assert response.status_code == 200
    rows = response.json()["results"]
    assert {row["code"] for row in rows} == {"TYPE_SCOPED"}


@pytest.mark.django_db
def test_unauthenticated_cannot_list_requirements():
    assert Client().get(reverse("document-requirement-list")).status_code == 403


# --- upload and storage -------------------------------------------------------


@pytest.mark.django_db
def test_applicant_can_upload_document_for_own_application():
    applicant = make_user_for_role(RoleCode.APPLICANT)
    application = _owned_application(applicant)
    requirement = _make_requirement(application_type=application.application_type)

    response = _upload(
        authenticated_client(applicant), application, requirement=requirement, title="My ID"
    )
    assert response.status_code == 201
    body = response.json()
    assert body["verification_status"] == DocumentVerificationStatus.PENDING
    assert body["application"] == application.pk
    assert body["application_reference"] == application.reference_number
    assert body["requirement_name"] == requirement.name
    assert body["title"] == "My ID"
    assert body["original_filename"] == "id.pdf"
    assert body["size_bytes"] == len(b"%PDF-1.4 document-bytes")
    assert len(body["checksum_sha256"]) == 64

    supporting = SupportingDocument.objects.get(pk=body["supporting_document"])
    assert supporting.uploaded_by_id == applicant.pk
    assert supporting.size_bytes == len(b"%PDF-1.4 document-bytes")
    assert supporting.checksum_sha256 == body["checksum_sha256"]


@pytest.mark.django_db
def test_upload_stores_file_privately_and_hides_public_url():
    applicant = make_user_for_role(RoleCode.APPLICANT)
    application = _owned_application(applicant)

    body = _upload(authenticated_client(applicant), application).json()
    supporting = SupportingDocument.objects.get(pk=body["supporting_document"])

    # Bytes are written under the private root, never under the public media root.
    assert str(supporting.file.path).startswith(str(settings.PRIVATE_MEDIA_ROOT))
    assert not str(supporting.file.path).startswith(str(settings.MEDIA_ROOT))
    # The read payload exposes a server-authorized download route, never a file URL.
    assert body["download_url"].endswith(f"/documents/{body['id']}/download/")


@pytest.mark.django_db
def test_upload_rejects_unsupported_extension():
    applicant = make_user_for_role(RoleCode.APPLICANT)
    application = _owned_application(applicant)

    response = _upload(
        authenticated_client(applicant),
        application,
        filename="payload.exe",
        content=b"MZ",
        content_type="application/octet-stream",
    )
    assert response.status_code == 400
    assert "file" in response.json()
    assert not ApplicationDocument.objects.filter(application=application).exists()


@pytest.mark.django_db
def test_upload_rejects_oversized_file(monkeypatch):
    applicant = make_user_for_role(RoleCode.APPLICANT)
    application = _owned_application(applicant)
    monkeypatch.setattr(
        "apps.documents.serializers.MAX_DOCUMENT_SIZE_BYTES", 8
    )

    response = _upload(
        authenticated_client(applicant),
        application,
        content=b"more-than-eight-bytes",
    )
    assert response.status_code == 400
    assert "file" in response.json()


@pytest.mark.django_db
def test_upload_rejects_requirement_for_different_application_type():
    applicant = make_user_for_role(RoleCode.APPLICANT)
    application = _owned_application(applicant)
    other_type = make_application_type(name="Transfer", code="TRANSFER")
    requirement = _make_requirement(code="WRONG_TYPE", application_type=other_type)

    response = _upload(
        authenticated_client(applicant), application, requirement=requirement
    )
    assert response.status_code == 400
    assert "document_requirement" in response.json()


@pytest.mark.django_db
def test_duplicate_file_for_same_requirement_is_rejected():
    applicant = make_user_for_role(RoleCode.APPLICANT)
    application = _owned_application(applicant)
    requirement = _make_requirement(application_type=application.application_type)
    client = authenticated_client(applicant)

    first = _upload(client, application, requirement=requirement)
    assert first.status_code == 201
    duplicate = _upload(client, application, requirement=requirement)
    assert duplicate.status_code == 400
    assert "file" in duplicate.json()
    assert ApplicationDocument.objects.filter(application=application).count() == 1


@pytest.mark.django_db
def test_applicant_cannot_upload_to_another_applicants_application():
    owner = make_user_for_role(RoleCode.APPLICANT, email="owner@example.com")
    stranger = make_user_for_role(RoleCode.APPLICANT, email="stranger@example.com")
    application = _owned_application(owner)

    # A foreign application is answered with the same 404 as a nonexistent id,
    # so its existence is never disclosed to another applicant.
    response = _upload(authenticated_client(stranger), application)
    assert response.status_code == 404
    assert not ApplicationDocument.objects.filter(application=application).exists()


@pytest.mark.django_db
def test_foreign_and_nonexistent_application_ids_are_indistinguishable():
    owner = make_user_for_role(RoleCode.APPLICANT, email="owner@example.com")
    stranger = make_user_for_role(RoleCode.APPLICANT, email="stranger@example.com")
    foreign = _owned_application(owner)
    client = authenticated_client(stranger)

    foreign_response = _upload(client, foreign)
    missing_response = client.post(
        reverse("document-list"),
        {
            "application": 9_999_999,
            "file": SimpleUploadedFile("id.pdf", b"%PDF-1.4 x", "application/pdf"),
        },
    )
    assert foreign_response.status_code == 404
    assert missing_response.status_code == 404
    assert foreign_response.json() == missing_response.json()


@pytest.mark.django_db
def test_upload_rejects_inactive_requirement():
    applicant = make_user_for_role(RoleCode.APPLICANT)
    application = _owned_application(applicant)
    requirement = _make_requirement(
        code="RETIRED", application_type=application.application_type, is_active=False
    )

    response = _upload(
        authenticated_client(applicant), application, requirement=requirement
    )
    assert response.status_code == 400
    assert "document_requirement" in response.json()
    assert not ApplicationDocument.objects.filter(application=application).exists()


@pytest.mark.django_db
def test_surveyor_cannot_upload_document():
    surveyor = make_user_for_role(RoleCode.CADASTRAL_SURVEYOR)
    application = make_application()
    response = _upload(authenticated_client(surveyor), application)
    assert response.status_code == 403


@pytest.mark.django_db
def test_upload_to_terminal_application_is_rejected():
    applicant = make_user_for_role(RoleCode.APPLICANT)
    application = _owned_application(applicant, status=ApplicationStatus.WITHDRAWN)

    response = _upload(authenticated_client(applicant), application)
    assert response.status_code == 400
    assert not ApplicationDocument.objects.filter(application=application).exists()


# --- listing and access scoping ----------------------------------------------


@pytest.mark.django_db
def test_applicant_list_is_scoped_to_own_documents():
    owner = make_user_for_role(RoleCode.APPLICANT, email="owner@example.com")
    stranger = make_user_for_role(RoleCode.APPLICANT, email="stranger@example.com")
    app_type = make_application_type()
    mine = _owned_application(owner, application_type=app_type)
    other = _owned_application(stranger, application_type=app_type)
    _upload(authenticated_client(owner), mine)
    _upload(authenticated_client(stranger), other)

    response = authenticated_client(owner).get(reverse("document-list"))
    assert response.status_code == 200
    ids = {row["application"] for row in response.json()["results"]}
    assert ids == {mine.pk}


@pytest.mark.django_db
@pytest.mark.parametrize(
    "code",
    [
        RoleCode.ADMINISTRATOR,
        RoleCode.MANAGER,
        RoleCode.REGISTRATION_OFFICER,
        RoleCode.CADASTRAL_SURVEYOR,
    ],
)
def test_staff_roles_list_the_whole_document_set(code):
    owner = make_user_for_role(RoleCode.APPLICANT)
    application = _owned_application(owner)
    _upload(authenticated_client(owner), application)

    response = authenticated_client(make_user_for_role(code)).get(
        reverse("document-list")
    )
    assert response.status_code == 200
    assert len(response.json()["results"]) == 1


@pytest.mark.django_db
def test_document_mine_endpoint_returns_only_own_documents():
    owner = make_user_for_role(RoleCode.APPLICANT, email="mine-owner@example.com")
    stranger = make_user_for_role(RoleCode.APPLICANT, email="mine-stranger@example.com")
    app_type = make_application_type()
    mine = _owned_application(owner, application_type=app_type)
    other = _owned_application(stranger, application_type=app_type)
    _upload(authenticated_client(owner), mine)
    _upload(authenticated_client(stranger), other)

    response = authenticated_client(owner).get(reverse("document-mine"))
    assert response.status_code == 200
    assert {row["application"] for row in response.json()["results"]} == {mine.pk}


@pytest.mark.django_db
def test_applicant_cannot_retrieve_another_applicants_document():
    owner = make_user_for_role(RoleCode.APPLICANT, email="retr-owner@example.com")
    stranger = make_user_for_role(RoleCode.APPLICANT, email="retr-stranger@example.com")
    application = _owned_application(owner)
    document_id = _upload(authenticated_client(owner), application).json()["id"]

    response = authenticated_client(stranger).get(
        reverse("document-detail", args=[document_id])
    )
    assert response.status_code == 404


# --- verification workflow ----------------------------------------------------


@pytest.mark.django_db
def test_officer_can_verify_document_and_identity_is_recorded():
    applicant = make_user_for_role(RoleCode.APPLICANT)
    application = _owned_application(applicant)
    document_id = _upload(authenticated_client(applicant), application).json()["id"]

    officer = make_user_for_role(RoleCode.REGISTRATION_OFFICER)
    response = authenticated_client(officer).post(
        reverse("document-verify", args=[document_id]),
        {"original_seen": True},
        content_type="application/json",
    )
    assert response.status_code == 200
    body = response.json()
    assert body["verification_status"] == DocumentVerificationStatus.VERIFIED
    assert body["verified_by"] == officer.pk
    assert body["verified_by_name"] == officer.full_name
    assert body["verified_at"] is not None
    assert body["original_seen"] is True
    assert ActivityLog.objects.filter(
        action="document_verified", entity_id=str(document_id)
    ).exists()


@pytest.mark.django_db
@pytest.mark.parametrize("code", [RoleCode.APPLICANT, RoleCode.CADASTRAL_SURVEYOR])
def test_non_reviewer_cannot_verify_document(code):
    applicant = make_user_for_role(RoleCode.APPLICANT, email="owner@example.com")
    application = _owned_application(applicant)
    document_id = _upload(authenticated_client(applicant), application).json()["id"]

    # The applicant owns the document; the surveyor can see it but not review it.
    actor = make_user_for_role(code, email=f"non-reviewer-{code.lower()}@example.com")
    response = authenticated_client(actor).post(
        reverse("document-verify", args=[document_id])
    )
    # A non-owning applicant has the row hidden (404); a visible-but-unauthorized
    # staff reviewer is refused (403). Either way the review is denied.
    assert response.status_code in (403, 404)
    assert (
        ApplicationDocument.objects.get(pk=document_id).verification_status
        == DocumentVerificationStatus.PENDING
    )


@pytest.mark.django_db
def test_reject_requires_a_reason():
    applicant = make_user_for_role(RoleCode.APPLICANT)
    application = _owned_application(applicant)
    document_id = _upload(authenticated_client(applicant), application).json()["id"]

    manager = make_user_for_role(RoleCode.MANAGER)
    response = authenticated_client(manager).post(
        reverse("document-reject", args=[document_id]), {}, content_type="application/json"
    )
    assert response.status_code == 400
    assert "reason" in response.json()


@pytest.mark.django_db
def test_reject_records_reason_and_is_audited():
    applicant = make_user_for_role(RoleCode.APPLICANT)
    application = _owned_application(applicant)
    document_id = _upload(authenticated_client(applicant), application).json()["id"]

    manager = make_user_for_role(RoleCode.MANAGER)
    response = authenticated_client(manager).post(
        reverse("document-reject", args=[document_id]),
        {"reason": "Scan is illegible."},
        content_type="application/json",
    )
    assert response.status_code == 200
    body = response.json()
    assert body["verification_status"] == DocumentVerificationStatus.REJECTED
    assert body["remarks"] == "Scan is illegible."
    assert body["verified_by"] == manager.pk
    assert ActivityLog.objects.filter(
        action="document_rejected", entity_id=str(document_id)
    ).exists()


@pytest.mark.django_db
def test_verify_parses_json_false_as_false():
    applicant = make_user_for_role(RoleCode.APPLICANT)
    application = _owned_application(applicant)
    document_id = _upload(authenticated_client(applicant), application).json()["id"]

    officer = make_user_for_role(RoleCode.REGISTRATION_OFFICER)
    response = authenticated_client(officer).post(
        reverse("document-verify", args=[document_id]),
        {"original_seen": False},
        content_type="application/json",
    )
    assert response.status_code == 200
    assert response.json()["original_seen"] is False


@pytest.mark.django_db
def test_verify_parses_form_encoded_false_as_false():
    applicant = make_user_for_role(RoleCode.APPLICANT)
    application = _owned_application(applicant)
    document_id = _upload(authenticated_client(applicant), application).json()["id"]

    officer = make_user_for_role(RoleCode.REGISTRATION_OFFICER)
    # Form-encoded (multipart) "false" must not be coerced to True.
    response = authenticated_client(officer).post(
        reverse("document-verify", args=[document_id]),
        {"original_seen": "false"},
    )
    assert response.status_code == 200
    assert response.json()["original_seen"] is False


@pytest.mark.django_db
def test_verify_rejects_invalid_original_seen_value():
    applicant = make_user_for_role(RoleCode.APPLICANT)
    application = _owned_application(applicant)
    document_id = _upload(authenticated_client(applicant), application).json()["id"]

    officer = make_user_for_role(RoleCode.REGISTRATION_OFFICER)
    response = authenticated_client(officer).post(
        reverse("document-verify", args=[document_id]),
        {"original_seen": "definitely-not-a-boolean"},
        content_type="application/json",
    )
    assert response.status_code == 400
    assert "original_seen" in response.json()
    assert (
        ApplicationDocument.objects.get(pk=document_id).verification_status
        == DocumentVerificationStatus.PENDING
    )


@pytest.mark.django_db
def test_verify_ignores_client_supplied_verifier_identity_and_timestamp():
    applicant = make_user_for_role(RoleCode.APPLICANT)
    application = _owned_application(applicant)
    document_id = _upload(authenticated_client(applicant), application).json()["id"]

    officer = make_user_for_role(RoleCode.REGISTRATION_OFFICER)
    other = make_user_for_role(RoleCode.MANAGER)
    response = authenticated_client(officer).post(
        reverse("document-verify", args=[document_id]),
        {
            "original_seen": True,
            "verified_by": other.pk,
            "verified_at": "2000-01-01T00:00:00Z",
        },
        content_type="application/json",
    )
    assert response.status_code == 200
    body = response.json()
    # The verifier and timestamp are always stamped server-side.
    assert body["verified_by"] == officer.pk
    assert body["verified_by"] != other.pk
    assert not body["verified_at"].startswith("2000-01-01")


@pytest.mark.django_db
def test_verified_document_cannot_be_re_verified_or_rejected():
    applicant = make_user_for_role(RoleCode.APPLICANT)
    application = _owned_application(applicant)
    document_id = _upload(authenticated_client(applicant), application).json()["id"]

    officer = make_user_for_role(RoleCode.REGISTRATION_OFFICER)
    client = authenticated_client(officer)
    first = client.post(reverse("document-verify", args=[document_id]))
    assert first.status_code == 200
    stamp_before = ApplicationDocument.objects.get(pk=document_id).verified_at

    reverify = client.post(reverse("document-verify", args=[document_id]))
    assert reverify.status_code == 400

    reclassify = client.post(
        reverse("document-reject", args=[document_id]),
        {"reason": "Actually no."},
        content_type="application/json",
    )
    assert reclassify.status_code == 400

    document = ApplicationDocument.objects.get(pk=document_id)
    assert document.verification_status == DocumentVerificationStatus.VERIFIED
    assert document.verified_by_id == officer.pk
    # The original verification stamp is untouched.
    assert document.verified_at == stamp_before


@pytest.mark.django_db
def test_rejected_document_cannot_be_re_rejected_or_verified():
    applicant = make_user_for_role(RoleCode.APPLICANT)
    application = _owned_application(applicant)
    document_id = _upload(authenticated_client(applicant), application).json()["id"]

    manager = make_user_for_role(RoleCode.MANAGER)
    client = authenticated_client(manager)
    first = client.post(
        reverse("document-reject", args=[document_id]),
        {"reason": "Illegible."},
        content_type="application/json",
    )
    assert first.status_code == 200

    re_reject = client.post(
        reverse("document-reject", args=[document_id]),
        {"reason": "Still illegible."},
        content_type="application/json",
    )
    assert re_reject.status_code == 400

    re_verify = client.post(reverse("document-verify", args=[document_id]))
    assert re_verify.status_code == 400

    document = ApplicationDocument.objects.get(pk=document_id)
    assert document.verification_status == DocumentVerificationStatus.REJECTED
    assert document.remarks == "Illegible."


@pytest.mark.django_db
def test_document_cannot_be_reviewed_on_terminal_application():
    applicant = make_user_for_role(RoleCode.APPLICANT)
    application = _owned_application(applicant)
    document_id = _upload(authenticated_client(applicant), application).json()["id"]
    application.status = ApplicationStatus.COMPLETED
    application.save(update_fields=["status"])

    officer = make_user_for_role(RoleCode.REGISTRATION_OFFICER)
    response = authenticated_client(officer).post(
        reverse("document-verify", args=[document_id])
    )
    assert response.status_code == 400


# --- modification and deletion ------------------------------------------------


@pytest.mark.django_db
def test_applicant_can_delete_own_pending_document_and_file_is_removed(
    django_capture_on_commit_callbacks,
):
    applicant = make_user_for_role(RoleCode.APPLICANT)
    application = _owned_application(applicant)
    body = _upload(authenticated_client(applicant), application).json()
    supporting = SupportingDocument.objects.get(pk=body["supporting_document"])
    storage, path = supporting.file.storage, supporting.file.name

    # The physical file is scheduled with transaction.on_commit; execute the
    # captured callbacks to emulate the real commit.
    with django_capture_on_commit_callbacks(execute=True):
        response = authenticated_client(applicant).delete(
            reverse("document-detail", args=[body["id"]])
        )
    assert response.status_code == 204
    assert not ApplicationDocument.objects.filter(pk=body["id"]).exists()
    assert not SupportingDocument.objects.filter(pk=body["supporting_document"]).exists()
    assert not storage.exists(path)
    assert ActivityLog.objects.filter(
        action="document_deleted", entity_id=str(body["id"])
    ).exists()


@pytest.mark.django_db
def test_delete_rollback_preserves_private_file(monkeypatch):
    applicant = make_user_for_role(RoleCode.APPLICANT)
    application = _owned_application(applicant)
    body = _upload(authenticated_client(applicant), application).json()
    supporting = SupportingDocument.objects.get(pk=body["supporting_document"])
    storage, path = supporting.file.storage, supporting.file.name
    assert storage.exists(path)

    def _boom(*args, **kwargs):
        raise RuntimeError("audit store unavailable")

    # A failure after the row delete rolls the transaction back; the on_commit
    # callback is discarded, so the private file must remain available.
    monkeypatch.setattr("apps.documents.views.log_activity", _boom)
    with pytest.raises(RuntimeError):
        authenticated_client(applicant).delete(
            reverse("document-detail", args=[body["id"]])
        )

    assert ApplicationDocument.objects.filter(pk=body["id"]).exists()
    assert SupportingDocument.objects.filter(pk=body["supporting_document"]).exists()
    assert storage.exists(path)


@pytest.mark.django_db
@pytest.mark.parametrize(
    "code", [RoleCode.REGISTRATION_OFFICER, RoleCode.ADMINISTRATOR]
)
def test_verified_document_delete_is_denied_for_every_role(code):
    applicant = make_user_for_role(RoleCode.APPLICANT)
    application = _owned_application(applicant)
    document_id = _upload(authenticated_client(applicant), application).json()["id"]

    officer = make_user_for_role(RoleCode.REGISTRATION_OFFICER)
    authenticated_client(officer).post(reverse("document-verify", args=[document_id]))

    actor = make_user_for_role(code, email=f"del-{code.lower()}@example.com")
    response = authenticated_client(actor).delete(
        reverse("document-detail", args=[document_id])
    )
    assert response.status_code == 403
    assert ApplicationDocument.objects.filter(pk=document_id).exists()


@pytest.mark.django_db
def test_rejected_document_delete_is_denied_even_for_admin():
    applicant = make_user_for_role(RoleCode.APPLICANT)
    application = _owned_application(applicant)
    document_id = _upload(authenticated_client(applicant), application).json()["id"]

    manager = make_user_for_role(RoleCode.MANAGER)
    authenticated_client(manager).post(
        reverse("document-reject", args=[document_id]),
        {"reason": "Illegible scan."},
        content_type="application/json",
    )

    admin = make_user_for_role(RoleCode.ADMINISTRATOR)
    response = authenticated_client(admin).delete(
        reverse("document-detail", args=[document_id])
    )
    assert response.status_code == 403
    assert ApplicationDocument.objects.filter(pk=document_id).exists()


@pytest.mark.django_db
@pytest.mark.parametrize(
    "code", [RoleCode.REGISTRATION_OFFICER, RoleCode.ADMINISTRATOR]
)
def test_verified_document_edit_is_denied_for_every_role(code):
    applicant = make_user_for_role(RoleCode.APPLICANT)
    application = _owned_application(applicant)
    document_id = _upload(authenticated_client(applicant), application).json()["id"]

    officer = make_user_for_role(RoleCode.REGISTRATION_OFFICER)
    authenticated_client(officer).post(reverse("document-verify", args=[document_id]))

    actor = make_user_for_role(code, email=f"edit-{code.lower()}@example.com")
    response = authenticated_client(actor).patch(
        reverse("document-detail", args=[document_id]),
        {"remarks": "changed"},
        content_type="application/json",
    )
    assert response.status_code == 403


@pytest.mark.django_db
def test_rejected_document_edit_is_denied_even_for_admin():
    applicant = make_user_for_role(RoleCode.APPLICANT)
    application = _owned_application(applicant)
    document_id = _upload(authenticated_client(applicant), application).json()["id"]

    manager = make_user_for_role(RoleCode.MANAGER)
    authenticated_client(manager).post(
        reverse("document-reject", args=[document_id]),
        {"reason": "Illegible scan."},
        content_type="application/json",
    )

    admin = make_user_for_role(RoleCode.ADMINISTRATOR)
    response = authenticated_client(admin).patch(
        reverse("document-detail", args=[document_id]),
        {"remarks": "changed"},
        content_type="application/json",
    )
    assert response.status_code == 403


@pytest.mark.django_db
def test_admin_can_delete_pending_document_and_file_is_removed(
    django_capture_on_commit_callbacks,
):
    applicant = make_user_for_role(RoleCode.APPLICANT)
    application = _owned_application(applicant)
    body = _upload(authenticated_client(applicant), application).json()
    supporting = SupportingDocument.objects.get(pk=body["supporting_document"])
    storage, path = supporting.file.storage, supporting.file.name

    admin = make_user_for_role(RoleCode.ADMINISTRATOR)
    with django_capture_on_commit_callbacks(execute=True):
        response = authenticated_client(admin).delete(
            reverse("document-detail", args=[body["id"]])
        )
    assert response.status_code == 204
    assert not ApplicationDocument.objects.filter(pk=body["id"]).exists()
    assert not storage.exists(path)


@pytest.mark.django_db
def test_officer_can_edit_pending_document_metadata():
    applicant = make_user_for_role(RoleCode.APPLICANT)
    application = _owned_application(applicant)
    document_id = _upload(authenticated_client(applicant), application).json()["id"]

    officer = make_user_for_role(RoleCode.REGISTRATION_OFFICER)
    response = authenticated_client(officer).patch(
        reverse("document-detail", args=[document_id]),
        {"original_seen": True},
        content_type="application/json",
    )
    assert response.status_code == 200
    assert response.json()["original_seen"] is True


@pytest.mark.django_db
def test_document_cannot_be_deleted_on_terminal_application():
    applicant = make_user_for_role(RoleCode.APPLICANT)
    application = _owned_application(applicant)
    document_id = _upload(authenticated_client(applicant), application).json()["id"]
    application.status = ApplicationStatus.REJECTED
    application.save(update_fields=["status"])

    admin = make_user_for_role(RoleCode.ADMINISTRATOR)
    response = authenticated_client(admin).delete(
        reverse("document-detail", args=[document_id])
    )
    assert response.status_code == 403
    assert ApplicationDocument.objects.filter(pk=document_id).exists()


# --- authorized download ------------------------------------------------------


@pytest.mark.django_db
def test_owner_can_download_private_file():
    applicant = make_user_for_role(RoleCode.APPLICANT)
    application = _owned_application(applicant)
    content = b"%PDF-1.4 private-content"
    document_id = _upload(
        authenticated_client(applicant), application, content=content
    ).json()["id"]

    response = authenticated_client(applicant).get(
        reverse("document-download", args=[document_id])
    )
    assert response.status_code == 200
    assert b"".join(response.streaming_content) == content


@pytest.mark.django_db
def test_stranger_cannot_download_private_file():
    owner = make_user_for_role(RoleCode.APPLICANT, email="dl-owner@example.com")
    stranger = make_user_for_role(RoleCode.APPLICANT, email="dl-stranger@example.com")
    application = _owned_application(owner)
    document_id = _upload(authenticated_client(owner), application).json()["id"]

    response = authenticated_client(stranger).get(
        reverse("document-download", args=[document_id])
    )
    assert response.status_code == 404


@pytest.mark.django_db
def test_staff_can_download_private_file():
    applicant = make_user_for_role(RoleCode.APPLICANT)
    application = _owned_application(applicant)
    document_id = _upload(authenticated_client(applicant), application).json()["id"]

    officer = make_user_for_role(RoleCode.REGISTRATION_OFFICER)
    response = authenticated_client(officer).get(
        reverse("document-download", args=[document_id])
    )
    assert response.status_code == 200


# --- audit logging and transactions ------------------------------------------


@pytest.mark.django_db
def test_upload_is_audited():
    applicant = make_user_for_role(RoleCode.APPLICANT)
    application = _owned_application(applicant)
    document_id = _upload(authenticated_client(applicant), application).json()["id"]

    log = ActivityLog.objects.get(action="document_uploaded", entity_id=str(document_id))
    assert log.actor_id == applicant.pk
    assert log.application_id == application.pk


@pytest.mark.django_db
def test_logging_failure_rolls_back_upload(monkeypatch):
    applicant = make_user_for_role(RoleCode.APPLICANT)
    application = _owned_application(applicant)
    before = _private_files()

    def _boom(*args, **kwargs):
        raise RuntimeError("audit store unavailable")

    monkeypatch.setattr("apps.documents.views.log_activity", _boom)
    with pytest.raises(RuntimeError):
        _upload(authenticated_client(applicant), application)
    assert not ApplicationDocument.objects.filter(application=application).exists()
    assert not SupportingDocument.objects.filter(uploaded_by=applicant).exists()
    # The file written before the failure is cleaned up: no orphan is left.
    assert _private_files() == before


@pytest.mark.django_db(transaction=True, serialized_rollback=True)
def test_concurrent_duplicate_uploads_are_serialized():
    """Two simultaneous identical uploads must not both land.

    Uses a real (non-wrapped) transaction and a barrier so both requests enter
    the view together. The per-application ``select_for_update`` lock
    serializes them, so the duplicate check sees the first row and the second
    request is rejected — exactly one document survives.

    ``transaction=True`` flushes the shared test database after the test, which
    would drop migration-seeded reference data (e.g. the system roles) and
    poison every later test in the same ``--reuse-db`` session. Passing
    ``serialized_rollback=True`` (which pytest-django reads from the marker, not
    a fixture) restores the post-migration snapshot afterwards so the rest of
    the suite is unaffected.
    """
    applicant = make_user_for_role(RoleCode.APPLICANT)
    application = _owned_application(applicant)
    requirement = _make_requirement(application_type=application.application_type)

    barrier = threading.Barrier(2, timeout=15)
    statuses: list[int] = []

    def _do_upload() -> int:
        client = authenticated_client(applicant)
        barrier.wait()
        try:
            return _upload(client, application, requirement=requirement).status_code
        finally:
            connections.close_all()

    with ThreadPoolExecutor(max_workers=2) as pool:
        futures = [pool.submit(_do_upload) for _ in range(2)]
        for future in futures:
            statuses.append(future.result(timeout=30))

    assert sorted(statuses) == [201, 400]
    assert ApplicationDocument.objects.filter(application=application).count() == 1


# --- compatibility with the existing application APIs ------------------------


@pytest.mark.django_db
def test_existing_application_endpoints_still_work():
    officer = make_user_for_role(RoleCode.REGISTRATION_OFFICER)
    client = authenticated_client(officer)
    assert client.get(reverse("application-type-list")).status_code == 200
    assert client.get(reverse("application-list")).status_code == 200
