from datetime import date, time

import pytest
from django.core.files.base import ContentFile
from django.db import IntegrityError

from apps.applications.models import ApplicationParticipant, AuthorizedRepresentative, ParticipantRole
from apps.appointments.models import AppointmentSchedule, AppointmentSlot, OfficeAppointment
from apps.documents.models import ApplicationDocument, DocumentRequirement, SupportingDocument
from tests.helpers import make_application, make_person, make_user


@pytest.mark.django_db
def test_application_gets_local_reference_not_official_land_id():
    application = make_application()
    assert application.reference_number.startswith("APP-")
    assert "LAND" not in application.reference_number


@pytest.mark.django_db
def test_only_one_primary_participant_per_application():
    application = make_application()
    ApplicationParticipant.objects.create(
        application=application,
        person=make_person(national_id="P1"),
        is_primary=True,
    )
    with pytest.raises(IntegrityError):
        ApplicationParticipant.objects.create(
            application=application,
            person=make_person(first_name="Second", last_name="Person", national_id="P2"),
            is_primary=True,
        )


@pytest.mark.django_db
def test_authorized_representative_unique_per_application():
    application = make_application()
    person = make_person()
    AuthorizedRepresentative.objects.create(application=application, person=person)
    with pytest.raises(IntegrityError):
        AuthorizedRepresentative.objects.create(application=application, person=person)


@pytest.mark.django_db
def test_document_requirement_and_application_document_link():
    application = make_application()
    requirement = DocumentRequirement.objects.create(
        name="ID card",
        code="ID_CARD",
        application_type=application.application_type,
        requires_original_verification=True,
    )
    supporting = SupportingDocument.objects.create(
        title="Scanned ID",
        file=ContentFile(b"fake-id-bytes", name="id.pdf"),
        original_filename="id.pdf",
    )
    link = ApplicationDocument.objects.create(
        application=application,
        supporting_document=supporting,
        document_requirement=requirement,
    )
    assert link.verification_status == "PENDING"
    assert requirement.requires_original_verification is True


@pytest.mark.django_db
def test_appointment_slot_capacity_constraint():
    user = make_user()
    schedule = AppointmentSchedule.objects.create(
        name="Main office",
        working_days=[0, 1, 2, 3, 4],
        start_time=time(8, 30),
        end_time=time(16, 30),
        slot_duration_minutes=30,
        default_capacity=2,
        effective_from=date(2026, 1, 1),
        created_by=user,
    )
    slot = AppointmentSlot.objects.create(
        schedule=schedule,
        date=date(2026, 1, 5),
        start_time=time(9, 0),
        end_time=time(9, 30),
        capacity=1,
        booked_count=0,
    )
    application = make_application()
    OfficeAppointment.objects.create(slot=slot, application=application, booked_by=user)
    slot.booked_count = 1
    slot.save()
    slot.booked_count = 2
    with pytest.raises(IntegrityError):
        slot.save()
