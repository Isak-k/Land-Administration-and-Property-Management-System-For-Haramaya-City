"""Survey GIS file management API (Phase 3 — P1d).

Exercises the nested GIS-file endpoints end-to-end through the DRF test client
(session auth): role/assignment-scoped listing, validated uploads with
server-derived metadata and a per-task SHA-256 duplicate guard, authorization-
checked private download, safe deletion with commit-deferred physical removal,
and atomic audit logging.
"""

import hashlib
import itertools
import threading
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import pytest
from django.conf import settings
from django.core.files.uploadedfile import SimpleUploadedFile
from django.db import connections, transaction
from django.urls import reverse

from apps.accounts.roles import RoleCode
from apps.applications.models import (
    ApplicationParticipant,
    ApplicationStatus,
    ParticipantRole,
)
from apps.audit.models import ActivityLog
from apps.land.models import ApplicationParcel
from apps.surveying.models import GISFile, GISFileType, SurveyTask, SurveyTaskStatus
from apps.surveying.serializers import MAX_GIS_FILE_SIZE_BYTES
from tests.helpers import (
    authenticated_client,
    make_application,
    make_application_type,
    make_parcel,
    make_user_for_role,
)

_APP_TYPE_SEQ = itertools.count(1)


# --- helpers ------------------------------------------------------------------


def _owned_application(
    owner, *, status=ApplicationStatus.SURVEY_REQUIRED, requires_survey=True
):
    app_type = make_application_type(
        name=f"GIS survey type {next(_APP_TYPE_SEQ)}",
        code=f"GIS-{next(_APP_TYPE_SEQ)}",
        requires_survey=requires_survey,
    )
    application = make_application(application_type=app_type, status=status)
    if owner is not None:
        ApplicationParticipant.objects.create(
            application=application,
            person=owner.person,
            participant_role=ParticipantRole.APPLICANT,
            is_primary=True,
        )
    return application


def _task(application, surveyor=None, *, status=SurveyTaskStatus.ASSIGNED, **kwargs):
    return SurveyTask.objects.create(
        application=application,
        assigned_surveyor=surveyor,
        status=status,
        **kwargs,
    )


def _link_parcel(application, parcel):
    return ApplicationParcel.objects.create(application=application, land_parcel=parcel)


def _files_url(task) -> str:
    return reverse("survey-files", args=[task.pk])


def _download_url(task, gis_file) -> str:
    return reverse("survey-file-download", args=[task.pk, gis_file.pk])


def _delete_url(task, gis_file) -> str:
    return reverse("survey-file-detail", args=[task.pk, gis_file.pk])


def _upload(
    client,
    task,
    *,
    filename="survey.geojson",
    content=b'{"type":"FeatureCollection","features":[]}',
    content_type="application/geo+json",
    **extra,
):
    payload = {
        "file": SimpleUploadedFile(filename, content, content_type=content_type)
    }
    payload.update(extra)
    return client.post(_files_url(task), payload)


def _rows(response):
    body = response.json()
    if isinstance(body, dict) and "results" in body:
        return body["results"]
    return body


def _private_files() -> set[Path]:
    """Every regular file currently stored under the private media root."""
    root = Path(settings.PRIVATE_MEDIA_ROOT)
    if not root.exists():
        return set()
    return {path for path in root.rglob("*") if path.is_file()}


# --- upload + listing ---------------------------------------------------------


@pytest.mark.django_db
def test_assigned_surveyor_uploads_and_lists_gis_file():
    surveyor = make_user_for_role(RoleCode.CADASTRAL_SURVEYOR)
    task = _task(_owned_application(None), surveyor)
    content = b'{"type":"FeatureCollection","features":[]}'

    created = _upload(
        authenticated_client(surveyor),
        task,
        content=content,
        file_type=GISFileType.GEOJSON,
        notes="Boundary points",
    )
    assert created.status_code == 201
    body = created.json()
    assert body["survey_task"] == task.pk
    assert body["file_type"] == GISFileType.GEOJSON
    assert body["original_filename"] == "survey.geojson"
    assert body["notes"] == "Boundary points"
    assert body["uploaded_by"] == surveyor.pk
    assert len(body["checksum_sha256"]) == 64
    assert body["size_bytes"] == len(content)
    assert body["download_url"].endswith(f"/files/{body['id']}/download/")

    listed = authenticated_client(surveyor).get(_files_url(task))
    assert listed.status_code == 200
    rows = _rows(listed)
    assert [row["id"] for row in rows] == [body["id"]]


@pytest.mark.django_db
def test_upload_stores_file_privately_and_hides_public_url():
    surveyor = make_user_for_role(RoleCode.CADASTRAL_SURVEYOR)
    task = _task(_owned_application(None), surveyor)

    body = _upload(authenticated_client(surveyor), task).json()
    gis_file = GISFile.objects.get(pk=body["id"])

    # The bytes land under the private root, never under the public media root.
    assert str(gis_file.file.path).startswith(str(settings.PRIVATE_MEDIA_ROOT))
    assert not str(gis_file.file.path).startswith(str(settings.MEDIA_ROOT))
    # The payload exposes an authorized download route, never a stored file URL.
    assert "file" not in body
    assert "http" not in body["download_url"]


@pytest.mark.django_db
def test_uploader_and_checksum_are_derived_server_side():
    surveyor = make_user_for_role(RoleCode.CADASTRAL_SURVEYOR)
    other = make_user_for_role(RoleCode.MANAGER, email="other-uploader@example.com")
    task = _task(_owned_application(None), surveyor)
    content = b"deterministic-bytes"

    response = _upload(
        authenticated_client(surveyor),
        task,
        content=content,
        # Client-supplied identity/checksum must be ignored entirely.
        uploaded_by=other.pk,
        checksum_sha256="0" * 64,
    )
    assert response.status_code == 201
    gis_file = GISFile.objects.get(pk=response.json()["id"])
    assert gis_file.uploaded_by_id == surveyor.pk
    assert gis_file.checksum_sha256 == hashlib.sha256(content).hexdigest()


@pytest.mark.django_db
def test_manager_can_upload_to_any_task():
    manager = make_user_for_role(RoleCode.MANAGER)
    surveyor = make_user_for_role(RoleCode.CADASTRAL_SURVEYOR)
    task = _task(_owned_application(None), surveyor)

    assert _upload(authenticated_client(manager), task).status_code == 201
    assert GISFile.objects.filter(survey_task=task).count() == 1


# --- authorization ------------------------------------------------------------


@pytest.mark.django_db
def test_unassigned_surveyor_cannot_list_or_upload():
    surveyor = make_user_for_role(RoleCode.CADASTRAL_SURVEYOR)
    other = make_user_for_role(
        RoleCode.CADASTRAL_SURVEYOR, email="unassigned@example.com"
    )
    task = _task(_owned_application(None), surveyor)
    client = authenticated_client(other)

    assert client.get(_files_url(task)).status_code == 403
    assert _upload(client, task).status_code == 403
    assert not GISFile.objects.filter(survey_task=task).exists()


@pytest.mark.django_db
def test_applicant_is_denied_all_gis_access():
    applicant = make_user_for_role(RoleCode.APPLICANT)
    surveyor = make_user_for_role(RoleCode.CADASTRAL_SURVEYOR)
    task = _task(_owned_application(applicant), surveyor)
    gis_file = GISFile.objects.create(
        survey_task=task,
        file=SimpleUploadedFile("a.geojson", b"{}"),
        uploaded_by=surveyor,
        original_filename="a.geojson",
        checksum_sha256=hashlib.sha256(b"{}").hexdigest(),
    )
    client = authenticated_client(applicant)

    assert client.get(_files_url(task)).status_code == 403
    assert _upload(client, task).status_code == 403
    assert client.get(_download_url(task, gis_file)).status_code == 403
    assert client.delete(_delete_url(task, gis_file)).status_code == 403


@pytest.mark.django_db
def test_registration_officer_is_read_only():
    surveyor = make_user_for_role(RoleCode.CADASTRAL_SURVEYOR)
    officer = make_user_for_role(RoleCode.REGISTRATION_OFFICER)
    task = _task(_owned_application(None), surveyor)
    gis_file = GISFile.objects.create(
        survey_task=task,
        file=SimpleUploadedFile("a.geojson", b"{}"),
        uploaded_by=surveyor,
        original_filename="a.geojson",
        checksum_sha256=hashlib.sha256(b"{}").hexdigest(),
    )
    client = authenticated_client(officer)

    assert client.get(_files_url(task)).status_code == 200
    assert client.get(_download_url(task, gis_file)).status_code == 200
    assert _upload(client, task).status_code == 403
    assert client.delete(_delete_url(task, gis_file)).status_code == 403


# --- state guards -------------------------------------------------------------


@pytest.mark.django_db
def test_upload_rejected_after_survey_approval():
    manager = make_user_for_role(RoleCode.MANAGER)
    surveyor = make_user_for_role(RoleCode.CADASTRAL_SURVEYOR)
    task = _task(_owned_application(None), surveyor, status=SurveyTaskStatus.APPROVED)

    response = _upload(authenticated_client(manager), task)
    assert response.status_code == 400
    assert not GISFile.objects.filter(survey_task=task).exists()


@pytest.mark.django_db
def test_upload_rejected_on_terminal_application():
    manager = make_user_for_role(RoleCode.MANAGER)
    surveyor = make_user_for_role(RoleCode.CADASTRAL_SURVEYOR)
    application = _owned_application(None, status=ApplicationStatus.WITHDRAWN)
    task = _task(application, surveyor)

    response = _upload(authenticated_client(manager), task)
    assert response.status_code == 400
    assert not GISFile.objects.filter(survey_task=task).exists()


# --- validation ---------------------------------------------------------------


@pytest.mark.django_db
def test_upload_rejects_unsupported_extension():
    surveyor = make_user_for_role(RoleCode.CADASTRAL_SURVEYOR)
    task = _task(_owned_application(None), surveyor)

    response = _upload(
        authenticated_client(surveyor),
        task,
        filename="payload.exe",
        content=b"MZ",
        content_type="application/octet-stream",
    )
    assert response.status_code == 400
    assert "file" in response.json()
    assert not GISFile.objects.filter(survey_task=task).exists()


@pytest.mark.django_db
def test_upload_rejects_oversized_file(monkeypatch):
    surveyor = make_user_for_role(RoleCode.CADASTRAL_SURVEYOR)
    task = _task(_owned_application(None), surveyor)
    monkeypatch.setattr("apps.surveying.serializers.MAX_GIS_FILE_SIZE_BYTES", 8)

    response = _upload(
        authenticated_client(surveyor), task, content=b"more-than-eight-bytes"
    )
    assert response.status_code == 400
    assert "file" in response.json()


@pytest.mark.django_db
def test_upload_rejects_oversized_request_body_before_parsing():
    surveyor = make_user_for_role(RoleCode.CADASTRAL_SURVEYOR)
    task = _task(_owned_application(None), surveyor)

    # A declared body over the early guard cap is refused before the multipart
    # parser streams it, even though the actual payload is tiny; the authoritative
    # per-file check is unchanged (see the test above).
    response = authenticated_client(surveyor).post(
        _files_url(task),
        {"file": SimpleUploadedFile("survey.geojson", b"{}")},
        CONTENT_LENGTH=str(MAX_GIS_FILE_SIZE_BYTES + 5 * 1024 * 1024),
    )
    assert response.status_code == 413
    assert "file" in response.json()
    assert not GISFile.objects.filter(survey_task=task).exists()


@pytest.mark.django_db
def test_upload_rejects_empty_file():
    surveyor = make_user_for_role(RoleCode.CADASTRAL_SURVEYOR)
    task = _task(_owned_application(None), surveyor)

    response = _upload(authenticated_client(surveyor), task, content=b"")
    assert response.status_code == 400
    assert "file" in response.json()


@pytest.mark.django_db
def test_upload_accepts_a_range_of_legitimate_gis_types():
    surveyor = make_user_for_role(RoleCode.CADASTRAL_SURVEYOR)
    task = _task(_owned_application(None), surveyor)
    client = authenticated_client(surveyor)

    for index, name in enumerate(["layer.shp", "raster.tif", "plan.dwg", "report.pdf", "bundle.zip"]):
        assert _upload(client, task, filename=name, content=f"body-{index}".encode()).status_code == 201
    assert GISFile.objects.filter(survey_task=task).count() == 5


# --- duplicate prevention -----------------------------------------------------


@pytest.mark.django_db
def test_duplicate_checksum_is_rejected_for_same_task():
    surveyor = make_user_for_role(RoleCode.CADASTRAL_SURVEYOR)
    task = _task(_owned_application(None), surveyor)
    client = authenticated_client(surveyor)

    first = _upload(client, task)
    assert first.status_code == 201
    duplicate = _upload(client, task)
    assert duplicate.status_code == 400
    assert "file" in duplicate.json()
    assert GISFile.objects.filter(survey_task=task).count() == 1


@pytest.mark.django_db
def test_same_content_allowed_on_a_different_task():
    surveyor = make_user_for_role(RoleCode.CADASTRAL_SURVEYOR)
    first_task = _task(_owned_application(None), surveyor)
    second_task = _task(_owned_application(None), surveyor)
    client = authenticated_client(surveyor)

    assert _upload(client, first_task).status_code == 201
    assert _upload(client, second_task).status_code == 201
    assert GISFile.objects.count() == 2


@pytest.mark.django_db(transaction=True, serialized_rollback=True)
def test_concurrent_duplicate_uploads_are_serialized():
    """Two simultaneous identical uploads to one task must not both land.

    Uses a real (non-wrapped) transaction and a barrier so both requests enter
    the view together. The per-task ``select_for_update`` lock serializes them,
    so the duplicate check sees the first row and the second is rejected.

    ``serialized_rollback=True`` restores the post-migration snapshot afterwards
    so migration-seeded data (the system roles) survives in the shared
    ``--reuse-db`` database.
    """
    surveyor = make_user_for_role(RoleCode.CADASTRAL_SURVEYOR)
    task = _task(_owned_application(None), surveyor)

    barrier = threading.Barrier(2, timeout=15)
    statuses: list[int] = []

    def _do_upload() -> int:
        client = authenticated_client(surveyor)
        barrier.wait()
        try:
            return _upload(client, task).status_code
        finally:
            connections.close_all()

    with ThreadPoolExecutor(max_workers=2) as pool:
        futures = [pool.submit(_do_upload) for _ in range(2)]
        for future in futures:
            statuses.append(future.result(timeout=30))

    assert sorted(statuses) == [201, 400]
    assert GISFile.objects.filter(survey_task=task).count() == 1


# --- parcel ownership ---------------------------------------------------------


@pytest.mark.django_db
def test_parcel_must_belong_to_the_same_application():
    surveyor = make_user_for_role(RoleCode.CADASTRAL_SURVEYOR)
    application = _owned_application(None)
    task = _task(application, surveyor)
    linked = make_parcel(local_reference="LP-LINKED")
    _link_parcel(application, linked)
    foreign = make_parcel(local_reference="LP-FOREIGN")
    client = authenticated_client(surveyor)

    ok = _upload(client, task, land_parcel=linked.pk)
    assert ok.status_code == 201
    assert GISFile.objects.get(pk=ok.json()["id"]).land_parcel_id == linked.pk

    bad = _upload(client, task, land_parcel=foreign.pk, filename="other.geojson")
    assert bad.status_code == 400
    assert "land_parcel" in bad.json()


# --- private download ---------------------------------------------------------


@pytest.mark.django_db
def test_authorized_download_streams_content_with_safe_filename():
    surveyor = make_user_for_role(RoleCode.CADASTRAL_SURVEYOR)
    manager = make_user_for_role(RoleCode.MANAGER)
    task = _task(_owned_application(None), surveyor)
    content = b'{"type":"FeatureCollection"}'
    body = _upload(authenticated_client(surveyor), task, content=content).json()
    gis_file = GISFile.objects.get(pk=body["id"])

    response = authenticated_client(manager).get(_download_url(task, gis_file))
    assert response.status_code == 200
    assert b"".join(response.streaming_content) == content
    disposition = response["Content-Disposition"]
    assert "attachment" in disposition
    assert "survey.geojson" in disposition


@pytest.mark.django_db
def test_unauthorized_download_is_refused():
    surveyor = make_user_for_role(RoleCode.CADASTRAL_SURVEYOR)
    other = make_user_for_role(
        RoleCode.CADASTRAL_SURVEYOR, email="dl-other@example.com"
    )
    applicant = make_user_for_role(RoleCode.APPLICANT, email="dl-app@example.com")
    task = _task(_owned_application(applicant), surveyor)
    gis_file = GISFile.objects.create(
        survey_task=task,
        file=SimpleUploadedFile("a.geojson", b"{}"),
        uploaded_by=surveyor,
        original_filename="a.geojson",
        checksum_sha256=hashlib.sha256(b"{}").hexdigest(),
    )

    assert (
        authenticated_client(other).get(_download_url(task, gis_file)).status_code
        == 403
    )
    assert (
        authenticated_client(applicant).get(_download_url(task, gis_file)).status_code
        == 403
    )


@pytest.mark.django_db
def test_guessed_file_id_from_another_task_returns_404():
    surveyor = make_user_for_role(RoleCode.CADASTRAL_SURVEYOR)
    task_a = _task(_owned_application(None), surveyor)
    task_b = _task(_owned_application(None), surveyor)
    gis_file = GISFile.objects.create(
        survey_task=task_a,
        file=SimpleUploadedFile("a.geojson", b"{}"),
        uploaded_by=surveyor,
        original_filename="a.geojson",
        checksum_sha256=hashlib.sha256(b"{}").hexdigest(),
    )

    # The correct file id under the wrong task must not be downloadable.
    response = authenticated_client(surveyor).get(_download_url(task_b, gis_file))
    assert response.status_code == 404


# --- safe deletion ------------------------------------------------------------


@pytest.mark.django_db
def test_manager_deletes_file_and_physical_file_is_removed(
    django_capture_on_commit_callbacks,
):
    surveyor = make_user_for_role(RoleCode.CADASTRAL_SURVEYOR)
    manager = make_user_for_role(RoleCode.MANAGER)
    task = _task(_owned_application(None), surveyor)
    body = _upload(authenticated_client(surveyor), task).json()
    gis_file = GISFile.objects.get(pk=body["id"])
    storage, name = gis_file.file.storage, gis_file.file.name
    assert storage.exists(name)

    with django_capture_on_commit_callbacks(execute=True):
        response = authenticated_client(manager).delete(_delete_url(task, gis_file))
    assert response.status_code == 204
    assert not GISFile.objects.filter(pk=body["id"]).exists()
    assert not storage.exists(name)


@pytest.mark.django_db
def test_assigned_surveyor_deletes_own_file_before_approval(
    django_capture_on_commit_callbacks,
):
    surveyor = make_user_for_role(RoleCode.CADASTRAL_SURVEYOR)
    task = _task(_owned_application(None), surveyor)
    gis_file = GISFile.objects.get(
        pk=_upload(authenticated_client(surveyor), task).json()["id"]
    )

    with django_capture_on_commit_callbacks(execute=True):
        response = authenticated_client(surveyor).delete(_delete_url(task, gis_file))
    assert response.status_code == 204
    assert not GISFile.objects.filter(pk=gis_file.pk).exists()


@pytest.mark.django_db
def test_delete_denied_for_approved_survey():
    surveyor = make_user_for_role(RoleCode.CADASTRAL_SURVEYOR)
    manager = make_user_for_role(RoleCode.MANAGER)
    task = _task(_owned_application(None), surveyor)
    gis_file = GISFile.objects.get(
        pk=_upload(authenticated_client(surveyor), task).json()["id"]
    )
    task.status = SurveyTaskStatus.APPROVED
    task.save(update_fields=["status"])

    response = authenticated_client(manager).delete(_delete_url(task, gis_file))
    assert response.status_code == 400
    assert GISFile.objects.filter(pk=gis_file.pk).exists()


@pytest.mark.django_db
def test_delete_rollback_preserves_private_file(monkeypatch):
    surveyor = make_user_for_role(RoleCode.CADASTRAL_SURVEYOR)
    task = _task(_owned_application(None), surveyor)
    gis_file = GISFile.objects.get(
        pk=_upload(authenticated_client(surveyor), task).json()["id"]
    )
    storage, name = gis_file.file.storage, gis_file.file.name
    assert storage.exists(name)

    def _boom(*args, **kwargs):
        raise RuntimeError("audit store unavailable")

    # A failure after the row delete rolls the transaction back; the on_commit
    # callback is discarded, so the private file must remain available.
    monkeypatch.setattr("apps.surveying.views.log_activity", _boom)
    with pytest.raises(RuntimeError):
        authenticated_client(surveyor).delete(_delete_url(task, gis_file))

    assert GISFile.objects.filter(pk=gis_file.pk).exists()
    assert storage.exists(name)


# --- audit --------------------------------------------------------------------


@pytest.mark.django_db
def test_upload_is_audited_with_task_and_file_identifiers():
    surveyor = make_user_for_role(RoleCode.CADASTRAL_SURVEYOR)
    task = _task(_owned_application(None), surveyor)
    body = _upload(authenticated_client(surveyor), task).json()

    log = ActivityLog.objects.get(
        action="survey_gis_file_uploaded", entity_id=str(task.pk)
    )
    assert log.actor_id == surveyor.pk
    assert log.application_id == task.application_id
    assert log.details["gis_file"] == body["id"]


@pytest.mark.django_db
def test_delete_is_audited_with_task_and_file_identifiers(
    django_capture_on_commit_callbacks,
):
    surveyor = make_user_for_role(RoleCode.CADASTRAL_SURVEYOR)
    task = _task(_owned_application(None), surveyor)
    gis_file = GISFile.objects.get(
        pk=_upload(authenticated_client(surveyor), task).json()["id"]
    )

    with django_capture_on_commit_callbacks(execute=True):
        authenticated_client(surveyor).delete(_delete_url(task, gis_file))

    log = ActivityLog.objects.get(
        action="survey_gis_file_deleted", entity_id=str(task.pk)
    )
    assert log.actor_id == surveyor.pk
    assert log.details["gis_file"] == gis_file.pk


@pytest.mark.django_db
def test_upload_rolls_back_when_audit_logging_fails(monkeypatch):
    surveyor = make_user_for_role(RoleCode.CADASTRAL_SURVEYOR)
    task = _task(_owned_application(None), surveyor)
    before = _private_files()

    def _boom(*args, **kwargs):
        raise RuntimeError("audit store unavailable")

    monkeypatch.setattr("apps.surveying.views.log_activity", _boom)
    with pytest.raises(RuntimeError):
        _upload(authenticated_client(surveyor), task)

    assert not GISFile.objects.filter(survey_task=task).exists()
    # The file written before the failure is cleaned up: no orphan is left.
    assert _private_files() == before


@pytest.mark.django_db
def test_upload_cleans_up_file_when_row_insert_fails(monkeypatch):
    surveyor = make_user_for_role(RoleCode.CADASTRAL_SURVEYOR)
    task = _task(_owned_application(None), surveyor)
    before = _private_files()

    def _fail(self, *args, **kwargs):
        raise RuntimeError("simulated INSERT failure")

    # Django writes the physical file before the row INSERT, so force the INSERT
    # (the model ``save()``) to fail and confirm the file is still cleaned up.
    monkeypatch.setattr(GISFile, "save", _fail)
    with pytest.raises(RuntimeError):
        _upload(authenticated_client(surveyor), task)

    assert not GISFile.objects.filter(survey_task=task).exists()
    assert _private_files() == before


@pytest.mark.django_db
def test_delete_rolls_back_when_audit_logging_fails(monkeypatch):
    surveyor = make_user_for_role(RoleCode.CADASTRAL_SURVEYOR)
    task = _task(_owned_application(None), surveyor)
    gis_file = GISFile.objects.get(
        pk=_upload(authenticated_client(surveyor), task).json()["id"]
    )

    def _boom(*args, **kwargs):
        raise RuntimeError("audit store unavailable")

    monkeypatch.setattr("apps.surveying.views.log_activity", _boom)
    with pytest.raises(RuntimeError):
        authenticated_client(surveyor).delete(_delete_url(task, gis_file))

    assert GISFile.objects.filter(pk=gis_file.pk).exists()


# --- task-deletion guard ------------------------------------------------------


@pytest.mark.django_db
def test_survey_task_detail_delete_is_not_allowed():
    manager = make_user_for_role(RoleCode.MANAGER)
    surveyor = make_user_for_role(RoleCode.CADASTRAL_SURVEYOR)
    task = _task(_owned_application(None), surveyor)

    response = authenticated_client(manager).delete(
        reverse("survey-detail", args=[task.pk])
    )
    assert response.status_code == 405
    assert SurveyTask.objects.filter(pk=task.pk).exists()


# --- delete versus approval concurrency ---------------------------------------


def _wait_until_a_lock_is_waited_on(timeout: float = 10.0) -> None:
    """Block until a backend is waiting for a lock, or the timeout elapses.

    Confirms the worker has passed its unlocked state read and reached the task
    row lock, so the re-check below is exercised deterministically rather than
    depending on scheduler timing.
    """
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        with connections["default"].cursor() as cursor:
            cursor.execute("SELECT count(*) FROM pg_locks WHERE NOT granted")
            if cursor.fetchone()[0]:
                return
        time.sleep(0.05)


@pytest.mark.django_db(transaction=True, serialized_rollback=True)
def test_delete_rechecks_approval_under_task_lock():
    """A delete racing an approval must re-read the task under its lock.

    The main connection holds the task row lock and stages an uncommitted
    ``APPROVED`` change. The worker's DELETE passes its *unlocked* checks against
    the still-committed ``SUBMITTED`` row, then blocks on the task
    ``select_for_update``. Once the approval commits and the lock is released the
    delete must re-read ``APPROVED`` and refuse, leaving the file in place.
    """
    surveyor = make_user_for_role(RoleCode.CADASTRAL_SURVEYOR)
    manager = make_user_for_role(RoleCode.MANAGER)
    task = _task(_owned_application(None), surveyor, status=SurveyTaskStatus.SUBMITTED)
    gis_file = GISFile.objects.get(
        pk=_upload(authenticated_client(surveyor), task).json()["id"]
    )

    result: dict[str, int] = {}

    def _do_delete() -> None:
        try:
            result["status"] = authenticated_client(manager).delete(
                _delete_url(task, gis_file)
            ).status_code
        finally:
            connections.close_all()

    with transaction.atomic():
        SurveyTask.objects.select_for_update().get(pk=task.pk)
        SurveyTask.objects.filter(pk=task.pk).update(status=SurveyTaskStatus.APPROVED)
        worker = threading.Thread(target=_do_delete)
        worker.start()
        _wait_until_a_lock_is_waited_on()
        # Leaving the block commits the APPROVED change and releases the lock.
    worker.join(timeout=15)

    task.refresh_from_db()
    assert task.status == SurveyTaskStatus.APPROVED
    assert result.get("status") == 400
    assert GISFile.objects.filter(pk=gis_file.pk).exists()
