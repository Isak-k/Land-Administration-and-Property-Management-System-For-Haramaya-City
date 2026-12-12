"""Guard: the approved 27 entities must remain present as Django models."""

from apps.accounts.models import Person, Role, UserAccount
from apps.applications.models import (
    Application,
    ApplicationParticipant,
    ApplicationType,
    AuthorizedRepresentative,
)
from apps.appointments.models import AppointmentSchedule, AppointmentSlot, OfficeAppointment
from apps.audit.models import ActivityLog
from apps.central_integration.models import CentralSubmission, CorrectionRequest
from apps.certificates.models import Certificate, CertificateDelivery
from apps.common.models import Category
from apps.documents.models import ApplicationDocument, DocumentRequirement, SupportingDocument
from apps.land.models import (
    ApplicationParcel,
    Building,
    LandParcel,
    ParcelBoundaryReference,
    ParcelOwnership,
    ParcelRelationship,
)
from apps.surveying.models import GISFile, SurveyTask

APPROVED_ENTITIES = {
    "Person": Person,
    "UserAccount": UserAccount,
    "Role": Role,
    "ApplicationType": ApplicationType,
    "Application": Application,
    "ApplicationParticipant": ApplicationParticipant,
    "AuthorizedRepresentative": AuthorizedRepresentative,
    "DocumentRequirement": DocumentRequirement,
    "SupportingDocument": SupportingDocument,
    "ApplicationDocument": ApplicationDocument,
    "AppointmentSchedule": AppointmentSchedule,
    "AppointmentSlot": AppointmentSlot,
    "OfficeAppointment": OfficeAppointment,
    "SurveyTask": SurveyTask,
    "GISFile": GISFile,
    "LandParcel": LandParcel,
    "ApplicationParcel": ApplicationParcel,
    "ParcelOwnership": ParcelOwnership,
    "Building": Building,
    "ParcelRelationship": ParcelRelationship,
    "ParcelBoundaryReference": ParcelBoundaryReference,
    "CentralSubmission": CentralSubmission,
    "CorrectionRequest": CorrectionRequest,
    "Certificate": Certificate,
    "CertificateDelivery": CertificateDelivery,
    "ActivityLog": ActivityLog,
    "Category": Category,
}


def test_all_twenty_seven_approved_entities_are_models():
    assert len(APPROVED_ENTITIES) == 27
    for name, model in APPROVED_ENTITIES.items():
        assert model.__name__ == name
        assert model._meta.abstract is False
