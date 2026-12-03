"""Settings for the test suite: the real settings plus a throwaway secret key (DEBUG stays off, as in production)."""
import os

os.environ.setdefault("DJANGO_SECRET_KEY", "test-only-not-secret")

from .settings import *  # noqa: E402,F401,F403
from .settings import MIDDLEWARE  # noqa: E402

# WhiteNoise serves files collected by `collectstatic`, which only runs when deploying; tests don't need it.
MIDDLEWARE = [m for m in MIDDLEWARE if not m.startswith("whitenoise.")]
