"""Application Management API: lifecycle, permissions, relations and audit.

Exercises the Phase 3 application endpoints end-to-end through the DRF test
client (session auth), focusing on server-enforced ownership, role permissions,
the centralised workflow transitions and activity logging.
"""

import pytest
from django.test import Client
from django.urls import reverse

from apps.accounts.roles import RoleCode
from apps.applications.models import (
    Application,
    ApplicationChannel,
    ApplicationParticipant,
    ApplicationStatus,
    AuthorizedRepresentative,
    ParticipantRole,
)
from apps.audit.models import ActivityLog
from tests.helpers import (
    authenticated_client,
    make_application,
    make_application_type,
    make_person,
    make_user_for_role,
)


# --- helpers ------------------------------------------------------------------


def _create_via_api(client, application_type, **extra):
    payload = {"application_type": application_type.pk}
    payload.update(extra)
    return client.post(
        reverse("application-list"), payload, content_type="application/json"
    )


# --- creation and retrieval ---------------------------------------------------


@pytest.mark.django_db
def test_applicant_can_create_and_retrieve_own_application():
    app_type = make_application_type()
    applicant = make_user_for_role(RoleCode.APPLICANT)
    client = authenticated_client(applicant)

    response = _create_via_api(client, app_type, notes="First submission")
    assert response.status_code == 201
    body = response.json()
    assert body["status"] == ApplicationStatus.DRAFT
    assert body["channel"] == ApplicationChannel.ONLINE
    assert body["created_by"] is None
    assert body["reference_number"].startswith("APP-")
    # The applicant is attached server-side as the primary participant.
    assert len(body["participants"]) == 1
    assert body["participants"][0]["is_primary"] is True
    assert body["participants"][0]["participant_role"] == ParticipantRole.APPLICANT
    assert body["participants"][0]["person"] == applicant.person_id

    detail = client.get(reverse("application-detail", args=[body["id"]]))
    assert detail.status_code == 200
    assert detail.json()["id"] == body["id"]


@pytest.mark.django_db
def test_staff_create_defaults_to_walk_in_and_records_creator():
    app_type = make_application_type()
    officer = make_user_for_role(RoleCode.REGISTRATION_OFFICER)
    client = authenticated_client(officer)

    response = _create_via_api(client, app_type)
    assert response.status_code == 201
    body = response.json()
    assert body["channel"] == ApplicationChannel.WALK_IN
    assert body["created_by"]["id"] == officer.pk
    assert body["participants"] == []


@pytest.mark.django_db
def test_create_rejects_inactive_application_type():
    inactive = make_application_type(name="Legacy", code="LEGACY", is_active=False)
    applicant = make_user_for_role(RoleCode.APPLICANT)
    client = authenticated_client(applicant)

    response = _create_via_api(client, inactive)
    assert response.status_code == 400
    assert "application_type" in response.json()


@pytest.mark.django_db
def test_unauthenticated_cannot_list_applications():
    assert Client().get(reverse("application-list")).status_code == 403


# --- ownership and staff access ----------------------------------------------


@pytest.mark.django_db
def test_applicant_cannot_retrieve_another_applicants_application():
    owner = make_user_for_role(RoleCode.APPLICANT, email="owner@example.com")
    stranger = make_user_for_role(RoleCode.APPLICANT, email="stranger@example.com")
    application = make_application()
    ApplicationParticipant.objects.create(
        application=application,
        person=owner.person,
        participant_role=ParticipantRole.APPLICANT,
        is_primary=True,
    )

    response = authenticated_client(stranger).get(
        reverse("application-detail", args=[application.pk])
    )
    assert response.status_code == 404


@pytest.mark.django_db
def test_applicant_list_is_scoped_to_own_applications():
    owner = make_user_for_role(RoleCode.APPLICANT)
    other = make_application(
        application_type=make_application_type(name="Transfer", code="TRANSFER")
    )
    mine = make_application(
        application_type=make_application_type(name="Subdivision", code="SUBDIVISION")
    )
    ApplicationParticipant.objects.create(
        application=mine,
        person=owner.person,
        participant_role=ParticipantRole.APPLICANT,
        is_primary=True,
    )

    response = authenticated_client(owner).get(reverse("application-list"))
    assert response.status_code == 200
    ids = {row["id"] for row in response.json()["results"]}
    assert ids == {mine.pk}
    assert other.pk not in ids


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
def test_staff_roles_see_the_whole_queue(code):
    application = make_application()
    client = authenticated_client(make_user_for_role(code))
    response = client.get(reverse("application-detail", args=[application.pk]))
    assert response.status_code == 200


# --- participant / representative management ---------------------------------


@pytest.mark.django_db
def test_registration_officer_can_add_and_remove_participant():
    application = make_application()
    officer = make_user_for_role(RoleCode.REGISTRATION_OFFICER)
    client = authenticated_client(officer)
    person = make_person()

    response = client.post(
        reverse("application-participants", args=[application.pk]),
        {
            "person": person.pk,
            "participant_role": ParticipantRole.WITNESS,
            "is_primary": False,
        },
        content_type="application/json",
    )
    assert response.status_code == 201
    participant_id = response.json()["id"]
    assert ApplicationParticipant.objects.filter(
        application=application, person=person
    ).exists()

    delete = client.delete(
        reverse("application-participant-detail", args=[participant_id])
    )
    assert delete.status_code == 204
    assert not ApplicationParticipant.objects.filter(pk=participant_id).exists()


@pytest.mark.django_db
def test_duplicate_participant_role_is_rejected():
    application = make_application()
    officer = make_user_for_role(RoleCode.REGISTRATION_OFFICER)
    client = authenticated_client(officer)
    person = make_person()
    payload = {"person": person.pk, "participant_role": ParticipantRole.WITNESS}

    first = client.post(
        reverse("application-participants", args=[application.pk]),
        payload,
        content_type="application/json",
    )
    assert first.status_code == 201
    duplicate = client.post(
        reverse("application-participants", args=[application.pk]),
        payload,
        content_type="application/json",
    )
    assert duplicate.status_code == 400


@pytest.mark.django_db
def test_second_primary_participant_is_rejected():
    application = make_application()
    existing = make_person()
    ApplicationParticipant.objects.create(
        application=application,
        person=existing,
        participant_role=ParticipantRole.APPLICANT,
        is_primary=True,
    )
    officer = make_user_for_role(RoleCode.REGISTRATION_OFFICER)
    client = authenticated_client(officer)

    response = client.post(
        reverse("application-participants", args=[application.pk]),
        {
            "person": make_person().pk,
            "participant_role": ParticipantRole.JOINT_APPLICANT,
            "is_primary": True,
        },
        content_type="application/json",
    )
    assert response.status_code == 400
    assert "is_primary" in response.json()


@pytest.mark.django_db
def test_applicant_may_not_manage_participants():
    owner = make_user_for_role(RoleCode.APPLICANT)
    application = make_application()
    ApplicationParticipant.objects.create(
        application=application,
        person=owner.person,
        participant_role=ParticipantRole.APPLICANT,
        is_primary=True,
    )
    client = authenticated_client(owner)

    response = client.post(
        reverse("application-participants", args=[application.pk]),
        {"person": make_person().pk, "participant_role": ParticipantRole.WITNESS},
        content_type="application/json",
    )
    assert response.status_code == 403


@pytest.mark.django_db
def test_representative_management_and_duplicate_guard():
    application = make_application()
    officer = make_user_for_role(RoleCode.REGISTRATION_OFFICER)
    client = authenticated_client(officer)
    person = make_person()

    response = client.post(
        reverse("application-representatives", args=[application.pk]),
        {"person": person.pk, "relationship_type": "Lawyer"},
        content_type="application/json",
    )
    assert response.status_code == 201
    assert AuthorizedRepresentative.objects.filter(
        application=application, person=person
    ).exists()

    duplicate = client.post(
        reverse("application-representatives", args=[application.pk]),
        {"person": person.pk},
        content_type="application/json",
    )
    assert duplicate.status_code == 400


# --- status transitions -------------------------------------------------------


@pytest.mark.django_db
def test_applicant_can_submit_draft_and_it_stamps_submitted_at():
    applicant = make_user_for_role(RoleCode.APPLICANT)
    client = authenticated_client(applicant)
    application = make_application()
    ApplicationParticipant.objects.create(
        application=application,
        person=applicant.person,
        participant_role=ParticipantRole.APPLICANT,
        is_primary=True,
    )

    response = client.post(reverse("application-submit", args=[application.pk]))
    assert response.status_code == 200
    body = response.json()
    assert body["status"] == ApplicationStatus.SUBMITTED
    assert body["submitted_at"] is not None


@pytest.mark.django_db
def test_undefined_transition_is_rejected():
    application = make_application()  # DRAFT
    officer = make_user_for_role(RoleCode.REGISTRATION_OFFICER)
    client = authenticated_client(officer)

    # DRAFT -> ACCEPTED is not part of the matrix.
    response = client.post(
        reverse("application-transition", args=[application.pk]),
        {"to_status": ApplicationStatus.ACCEPTED},
        content_type="application/json",
    )
    assert response.status_code == 400
    assert "status" in response.json()
    application.refresh_from_db()
    assert application.status == ApplicationStatus.DRAFT


@pytest.mark.django_db
def test_unknown_status_value_is_rejected():
    application = make_application()
    officer = make_user_for_role(RoleCode.REGISTRATION_OFFICER)
    client = authenticated_client(officer)

    response = client.post(
        reverse("application-transition", args=[application.pk]),
        {"to_status": "NOT_A_STATUS"},
        content_type="application/json",
    )
    assert response.status_code == 400
    assert "to_status" in response.json()


@pytest.mark.django_db
def test_role_not_permitted_for_transition_is_forbidden():
    applicant = make_user_for_role(RoleCode.APPLICANT)
    application = make_application(status=ApplicationStatus.SUBMITTED)
    ApplicationParticipant.objects.create(
        application=application,
        person=applicant.person,
        participant_role=ParticipantRole.APPLICANT,
        is_primary=True,
    )
    client = authenticated_client(applicant)

    # SUBMITTED -> UNDER_REVIEW is reserved for officers/managers.
    response = client.post(reverse("application-review", args=[application.pk]))
    assert response.status_code == 403
    application.refresh_from_db()
    assert application.status == ApplicationStatus.SUBMITTED


@pytest.mark.django_db
def test_transition_requiring_reason_fails_without_one():
    application = make_application(status=ApplicationStatus.UNDER_REVIEW)
    manager = make_user_for_role(RoleCode.MANAGER)
    client = authenticated_client(manager)

    response = client.post(
        reverse("application-decision", args=[application.pk]),
        {"decision": ApplicationStatus.REJECTED},
        content_type="application/json",
    )
    assert response.status_code == 400
    application.refresh_from_db()
    assert application.status == ApplicationStatus.UNDER_REVIEW


# --- submission, withdrawal and decisions ------------------------------------


@pytest.mark.django_db
def test_applicant_can_withdraw_submitted_application():
    applicant = make_user_for_role(RoleCode.APPLICANT)
    application = make_application(status=ApplicationStatus.SUBMITTED)
    ApplicationParticipant.objects.create(
        application=application,
        person=applicant.person,
        participant_role=ParticipantRole.APPLICANT,
        is_primary=True,
    )
    client = authenticated_client(applicant)

    response = client.post(reverse("application-withdraw", args=[application.pk]))
    assert response.status_code == 200
    assert response.json()["status"] == ApplicationStatus.WITHDRAWN


@pytest.mark.django_db
def test_manager_decision_records_reason_and_status():
    application = make_application(status=ApplicationStatus.UNDER_REVIEW)
    manager = make_user_for_role(RoleCode.MANAGER)
    client = authenticated_client(manager)

    response = client.post(
        reverse("application-decision", args=[application.pk]),
        {"decision": ApplicationStatus.REJECTED, "reason": "Incomplete ownership proof."},
        content_type="application/json",
    )
    assert response.status_code == 200
    body = response.json()
    assert body["status"] == ApplicationStatus.REJECTED
    assert body["decision_reason"] == "Incomplete ownership proof."


@pytest.mark.django_db
def test_invalid_decision_value_is_rejected():
    application = make_application(status=ApplicationStatus.UNDER_REVIEW)
    manager = make_user_for_role(RoleCode.MANAGER)
    client = authenticated_client(manager)

    response = client.post(
        reverse("application-decision", args=[application.pk]),
        {"decision": ApplicationStatus.DRAFT},
        content_type="application/json",
    )
    assert response.status_code == 400
    assert "decision" in response.json()


@pytest.mark.django_db
def test_full_review_and_accept_flow():
    application = make_application(status=ApplicationStatus.SUBMITTED)
    officer = make_user_for_role(RoleCode.REGISTRATION_OFFICER)
    manager = make_user_for_role(RoleCode.MANAGER)

    review = authenticated_client(officer).post(
        reverse("application-review", args=[application.pk])
    )
    assert review.status_code == 200
    assert review.json()["status"] == ApplicationStatus.UNDER_REVIEW

    decision = authenticated_client(manager).post(
        reverse("application-decision", args=[application.pk]),
        {"decision": ApplicationStatus.ACCEPTED},
        content_type="application/json",
    )
    assert decision.status_code == 200
    assert decision.json()["status"] == ApplicationStatus.ACCEPTED


# --- activity logging ---------------------------------------------------------


@pytest.mark.django_db
def test_creation_is_audited():
    app_type = make_application_type()
    applicant = make_user_for_role(RoleCode.APPLICANT)
    client = authenticated_client(applicant)

    body = _create_via_api(client, app_type).json()
    logs = ActivityLog.objects.filter(application_id=body["id"])
    assert logs.filter(action="application_created").exists()


@pytest.mark.django_db
def test_status_change_is_audited_and_exposed_in_history():
    application = make_application()
    officer = make_user_for_role(RoleCode.REGISTRATION_OFFICER)
    client = authenticated_client(officer)

    submit = client.post(reverse("application-submit", args=[application.pk]))
    assert submit.status_code == 200

    log = ActivityLog.objects.filter(
        application=application, action="application_status_changed"
    ).latest("id")
    assert log.details["from"] == ApplicationStatus.DRAFT
    assert log.details["to"] == ApplicationStatus.SUBMITTED
    assert log.actor_id == officer.pk

    history = client.get(reverse("application-history", args=[application.pk]))
    assert history.status_code == 200
    actions = {row["action"] for row in history.json()}
    assert "application_status_changed" in actions


@pytest.mark.django_db
def test_participant_addition_is_audited():
    application = make_application()
    officer = make_user_for_role(RoleCode.REGISTRATION_OFFICER)
    client = authenticated_client(officer)

    client.post(
        reverse("application-participants", args=[application.pk]),
        {"person": make_person().pk, "participant_role": ParticipantRole.WITNESS},
        content_type="application/json",
    )
    assert ActivityLog.objects.filter(
        application=application, action="application_participant_added"
    ).exists()


# --- regression: applicant ownership over-grant ------------------------------


@pytest.mark.django_db
@pytest.mark.parametrize(
    "participant_role",
    [ParticipantRole.WITNESS, ParticipantRole.REPRESENTATIVE, ParticipantRole.OTHER],
)
def test_non_applicant_participant_roles_do_not_grant_ownership(participant_role):
    # The account role is APPLICANT, but the linked person only attends another
    # person's application in a non-owner capacity.
    visitor = make_user_for_role(RoleCode.APPLICANT, email="visitor@example.com")
    application = make_application()
    ApplicationParticipant.objects.create(
        application=application,
        person=visitor.person,
        participant_role=participant_role,
    )

    response = authenticated_client(visitor).get(
        reverse("application-detail", args=[application.pk])
    )
    assert response.status_code == 404


@pytest.mark.django_db
@pytest.mark.parametrize(
    "participant_role",
    [ParticipantRole.APPLICANT, ParticipantRole.JOINT_APPLICANT],
)
def test_applicant_owner_roles_retain_access(participant_role):
    owner = make_user_for_role(RoleCode.APPLICANT, email="owner-access@example.com")
    application = make_application()
    ApplicationParticipant.objects.create(
        application=application,
        person=owner.person,
        participant_role=participant_role,
        is_primary=True,
    )

    response = authenticated_client(owner).get(
        reverse("application-detail", args=[application.pk])
    )
    assert response.status_code == 200


@pytest.mark.django_db
def test_applicant_cannot_withdraw_another_applicants_application():
    owner = make_user_for_role(RoleCode.APPLICANT, email="withdraw-owner@example.com")
    stranger = make_user_for_role(
        RoleCode.APPLICANT, email="withdraw-stranger@example.com"
    )
    application = make_application(status=ApplicationStatus.SUBMITTED)
    ApplicationParticipant.objects.create(
        application=application,
        person=owner.person,
        participant_role=ParticipantRole.APPLICANT,
        is_primary=True,
    )

    response = authenticated_client(stranger).post(
        reverse("application-withdraw", args=[application.pk])
    )
    assert response.status_code == 404
    application.refresh_from_db()
    assert application.status == ApplicationStatus.SUBMITTED


# --- regression: withdrawal window -------------------------------------------


@pytest.mark.django_db
def test_applicant_withdrawal_rejected_after_acceptance():
    applicant = make_user_for_role(RoleCode.APPLICANT, email="accepted-withdraw@example.com")
    application = make_application(status=ApplicationStatus.ACCEPTED)
    ApplicationParticipant.objects.create(
        application=application,
        person=applicant.person,
        participant_role=ParticipantRole.APPLICANT,
        is_primary=True,
    )

    response = authenticated_client(applicant).post(
        reverse("application-withdraw", args=[application.pk])
    )
    assert response.status_code == 403
    application.refresh_from_db()
    assert application.status == ApplicationStatus.ACCEPTED


@pytest.mark.django_db
@pytest.mark.parametrize(
    "status",
    [
        ApplicationStatus.DRAFT,
        ApplicationStatus.SUBMITTED,
        ApplicationStatus.UNDER_REVIEW,
        ApplicationStatus.RETURNED_FOR_CORRECTION,
    ],
)
def test_applicant_withdrawal_works_from_permitted_statuses(status):
    applicant = make_user_for_role(RoleCode.APPLICANT, email="permitted-withdraw@example.com")
    application = make_application(status=status)
    ApplicationParticipant.objects.create(
        application=application,
        person=applicant.person,
        participant_role=ParticipantRole.APPLICANT,
        is_primary=True,
    )

    response = authenticated_client(applicant).post(
        reverse("application-withdraw", args=[application.pk])
    )
    assert response.status_code == 200
    assert response.json()["status"] == ApplicationStatus.WITHDRAWN


@pytest.mark.django_db
def test_manager_withdrawal_still_works_after_acceptance():
    application = make_application(status=ApplicationStatus.ACCEPTED)
    manager = make_user_for_role(RoleCode.MANAGER)

    response = authenticated_client(manager).post(
        reverse("application-withdraw", args=[application.pk])
    )
    assert response.status_code == 200
    assert response.json()["status"] == ApplicationStatus.WITHDRAWN


# --- regression: terminal applications ---------------------------------------


@pytest.mark.django_db
@pytest.mark.parametrize(
    "status",
    [
        ApplicationStatus.REJECTED,
        ApplicationStatus.COMPLETED,
        ApplicationStatus.WITHDRAWN,
    ],
)
def test_staff_relationship_writes_rejected_on_terminal_application(status):
    application = make_application(status=status)
    officer = make_user_for_role(RoleCode.REGISTRATION_OFFICER)
    client = authenticated_client(officer)

    participant = client.post(
        reverse("application-participants", args=[application.pk]),
        {"person": make_person().pk, "participant_role": ParticipantRole.WITNESS},
        content_type="application/json",
    )
    assert participant.status_code == 400
    assert not ApplicationParticipant.objects.filter(application=application).exists()

    representative = client.post(
        reverse("application-representatives", args=[application.pk]),
        {"person": make_person().pk, "relationship_type": "Lawyer"},
        content_type="application/json",
    )
    assert representative.status_code == 400
    assert not AuthorizedRepresentative.objects.filter(application=application).exists()


@pytest.mark.django_db
def test_staff_cannot_remove_relationship_on_terminal_application():
    application = make_application(status=ApplicationStatus.WITHDRAWN)
    participant = ApplicationParticipant.objects.create(
        application=application,
        person=make_person(),
        participant_role=ParticipantRole.WITNESS,
    )
    officer = make_user_for_role(RoleCode.REGISTRATION_OFFICER)

    response = authenticated_client(officer).delete(
        reverse("application-participant-detail", args=[participant.pk])
    )
    assert response.status_code == 403
    assert ApplicationParticipant.objects.filter(pk=participant.pk).exists()


# --- regression: atomic audit logging ----------------------------------------


@pytest.mark.django_db
def test_logging_failure_rolls_back_application_creation(monkeypatch):
    app_type = make_application_type()
    applicant = make_user_for_role(RoleCode.APPLICANT)
    client = authenticated_client(applicant)
    before = Application.objects.count()

    def _boom(*args, **kwargs):
        raise RuntimeError("audit store unavailable")

    monkeypatch.setattr("apps.applications.views.log_activity", _boom)
    with pytest.raises(RuntimeError):
        _create_via_api(client, app_type)
    assert Application.objects.count() == before


@pytest.mark.django_db
def test_logging_failure_rolls_back_participant_addition(monkeypatch):
    application = make_application()
    officer = make_user_for_role(RoleCode.REGISTRATION_OFFICER)
    client = authenticated_client(officer)
    person = make_person()
    before = ApplicationParticipant.objects.filter(application=application).count()

    def _boom(*args, **kwargs):
        raise RuntimeError("audit store unavailable")

    monkeypatch.setattr("apps.applications.views.log_activity", _boom)
    with pytest.raises(RuntimeError):
        client.post(
            reverse("application-participants", args=[application.pk]),
            {"person": person.pk, "participant_role": ParticipantRole.WITNESS},
            content_type="application/json",
        )
    assert (
        ApplicationParticipant.objects.filter(application=application).count() == before
    )


# --- regression: applicant participant protection ----------------------------


@pytest.mark.django_db
def test_primary_applicant_participant_cannot_be_deleted():
    application = make_application()
    participant = ApplicationParticipant.objects.create(
        application=application,
        person=make_person(),
        participant_role=ParticipantRole.APPLICANT,
        is_primary=True,
    )
    officer = make_user_for_role(RoleCode.REGISTRATION_OFFICER)

    response = authenticated_client(officer).delete(
        reverse("application-participant-detail", args=[participant.pk])
    )
    assert response.status_code == 400
    assert ApplicationParticipant.objects.filter(pk=participant.pk).exists()


@pytest.mark.django_db
def test_last_applicant_participant_cannot_be_deleted():
    application = make_application()
    participant = ApplicationParticipant.objects.create(
        application=application,
        person=make_person(),
        participant_role=ParticipantRole.JOINT_APPLICANT,
        is_primary=False,
    )
    officer = make_user_for_role(RoleCode.REGISTRATION_OFFICER)

    response = authenticated_client(officer).delete(
        reverse("application-participant-detail", args=[participant.pk])
    )
    assert response.status_code == 400
    assert ApplicationParticipant.objects.filter(pk=participant.pk).exists()


@pytest.mark.django_db
def test_last_applicant_role_change_is_blocked():
    application = make_application()
    participant = ApplicationParticipant.objects.create(
        application=application,
        person=make_person(),
        participant_role=ParticipantRole.APPLICANT,
        is_primary=True,
    )
    officer = make_user_for_role(RoleCode.REGISTRATION_OFFICER)

    response = authenticated_client(officer).patch(
        reverse("application-participant-detail", args=[participant.pk]),
        {"participant_role": ParticipantRole.WITNESS},
        content_type="application/json",
    )
    assert response.status_code == 400
    participant.refresh_from_db()
    assert participant.participant_role == ParticipantRole.APPLICANT


@pytest.mark.django_db
def test_non_final_applicant_participant_can_be_deleted():
    application = make_application()
    ApplicationParticipant.objects.create(
        application=application,
        person=make_person(),
        participant_role=ParticipantRole.APPLICANT,
        is_primary=True,
    )
    joint = ApplicationParticipant.objects.create(
        application=application,
        person=make_person(),
        participant_role=ParticipantRole.JOINT_APPLICANT,
    )
    officer = make_user_for_role(RoleCode.REGISTRATION_OFFICER)

    response = authenticated_client(officer).delete(
        reverse("application-participant-detail", args=[joint.pk])
    )
    assert response.status_code == 204
    assert not ApplicationParticipant.objects.filter(pk=joint.pk).exists()


# --- regression: staff operations and reference data intact ------------------


@pytest.mark.django_db
def test_staff_can_manage_relationships_on_active_application():
    application = make_application()  # DRAFT
    manager = make_user_for_role(RoleCode.MANAGER)
    client = authenticated_client(manager)
    person = make_person()

    response = client.post(
        reverse("application-representatives", args=[application.pk]),
        {"person": person.pk, "relationship_type": "Lawyer"},
        content_type="application/json",
    )
    assert response.status_code == 201
    representative_id = response.json()["id"]

    delete = client.delete(
        reverse("application-representative-detail", args=[representative_id])
    )
    assert delete.status_code == 204


@pytest.mark.django_db
def test_application_type_endpoints_still_work():
    admin = make_user_for_role(RoleCode.ADMINISTRATOR)
    client = authenticated_client(admin)

    created = client.post(
        reverse("application-type-list"),
        {"name": "Boundary adjustment", "code": "BOUNDARY_ADJ"},
        content_type="application/json",
    )
    assert created.status_code == 201
    type_id = created.json()["id"]

    listed = client.get(reverse("application-type-list"))
    assert listed.status_code == 200
    body = listed.json()
    rows = body["results"] if isinstance(body, dict) else body
    assert any(row["id"] == type_id for row in rows)

    patched = client.patch(
        reverse("application-type-detail", args=[type_id]),
        {"description": "Updated"},
        content_type="application/json",
    )
    assert patched.status_code == 200
    assert ActivityLog.objects.filter(
        entity_type="ApplicationType", entity_id=str(type_id)
    ).exists()
