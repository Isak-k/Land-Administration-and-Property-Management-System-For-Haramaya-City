"""Land / parcel read API (Stage 1).

Exercises the four read-only endpoints end-to-end through the DRF test client
(session auth): role gating, the lean/full parcel and building shapes, the exact
nested relationship/boundary/application-link shapes, the privacy rules
(ownership and internal notes/remarks), the total absence of geometry, the
pagination/search/filtering/ordering conventions, 404 for unknown ids and the
GET-only contract.
"""

from decimal import Decimal

import pytest
from django.db import connection
from django.test import Client
from django.test.utils import CaptureQueriesContext
from django.urls import reverse

from apps.accounts.roles import RoleCode
from apps.land.models import (
    ApplicationParcel,
    Building,
    LandParcel,
    ParcelBoundaryReference,
    ParcelOwnership,
    ParcelRecordStatus,
    ParcelRelationship,
    ParcelRelationshipType,
)
from tests.helpers import (
    authenticated_client,
    make_application,
    make_parcel,
    make_person,
    make_user_for_role,
)

# --- expected shapes ----------------------------------------------------------

PARCEL_LIST_FIELDS = {
    "id",
    "local_reference",
    "official_land_id",
    "status",
    "status_display",
    "recorded_area_sqm",
    "created_at",
}

PARCEL_DETAIL_FIELDS = PARCEL_LIST_FIELDS | {
    "confirmed_at",
    "notes",
    "updated_at",
    "buildings",
    "ownerships",
    "outgoing_relationships",
    "incoming_relationships",
    "boundary_references",
    "application_parcels",
}

BUILDING_LIST_FIELDS = {
    "id",
    "land_parcel_id",
    "land_parcel_local_reference",
    "local_reference",
    "name",
    "number_of_floors",
    "created_at",
}

BUILDING_DETAIL_FIELDS = BUILDING_LIST_FIELDS | {
    "description",
    "notes",
    "updated_at",
}

OWNERSHIP_FIELDS = {"id", "person", "ownership_share_percent", "remarks"}
RELATIONSHIP_FIELDS = {
    "id",
    "source_parcel",
    "result_parcel",
    "relationship_type",
    "relationship_type_display",
    "application",
    "application_reference",
    "remarks",
    "created_at",
}
BOUNDARY_REFERENCE_FIELDS = {
    "id",
    "land_parcel",
    "neighboring_parcel",
    "neighboring_parcel_reference",
    "direction_or_side",
    "reference_description",
    "created_at",
}
APPLICATION_PARCEL_FIELDS = {"id", "application", "application_reference", "remarks"}

READ_ROLES = (
    RoleCode.MANAGER,
    RoleCode.ADMINISTRATOR,
    RoleCode.REGISTRATION_OFFICER,
    RoleCode.CADASTRAL_SURVEYOR,
)
OWNERSHIP_ROLES = (RoleCode.MANAGER, RoleCode.ADMINISTRATOR, RoleCode.REGISTRATION_OFFICER)


# --- helpers ------------------------------------------------------------------


def _rows(response):
    body = response.json()
    if isinstance(body, dict) and "results" in body:
        return body["results"]
    return body


def _parcel(**kwargs) -> LandParcel:
    kwargs.setdefault("local_reference", "LP-001")
    return make_parcel(**kwargs)


def _rich_parcel() -> LandParcel:
    """A parcel with one of every nested sub-resource, all carrying notes."""
    parcel = _parcel(
        local_reference="LP-RICH",
        official_land_id="OFFICIAL-1",
        status=ParcelRecordStatus.CONFIRMED,
        notes="parcel internal note",
    )
    Building.objects.create(
        land_parcel=parcel,
        local_reference="B-1",
        name="Main house",
        description="Two-storey residence",
        number_of_floors=2,
        notes="building internal note",
    )
    ParcelOwnership.objects.create(
        land_parcel=parcel,
        person=make_person(first_name="Owner", last_name="One"),
        ownership_share_percent=Decimal("60.00"),
        remarks="ownership internal note",
    )
    ParcelOwnership.objects.create(
        land_parcel=parcel,
        person=make_person(first_name="Owner", last_name="Two"),
        ownership_share_percent=Decimal("40.00"),
    )
    other = _parcel(local_reference="LP-OTHER")
    neighbor = _parcel(local_reference="LP-NEIGHBOUR")
    application = make_application()
    ParcelRelationship.objects.create(
        source_parcel=parcel,
        result_parcel=other,
        relationship_type=ParcelRelationshipType.TRANSFER,
        application=application,
        remarks="relationship internal note",
    )
    ParcelBoundaryReference.objects.create(
        land_parcel=parcel,
        neighboring_parcel=neighbor,
        direction_or_side="NORTH",
        reference_description="boundary internal note",
    )
    ParcelBoundaryReference.objects.create(
        land_parcel=parcel,
        neighboring_parcel=None,
        direction_or_side="SOUTH",
        reference_description="fence along the road",
    )
    ApplicationParcel.objects.create(
        application=application,
        land_parcel=parcel,
        remarks="application link internal note",
    )
    return parcel


def _parcel_detail(client, parcel) -> dict:
    return client.get(reverse("parcel-detail", args=[parcel.pk])).json()


# --- endpoints, authentication and roles --------------------------------------


@pytest.mark.django_db
def test_all_four_endpoints_respond_200_for_manager():
    parcel = _rich_parcel()
    building = Building.objects.first()
    client = authenticated_client(make_user_for_role(RoleCode.MANAGER))

    assert client.get(reverse("parcel-list")).status_code == 200
    assert client.get(reverse("parcel-detail", args=[parcel.pk])).status_code == 200
    assert client.get(reverse("building-list")).status_code == 200
    assert client.get(reverse("building-detail", args=[building.pk])).status_code == 200


@pytest.mark.django_db
@pytest.mark.parametrize("code", READ_ROLES)
def test_each_read_role_can_list_and_retrieve(code):
    parcel = _parcel()
    building = Building.objects.create(land_parcel=parcel, name="House")
    client = authenticated_client(make_user_for_role(code))

    assert client.get(reverse("parcel-list")).status_code == 200
    assert client.get(reverse("parcel-detail", args=[parcel.pk])).status_code == 200
    assert client.get(reverse("building-list")).status_code == 200
    assert client.get(reverse("building-detail", args=[building.pk])).status_code == 200


@pytest.mark.django_db
def test_applicant_is_refused_with_403_on_every_endpoint():
    parcel = _parcel()
    building = Building.objects.create(land_parcel=parcel, name="House")
    client = authenticated_client(make_user_for_role(RoleCode.APPLICANT))

    assert client.get(reverse("parcel-list")).status_code == 403
    assert client.get(reverse("parcel-detail", args=[parcel.pk])).status_code == 403
    assert client.get(reverse("building-list")).status_code == 403
    assert client.get(reverse("building-detail", args=[building.pk])).status_code == 403


@pytest.mark.django_db
def test_unauthenticated_requests_are_refused():
    # With the project's session-only authentication DRF refuses an anonymous
    # request without a WWW-Authenticate challenge, so the status is 403 (the
    # same behaviour every other protected endpoint exhibits). Accept either.
    parcel = _parcel()
    building = Building.objects.create(land_parcel=parcel, name="House")
    client = Client()

    assert client.get(reverse("parcel-list")).status_code in (401, 403)
    assert client.get(reverse("parcel-detail", args=[parcel.pk])).status_code in (401, 403)
    assert client.get(reverse("building-list")).status_code in (401, 403)
    assert client.get(reverse("building-detail", args=[building.pk])).status_code in (401, 403)


@pytest.mark.django_db
def test_unknown_ids_return_404():
    client = authenticated_client(make_user_for_role(RoleCode.MANAGER))

    assert client.get(reverse("parcel-detail", args=[999999])).status_code == 404
    assert client.get(reverse("building-detail", args=[999999])).status_code == 404


# --- parcel shapes ------------------------------------------------------------


@pytest.mark.django_db
def test_parcel_list_is_lean_and_exact():
    _parcel()
    client = authenticated_client(make_user_for_role(RoleCode.MANAGER))

    row = _rows(client.get(reverse("parcel-list")))[0]

    assert set(row) == PARCEL_LIST_FIELDS
    assert "geometry" not in row
    assert "notes" not in row


@pytest.mark.django_db
def test_parcel_detail_full_shape_for_manager():
    parcel = _rich_parcel()
    client = authenticated_client(make_user_for_role(RoleCode.MANAGER))

    body = _parcel_detail(client, parcel)

    assert set(body) == PARCEL_DETAIL_FIELDS
    assert body["notes"] == "parcel internal note"
    assert isinstance(body["buildings"], list)
    assert isinstance(body["ownerships"], list)
    assert isinstance(body["outgoing_relationships"], list)
    assert isinstance(body["incoming_relationships"], list)
    assert isinstance(body["boundary_references"], list)
    assert isinstance(body["application_parcels"], list)


@pytest.mark.django_db
def test_parcel_detail_omits_ownerships_key_and_notes_for_surveyor():
    parcel = _rich_parcel()
    client = authenticated_client(make_user_for_role(RoleCode.CADASTRAL_SURVEYOR))

    body = _parcel_detail(client, parcel)

    # The whole key is omitted (not returned empty) and notes are gone.
    assert "ownerships" not in body
    assert "notes" not in body
    assert set(body) == PARCEL_DETAIL_FIELDS - {"ownerships", "notes"}
    # Nested ownership is not reachable through any other path either.
    assert "ownerships" not in body["buildings"][0]


# --- ownership privacy --------------------------------------------------------


@pytest.mark.django_db
@pytest.mark.parametrize("code", OWNERSHIP_ROLES)
def test_ownership_roles_see_shares_and_minimal_person(code):
    parcel = _rich_parcel()
    client = authenticated_client(make_user_for_role(code))

    ownerships = _parcel_detail(client, parcel)["ownerships"]

    assert len(ownerships) == 2
    first = ownerships[0]
    assert set(first) == OWNERSHIP_FIELDS
    assert set(first["person"]) == {"id", "full_name"}
    # Sensitive identity fields are never present.
    assert "national_id" not in first["person"]
    assert "phone" not in first["person"]
    assert "email" not in first["person"]


@pytest.mark.django_db
def test_surveyor_never_receives_ownership_identity_or_shares():
    parcel = _rich_parcel()
    client = authenticated_client(make_user_for_role(RoleCode.CADASTRAL_SURVEYOR))

    body = _parcel_detail(client, parcel)
    raw = client.get(reverse("parcel-detail", args=[parcel.pk])).content.decode()

    assert "ownerships" not in body
    assert "ownership_share_percent" not in raw
    assert "ownership internal note" not in raw


# --- building shapes ----------------------------------------------------------


@pytest.mark.django_db
def test_building_list_shape_and_parcel_reference():
    parcel = _parcel(local_reference="LP-9")
    Building.objects.create(land_parcel=parcel, name="House", number_of_floors=3)
    client = authenticated_client(make_user_for_role(RoleCode.MANAGER))

    row = _rows(client.get(reverse("building-list")))[0]

    assert set(row) == BUILDING_LIST_FIELDS
    assert row["land_parcel_id"] == parcel.pk
    assert row["land_parcel_local_reference"] == "LP-9"
    assert "description" not in row
    assert "notes" not in row
    assert "footprint_geometry" not in row


@pytest.mark.django_db
def test_building_detail_shape_and_notes_visibility():
    parcel = _parcel()
    building = Building.objects.create(
        land_parcel=parcel,
        local_reference="B-1",
        name="House",
        description="A residence",
        number_of_floors=2,
        notes="building internal note",
    )
    manager = authenticated_client(make_user_for_role(RoleCode.MANAGER))
    surveyor = authenticated_client(make_user_for_role(RoleCode.CADASTRAL_SURVEYOR))

    manager_body = manager.get(reverse("building-detail", args=[building.pk])).json()
    assert set(manager_body) == BUILDING_DETAIL_FIELDS
    assert manager_body["notes"] == "building internal note"
    assert manager_body["description"] == "A residence"
    assert "footprint_geometry" not in manager_body

    surveyor_body = surveyor.get(reverse("building-detail", args=[building.pk])).json()
    assert set(surveyor_body) == BUILDING_DETAIL_FIELDS - {"notes"}
    # Description is descriptive content, not an internal note: still visible.
    assert surveyor_body["description"] == "A residence"


# --- internal notes / remarks rule --------------------------------------------


@pytest.mark.django_db
def test_manager_sees_all_internal_notes_and_remarks():
    parcel = _rich_parcel()
    body = _parcel_detail(authenticated_client(make_user_for_role(RoleCode.MANAGER)), parcel)

    assert body["notes"] == "parcel internal note"
    assert body["buildings"][0]["notes"] == "building internal note"
    assert body["ownerships"][0]["remarks"] == "ownership internal note"
    assert body["outgoing_relationships"][0]["remarks"] == "relationship internal note"
    assert any(
        ref["reference_description"] == "boundary internal note"
        for ref in body["boundary_references"]
    )
    assert body["application_parcels"][0]["remarks"] == "application link internal note"


@pytest.mark.django_db
def test_surveyor_sees_no_internal_notes_or_remarks_anywhere():
    parcel = _rich_parcel()
    # The rich parcel is only a *source* of its relationship, so add an incoming
    # one as well to exercise both history directions.
    ParcelRelationship.objects.create(
        source_parcel=_parcel(local_reference="LP-SRC"),
        result_parcel=parcel,
        relationship_type=ParcelRelationshipType.MERGER,
        remarks="incoming relationship internal note",
    )
    body = _parcel_detail(authenticated_client(make_user_for_role(RoleCode.CADASTRAL_SURVEYOR)), parcel)

    assert "notes" not in body
    assert "notes" not in body["buildings"][0]
    assert "remarks" not in body["outgoing_relationships"][0]
    assert body["incoming_relationships"]
    assert "remarks" not in body["incoming_relationships"][0]
    assert all("reference_description" not in ref for ref in body["boundary_references"])
    assert "remarks" not in body["application_parcels"][0]


# --- nested shapes ------------------------------------------------------------


@pytest.mark.django_db
def test_nested_relationship_shape_and_values():
    parcel = _rich_parcel()
    body = _parcel_detail(authenticated_client(make_user_for_role(RoleCode.MANAGER)), parcel)

    relationship = body["outgoing_relationships"][0]
    assert set(relationship) == RELATIONSHIP_FIELDS
    assert isinstance(relationship["source_parcel"], int)
    assert isinstance(relationship["result_parcel"], int)
    assert relationship["relationship_type"] == ParcelRelationshipType.TRANSFER
    assert relationship["relationship_type_display"]
    assert isinstance(relationship["application"], int)
    assert relationship["application_reference"]
    # The parcel is the source of this relationship, not the result.
    assert body["incoming_relationships"] == []


@pytest.mark.django_db
def test_nested_relationship_application_nullable():
    result = _parcel(local_reference="LP-RESULT")
    source = _parcel(local_reference="LP-SOURCE")
    ParcelRelationship.objects.create(
        source_parcel=source,
        result_parcel=result,
        relationship_type=ParcelRelationshipType.MERGER,
    )
    body = _parcel_detail(authenticated_client(make_user_for_role(RoleCode.MANAGER)), source)

    relationship = body["outgoing_relationships"][0]
    assert relationship["application"] is None
    assert relationship["application_reference"] is None


@pytest.mark.django_db
def test_nested_boundary_reference_shape_and_values():
    parcel = _rich_parcel()
    body = _parcel_detail(authenticated_client(make_user_for_role(RoleCode.MANAGER)), parcel)

    with_neighbor = next(r for r in body["boundary_references"] if r["neighboring_parcel"])
    textual = next(r for r in body["boundary_references"] if not r["neighboring_parcel"])

    assert set(with_neighbor) == BOUNDARY_REFERENCE_FIELDS
    assert with_neighbor["land_parcel"] == parcel.pk
    assert with_neighbor["neighboring_parcel_reference"] == "LP-NEIGHBOUR"
    assert textual["neighboring_parcel"] is None
    assert textual["neighboring_parcel_reference"] is None
    assert textual["reference_description"] == "fence along the road"


@pytest.mark.django_db
def test_nested_application_parcel_shape_and_values():
    parcel = _rich_parcel()
    body = _parcel_detail(authenticated_client(make_user_for_role(RoleCode.MANAGER)), parcel)

    link = body["application_parcels"][0]
    assert set(link) == APPLICATION_PARCEL_FIELDS
    assert isinstance(link["application"], int)
    assert isinstance(link["application_reference"], str)


# --- geometry exclusion -------------------------------------------------------


@pytest.mark.django_db
def test_geometry_is_never_serialized():
    parcel = _rich_parcel()  # carries a polygon geometry
    building = Building.objects.first()
    client = authenticated_client(make_user_for_role(RoleCode.MANAGER))

    parcel_body = client.get(reverse("parcel-detail", args=[parcel.pk])).json()
    building_body = client.get(reverse("building-detail", args=[building.pk])).json()
    raw = client.get(reverse("parcel-detail", args=[parcel.pk])).content.decode()

    assert "geometry" not in parcel_body
    assert "footprint_geometry" not in building_body
    assert "coordinates" not in raw
    assert "SRID" not in raw
    assert "Polygon" not in raw


# --- GET-only -----------------------------------------------------------------


@pytest.mark.django_db
@pytest.mark.parametrize("method", ["post", "put", "patch", "delete"])
def test_write_methods_are_not_allowed_on_parcels(method):
    parcel = _parcel()
    client = authenticated_client(make_user_for_role(RoleCode.MANAGER))

    response = getattr(client, method)(
        reverse("parcel-detail", args=[parcel.pk]),
        {},
        content_type="application/json",
    )
    assert response.status_code == 405
    assert client.get(reverse("parcel-list")).status_code == 200


@pytest.mark.django_db
@pytest.mark.parametrize("method", ["post", "put", "patch", "delete"])
def test_write_methods_are_not_allowed_on_buildings(method):
    parcel = _parcel()
    building = Building.objects.create(land_parcel=parcel, name="House")
    client = authenticated_client(make_user_for_role(RoleCode.MANAGER))

    response = getattr(client, method)(
        reverse("building-detail", args=[building.pk]),
        {},
        content_type="application/json",
    )
    assert response.status_code == 405


@pytest.mark.django_db
def test_no_records_are_created_or_changed_by_reads():
    _parcel()
    client = authenticated_client(make_user_for_role(RoleCode.MANAGER))

    client.get(reverse("parcel-list"))
    client.get(reverse("building-list"))

    assert LandParcel.objects.count() == 1
    assert Building.objects.count() == 0


# --- pagination / search / filtering / ordering -------------------------------


@pytest.mark.django_db
def test_parcel_pagination_envelope():
    for index in range(12):
        _parcel(local_reference=f"LP-{index:03d}")
    client = authenticated_client(make_user_for_role(RoleCode.MANAGER))

    page_one = client.get(reverse("parcel-list")).json()

    assert set(page_one) == {"count", "next", "previous", "results"}
    assert page_one["count"] == 12
    assert len(page_one["results"]) == 10  # test PAGE_SIZE
    assert page_one["next"] is not None
    assert page_one["previous"] is None

    page_two = client.get(reverse("parcel-list"), {"page": 2}).json()
    assert len(page_two["results"]) == 2


@pytest.mark.django_db
def test_parcel_search_matches_reference_and_official_id():
    _parcel(local_reference="LP-ALPHA")
    _parcel(local_reference="LP-BETA", official_land_id="OFFICIAL-BETA")
    client = authenticated_client(make_user_for_role(RoleCode.MANAGER))

    by_reference = _rows(client.get(reverse("parcel-list"), {"search": "alpha"}))
    by_official = _rows(client.get(reverse("parcel-list"), {"search": "OFFICIAL-BETA"}))

    assert [row["local_reference"] for row in by_reference] == ["LP-ALPHA"]
    assert [row["local_reference"] for row in by_official] == ["LP-BETA"]


@pytest.mark.django_db
def test_parcel_status_filter_and_ordering():
    _parcel(local_reference="LP-002", status=ParcelRecordStatus.CONFIRMED)
    _parcel(local_reference="LP-001", status=ParcelRecordStatus.DRAFT)
    _parcel(local_reference="LP-003", status=ParcelRecordStatus.CONFIRMED)
    client = authenticated_client(make_user_for_role(RoleCode.MANAGER))

    confirmed = _rows(client.get(reverse("parcel-list"), {"status": "CONFIRMED"}))
    assert {row["local_reference"] for row in confirmed} == {"LP-002", "LP-003"}

    ordered = _rows(client.get(reverse("parcel-list"), {"ordering": "local_reference"}))
    assert [row["local_reference"] for row in ordered] == ["LP-001", "LP-002", "LP-003"]

    descending = _rows(client.get(reverse("parcel-list"), {"ordering": "-local_reference"}))
    assert [row["local_reference"] for row in descending] == ["LP-003", "LP-002", "LP-001"]


@pytest.mark.django_db
def test_building_search_ordering_and_parcel_filter():
    first = _parcel(local_reference="LP-A")
    second = _parcel(local_reference="LP-B")
    Building.objects.create(land_parcel=first, name="Alpha hall")
    Building.objects.create(land_parcel=first, name="Beta hall")
    Building.objects.create(land_parcel=second, name="Gamma hall")
    client = authenticated_client(make_user_for_role(RoleCode.MANAGER))

    filtered = _rows(client.get(reverse("building-list"), {"land_parcel": first.pk}))
    assert {row["name"] for row in filtered} == {"Alpha hall", "Beta hall"}

    searched = _rows(client.get(reverse("building-list"), {"search": "gamma"}))
    assert [row["name"] for row in searched] == ["Gamma hall"]

    ordered = _rows(client.get(reverse("building-list"), {"ordering": "-name"}))
    assert [row["name"] for row in ordered] == ["Gamma hall", "Beta hall", "Alpha hall"]


# --- query efficiency ---------------------------------------------------------


@pytest.mark.django_db
def test_parcel_detail_query_count_is_independent_of_nested_rows():
    # A parcel with one building vs one with five: prefetching must keep the
    # number of queries constant (no N+1 on the nested sub-resources).
    small = _parcel(local_reference="LP-SMALL")
    Building.objects.create(land_parcel=small, name="One")
    large = _parcel(local_reference="LP-LARGE")
    for index in range(5):
        Building.objects.create(land_parcel=large, name=f"B{index}")
    client = authenticated_client(make_user_for_role(RoleCode.MANAGER))

    with CaptureQueriesContext(connection) as small_ctx:
        client.get(reverse("parcel-detail", args=[small.pk]))
    with CaptureQueriesContext(connection) as large_ctx:
        client.get(reverse("parcel-detail", args=[large.pk]))

    assert len(small_ctx.captured_queries) == len(large_ctx.captured_queries)
