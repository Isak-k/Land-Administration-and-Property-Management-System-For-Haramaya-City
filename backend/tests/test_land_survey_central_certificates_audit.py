from decimal import Decimal

import pytest
from django.core.exceptions import ValidationError
from django.core.files.base import ContentFile
from django.db import IntegrityError, transaction

from apps.audit.models import ActivityLog
from apps.central_integration.adapter import CentralIntegrationError, get_central_client
from apps.central_integration.models import CentralSubmission, CorrectionRequest
from apps.certificates.models import Certificate, CertificateDelivery
from apps.common.models import Category, CategoryType
from apps.land.models import (
    ApplicationParcel,
    Building,
    LandParcel,
    ParcelBoundaryReference,
    ParcelOwnership,
    ParcelRelationship,
    ParcelRelationshipType,
)
from apps.surveying.models import GISFile, GISFileType, SurveyTask
from tests.helpers import make_application, make_parcel, make_person, make_user, sample_polygon


@pytest.mark.django_db
def test_category_unique_per_type_and_code():
    Category.objects.create(category_type=CategoryType.DOCUMENT, code="ID", name="Identity")
    with pytest.raises(IntegrityError):
        with transaction.atomic():
            Category.objects.create(category_type=CategoryType.DOCUMENT, code="ID", name="Other")
    Category.objects.create(category_type=CategoryType.PARCEL, code="ID", name="Parcel id type")


@pytest.mark.django_db
def test_land_parcel_geometry_and_optional_official_id():
    parcel = make_parcel(official_land_id=None)
    assert parcel.geometry is not None
    assert parcel.geometry.srid == 4326
    assert parcel.official_land_id is None
    LandParcel.objects.create(local_reference="LP-002", geometry=sample_polygon(), official_land_id="AUTH-99")
    with pytest.raises(IntegrityError):
        LandParcel.objects.create(
            local_reference="LP-003",
            geometry=sample_polygon(),
            official_land_id="AUTH-99",
        )


@pytest.mark.django_db
def test_parcel_has_no_land_use_category_fk():
    field_names = {f.name for f in LandParcel._meta.get_fields()}
    assert "category" not in field_names
    assert "land_use" not in field_names


@pytest.mark.django_db
def test_parcel_ownership_share_range_and_joint_owners():
    parcel = make_parcel()
    a = make_person(national_id="O1")
    b = make_person(first_name="Joint", last_name="Owner", national_id="O2")
    ParcelOwnership.objects.create(land_parcel=parcel, person=a, ownership_share_percent=Decimal("60.00"))
    ParcelOwnership.objects.create(land_parcel=parcel, person=b, ownership_share_percent=Decimal("40.00"))
    assert "is_current" not in {f.name for f in ParcelOwnership._meta.get_fields()}
    bad = ParcelOwnership(land_parcel=parcel, person=make_person(first_name="X", last_name="Y", national_id="O3"), ownership_share_percent=Decimal("0"))
    with pytest.raises(ValidationError):
        bad.full_clean()


@pytest.mark.django_db
def test_application_parcel_building_and_relationships():
    application = make_application()
    source = make_parcel(local_reference="SRC")
    result = make_parcel(local_reference="RES")
    ApplicationParcel.objects.create(application=application, land_parcel=source)
    Building.objects.create(land_parcel=source, name="House A", number_of_floors=2)
    ParcelRelationship.objects.create(
        source_parcel=source,
        result_parcel=result,
        relationship_type=ParcelRelationshipType.SUBDIVISION,
        application=application,
    )
    ParcelBoundaryReference.objects.create(
        land_parcel=source,
        neighboring_parcel=result,
        direction_or_side="North",
    )
    self_ref = ParcelBoundaryReference(land_parcel=source, neighboring_parcel=source)
    with pytest.raises(ValidationError):
        self_ref.full_clean()


@pytest.mark.django_db
def test_survey_task_and_gis_file_require_owner():
    application = make_application()
    surveyor = make_user(email="surveyor@example.com")
    task = SurveyTask.objects.create(application=application, assigned_surveyor=surveyor)
    parcel = make_parcel(local_reference="GIS-P")
    GISFile.objects.create(
        survey_task=task,
        land_parcel=parcel,
        file_type=GISFileType.GEOJSON,
        original_filename="plot.geojson",
        file=ContentFile(b"{}", name="plot.geojson"),
    )
    orphan = GISFile(
        file_type=GISFileType.GEOJSON,
        file=ContentFile(b"{}", name="orphan.geojson"),
    )
    with pytest.raises(IntegrityError):
        orphan.save()


@pytest.mark.django_db
def test_central_submission_and_unconfigured_adapter():
    application = make_application()
    submission = CentralSubmission.objects.create(application=application)
    CorrectionRequest.objects.create(central_submission=submission, description="Missing survey sheet")
    with pytest.raises(CentralIntegrationError):
        get_central_client().submit_application_package({"application_id": application.pk})


@pytest.mark.django_db
def test_certificate_and_delivery_do_not_invent_numbers():
    application = make_application()
    parcel = make_parcel(local_reference="CERT-P")
    certificate = Certificate.objects.create(application=application, land_parcel=parcel)
    assert certificate.official_certificate_number is None
    person = make_person()
    CertificateDelivery.objects.create(certificate=certificate, delivered_to=person)


@pytest.mark.django_db
def test_activity_log_has_no_change_or_delete_default_permissions():
    application = make_application()
    log = ActivityLog.objects.create(
        action="APPLICATION_SUBMITTED",
        entity_type="Application",
        entity_id=str(application.pk),
        application=application,
        details={"channel": application.channel},
    )
    perms = ActivityLog._meta.default_permissions
    assert "change" not in perms
    assert "delete" not in perms
    assert log.pk
