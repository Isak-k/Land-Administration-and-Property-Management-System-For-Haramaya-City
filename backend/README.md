# Haramaya Land Administration — backend

Django / GeoDjango / Django REST Framework foundation for the Haramaya City
Land Administration and Property Management System. Phase 1 implements the
approved 27-entity data model, private file storage, tests and local
development configuration. Business workflow APIs are intentionally not
implemented yet.

Frontend source is owned by another developer. Do not change it from this
project.

## Prerequisites

- Python 3.12+ (3.13 is fine)
- PostgreSQL with the **PostGIS** extension
- GDAL and GEOS (required by GeoDjango)

On Windows, if GDAL/GEOS are not on `PATH`, set `GDAL_LIBRARY_PATH` and
`GEOS_LIBRARY_PATH` in `backend/.env` to the installed DLL files.

Create a dedicated role and a PostGIS-enabled database, for example:

```sql
CREATE USER haramaya_user WITH PASSWORD 'choose-a-strong-password';
CREATE DATABASE haramaya_land_db OWNER haramaya_user;
\c haramaya_land_db
CREATE EXTENSION IF NOT EXISTS postgis;
```

The role name, database name and password must match `DB_USER`, `DB_NAME` and
`DB_PASSWORD` in `backend/.env`.

## Setup

From the repository root:

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r backend\requirements-dev.txt
copy backend\.env.example backend\.env
```

Edit `backend/.env` so `DB_NAME`, `DB_USER`, `DB_PASSWORD`, `DB_HOST` and
`DB_PORT` match your PostGIS instance. Do not commit `.env`.

Then:

```powershell
cd backend
python manage.py migrate
python manage.py createsuperuser
python manage.py runserver
```

- Health: `GET http://127.0.0.1:8000/api/health/`
- Readiness: `GET http://127.0.0.1:8000/api/health/ready/`
- Django admin (development inspection only): `http://127.0.0.1:8000/admin/`

Django admin is **not** the application UI and must not be exposed as a
substitute for the React frontend. In production keep it off the public
internet, restrict `ALLOWED_HOSTS`, and use `config.settings.production`.

## Tests

```powershell
cd backend
pytest
```

Tests expect a PostGIS database (see the `DB_*` variables). They use
`config.settings.test`.

pytest creates a throwaway `test_<DB_NAME>` database, so the role in `DB_USER`
needs the `CREATEDB` privilege, and that new database needs the **PostGIS**
extension. Creating the extension requires a superuser, so grant `CREATEDB`
and install PostGIS into `template1` once as a superuser — every database
created afterwards (including the test database) then inherits it:

```sql
ALTER ROLE haramaya_user CREATEDB;
\c template1
CREATE EXTENSION IF NOT EXISTS postgis;
```

## Environment variables

See `backend/.env.example`. Important variables:

| Variable | Purpose |
| --- | --- |
| `DJANGO_SECRET_KEY` | Required in production |
| `DJANGO_DEBUG` | Must be `False` in production |
| `DJANGO_ALLOWED_HOSTS` | Required in production |
| `DB_NAME` / `DB_USER` / `DB_PASSWORD` / `DB_HOST` / `DB_PORT` | PostgreSQL + PostGIS connection parts |
| `DATABASE_URL` | Optional single URL (`postgis://user:pass@host:5432/dbname`) that overrides the `DB_*` variables |
| `CORS_ALLOWED_ORIGINS` / `CSRF_TRUSTED_ORIGINS` | Explicit frontend origins only |
| `PARCEL_GEOMETRY_SRID` | SRID used for parcel/building geometry (default `4326`) |
| `PRIVATE_MEDIA_ROOT` | Directory for applicant documents, GIS files and certificates |
| `GDAL_LIBRARY_PATH` / `GEOS_LIBRARY_PATH` | Optional native library paths |

Never put production secrets in source control.

## Coordinate reference system (CRS)

`LandParcel.geometry` and `Building.footprint_geometry` use
`PARCEL_GEOMETRY_SRID`, defaulting to **EPSG:4326 (WGS 84)**. That default is
an explicit, common interchange CRS. It is **not** a claim that WGS 84 is the
official CRS for Haramaya cadastral work.

**Assumption requiring confirmation:** the authority must name the official
local CRS (and any transformation) before production survey data is stored as
legally authoritative geometry.

## Central Land Administration Server

There is **no live integration**. `apps.central_integration.adapter` is an
isolated boundary that currently raises until the API, authentication, schema,
exchange protocol and file formats are confirmed.

Until then, `CentralSubmission` records a local package and supports
**manual / file-based exchange** tracking only. This system does not invent
official Land IDs or certificate outcomes; those remain the central
authority's responsibility.

## Private files

Supporting documents, GIS uploads and certificate scans use
`PrivateFileSystemStorage`. `base_url` is `None`, so Django never builds a
public URL. Downloads must go through authorization-checked views (later
phase). Do not serve `PRIVATE_MEDIA_ROOT` from nginx/Apache as static media.

## Production hardening (not enabled in development)

`config.settings.production` requires `DJANGO_SECRET_KEY` and
`DJANGO_ALLOWED_HOSTS`, disables the browsable API, and turns on HTTPS
cookies, HSTS and SSL redirect. Do not set `CORS_ALLOW_ALL_ORIGINS` or
`DEBUG=True` in production.

## Apps

| App | Approved entities |
| --- | --- |
| `accounts` | Person, UserAccount, Role |
| `applications` | ApplicationType, Application, ApplicationParticipant, AuthorizedRepresentative |
| `documents` | DocumentRequirement, SupportingDocument, ApplicationDocument |
| `appointments` | AppointmentSchedule, AppointmentSlot, OfficeAppointment |
| `surveying` | SurveyTask, GISFile |
| `land` | LandParcel, ApplicationParcel, ParcelOwnership, Building, ParcelRelationship, ParcelBoundaryReference |
| `central_integration` | CentralSubmission, CorrectionRequest |
| `certificates` | Certificate, CertificateDelivery |
| `audit` | ActivityLog |
| `common` | Category |

## API contract

Phase 1 does not publish a business API. `docs/API/API_CONTRACT.md` should be
updated only after agreement with the frontend developer.

## Other assumptions requiring confirmation

- Exact document requirement catalogues and mandatory-original rules.
- Authoritative application status transitions and who may perform them.
- Whether ownership shares on a parcel must always sum to 100%.
- Official local CRS (see above).
- Electronic protocol for the central authority (see above).
