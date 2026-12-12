"""Development settings.

Permissive enough to work locally, but still explicit: origins/hosts come from
the environment and the database is a local PostGIS instance.
"""

from .base import *  # noqa: F401,F403
from .base import env

DEBUG = env.bool("DJANGO_DEBUG", default=True)

ALLOWED_HOSTS = env.list(
    "DJANGO_ALLOWED_HOSTS",
    default=["localhost", "127.0.0.1", "0.0.0.0"],
)

# Never enable this outside local development.
CORS_ALLOW_ALL_ORIGINS = False
