"""
Base Django settings shared by every environment.

Environment-specific overrides live in ``development.py``, ``test.py`` and
``production.py``. Anything that differs between environments (debug flag,
allowed hosts, database credentials, allowed origins, native library paths,
the parcel geometry SRID) is read from environment variables so that no secret
or machine-specific path is stored in source control.

See ``backend/.env.example`` for the complete list of supported variables.
"""

from pathlib import Path

import environ

# ``backend/`` directory (the folder that contains ``manage.py``).
BASE_DIR = Path(__file__).resolve().parent.parent.parent

env = environ.Env()
# Load ``backend/.env`` when present. This file is git-ignored and never committed.
environ.Env.read_env(BASE_DIR / ".env")

# --- Core ---------------------------------------------------------------------
# No real secret is stored here. Production must supply DJANGO_SECRET_KEY.
SECRET_KEY = env("DJANGO_SECRET_KEY", default="dev-insecure-key-change-me")
DEBUG = env.bool("DJANGO_DEBUG", default=False)
ALLOWED_HOSTS = env.list("DJANGO_ALLOWED_HOSTS", default=["localhost", "127.0.0.1"])

# --- Applications -------------------------------------------------------------
DJANGO_APPS = [
    "django.contrib.admin",
    "django.contrib.auth",
    "django.contrib.contenttypes",
    "django.contrib.sessions",
    "django.contrib.messages",
    "django.contrib.staticfiles",
    "django.contrib.gis",
]

THIRD_PARTY_APPS = [
    "rest_framework",
    "corsheaders",
]

LOCAL_APPS = [
    "apps.common",
    "apps.accounts",
    "apps.applications",
    "apps.documents",
    "apps.appointments",
    "apps.surveying",
    "apps.land",
    "apps.central_integration",
    "apps.certificates",
    "apps.audit",
]

INSTALLED_APPS = DJANGO_APPS + THIRD_PARTY_APPS + LOCAL_APPS

# --- Middleware ---------------------------------------------------------------
MIDDLEWARE = [
    "django.middleware.security.SecurityMiddleware",
    "corsheaders.middleware.CorsMiddleware",
    "django.contrib.sessions.middleware.SessionMiddleware",
    "django.middleware.common.CommonMiddleware",
    "django.middleware.csrf.CsrfViewMiddleware",
    "django.contrib.auth.middleware.AuthenticationMiddleware",
    "django.contrib.messages.middleware.MessageMiddleware",
    "django.middleware.clickjacking.XFrameOptionsMiddleware",
]

ROOT_URLCONF = "config.urls"

TEMPLATES = [
    {
        "BACKEND": "django.template.backends.django.DjangoTemplates",
        "DIRS": [BASE_DIR / "templates"],
        "APP_DIRS": True,
        "OPTIONS": {
            "context_processors": [
                "django.template.context_processors.debug",
                "django.template.context_processors.request",
                "django.contrib.auth.context_processors.auth",
                "django.contrib.messages.context_processors.messages",
            ],
        },
    },
]

WSGI_APPLICATION = "config.wsgi.application"
ASGI_APPLICATION = "config.asgi.application"

# --- Database (PostgreSQL + PostGIS) ------------------------------------------
# Credentials are read from discrete environment variables (DB_NAME, DB_USER,
# DB_PASSWORD, DB_HOST, DB_PORT) so nothing secret is stored in source control.
# A complete DATABASE_URL takes precedence when provided; production deployments
# commonly supply a single connection string instead of the individual parts.
DATABASE_URL = env("DATABASE_URL", default=None)
if DATABASE_URL:
    DATABASES = {"default": env.db_url_config(DATABASE_URL)}
else:
    DATABASES = {
        "default": {
            "ENGINE": "django.contrib.gis.db.backends.postgis",
            "NAME": env("DB_NAME", default="haramaya_land_db"),
            "USER": env("DB_USER", default="haramaya_user"),
            "PASSWORD": env("DB_PASSWORD", default=""),
            "HOST": env("DB_HOST", default="127.0.0.1"),
            "PORT": env("DB_PORT", default="5432"),
        }
    }
# GeoDjango's PostGIS backend must always be used for the spatial models.
DATABASES["default"]["ENGINE"] = "django.contrib.gis.db.backends.postgis"
DATABASES["default"].setdefault("OPTIONS", {})
DATABASES["default"]["CONN_MAX_AGE"] = env.int("DB_CONN_MAX_AGE", default=60)

# --- Authentication -----------------------------------------------------------
AUTH_USER_MODEL = "accounts.UserAccount"

AUTH_PASSWORD_VALIDATORS = [
    {"NAME": "django.contrib.auth.password_validation.UserAttributeSimilarityValidator"},
    {"NAME": "django.contrib.auth.password_validation.MinimumLengthValidator"},
    {"NAME": "django.contrib.auth.password_validation.CommonPasswordValidator"},
    {"NAME": "django.contrib.auth.password_validation.NumericPasswordValidator"},
]

# --- Internationalisation -----------------------------------------------------
LANGUAGE_CODE = env("DJANGO_LANGUAGE_CODE", default="en-us")
TIME_ZONE = env("DJANGO_TIME_ZONE", default="Africa/Addis_Ababa")
USE_I18N = True
USE_TZ = True

# --- Static and private media -------------------------------------------------
STATIC_URL = "/static/"
STATIC_ROOT = BASE_DIR / "staticfiles"

# General uploaded media root. It is intentionally NOT served by the web server
# (no media URL patterns are registered), so files are never publicly reachable.
MEDIA_ROOT = BASE_DIR / "media"

# All applicant documents, certificates and GIS uploads are written here through
# the "private" storage backend, which never exposes a public URL.
PRIVATE_MEDIA_ROOT = Path(env("PRIVATE_MEDIA_ROOT", default=str(BASE_DIR / "private_media")))
PRIVATE_MEDIA_URL = None  # never generate a public URL for private files

STORAGES = {
    "default": {"BACKEND": "django.core.files.storage.FileSystemStorage"},
    "staticfiles": {"BACKEND": "django.contrib.staticfiles.storage.StaticFilesStorage"},
    "private": {"BACKEND": "apps.common.storage.PrivateFileSystemStorage"},
}

DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"

# --- Parcel geometry / CRS ----------------------------------------------------
# SRID used for LandParcel geometry. The default (4326, WGS84) is a neutral,
# explicit default. The authoritative local CRS for official survey data MUST be
# confirmed with the authority before production use; see backend/README.md.
PARCEL_GEOMETRY_SRID = env.int("PARCEL_GEOMETRY_SRID", default=4326)

# --- Native GIS libraries (optional, mainly for Windows development) ----------
# When GDAL/GEOS are not on the system path, point these at the installed DLLs.
GDAL_LIBRARY_PATH = env("GDAL_LIBRARY_PATH", default=None)
GEOS_LIBRARY_PATH = env("GEOS_LIBRARY_PATH", default=None)

# --- Django REST Framework ----------------------------------------------------
REST_FRAMEWORK = {
    "DEFAULT_AUTHENTICATION_CLASSES": [
        "rest_framework.authentication.SessionAuthentication",
    ],
    # Secure by default: endpoints must opt in to anonymous access explicitly.
    "DEFAULT_PERMISSION_CLASSES": [
        "rest_framework.permissions.IsAuthenticated",
    ],
    "DEFAULT_PAGINATION_CLASS": "apps.common.pagination.StandardResultsSetPagination",
    "PAGE_SIZE": env.int("API_PAGE_SIZE", default=25),
    "DEFAULT_RENDERER_CLASSES": [
        "rest_framework.renderers.JSONRenderer",
        "rest_framework.renderers.BrowsableAPIRenderer",
    ],
    # No global throttling. The login view opts in to the "login" scope to slow
    # down credential-stuffing without affecting ordinary API traffic.
    "DEFAULT_THROTTLE_RATES": {
        "login": env("LOGIN_THROTTLE_RATE", default="30/min"),
    },
}

# --- CORS / CSRF --------------------------------------------------------------
# Only the explicitly listed frontend origins are trusted. Never wildcard.
CORS_ALLOWED_ORIGINS = env.list(
    "CORS_ALLOWED_ORIGINS",
    default=["http://localhost:5173", "http://127.0.0.1:5173"],
)
CORS_ALLOW_CREDENTIALS = True

CSRF_TRUSTED_ORIGINS = env.list(
    "CSRF_TRUSTED_ORIGINS",
    default=["http://localhost:5173", "http://127.0.0.1:5173"],
)

# --- Baseline security (production hardens further) ---------------------------
SESSION_COOKIE_HTTPONLY = True
SESSION_COOKIE_SAMESITE = "Lax"
CSRF_COOKIE_SAMESITE = "Lax"
# The SPA must be able to read the CSRF token from the cookie to echo it back in
# the X-CSRFToken header. The session cookie stays HttpOnly; only the CSRF token
# is exposed to JavaScript. See docs/API/API_CONTRACT.md, section 3.
CSRF_COOKIE_HTTPONLY = False
SECURE_CONTENT_TYPE_NOSNIFF = True
X_FRAME_OPTIONS = "DENY"

# --- Logging ------------------------------------------------------------------
LOGGING = {
    "version": 1,
    "disable_existing_loggers": False,
    "formatters": {
        "standard": {"format": "[{asctime}] {levelname} {name}: {message}", "style": "{"},
    },
    "handlers": {
        "console": {"class": "logging.StreamHandler", "formatter": "standard"},
    },
    "root": {"handlers": ["console"], "level": env("DJANGO_LOG_LEVEL", default="INFO")},
}
