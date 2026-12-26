import os
from pathlib import Path
from urllib.parse import unquote, urlparse

from django.core.exceptions import ImproperlyConfigured
BASE_DIR = Path(__file__).resolve().parent.parent
SECRET_KEY = os.environ.get("TOWNLIGHT_SECRET_KEY", "local-demo-only-change-before-deployment")
DEBUG = os.environ.get("TOWNLIGHT_DEBUG", "1") == "1"
if not DEBUG and (len(SECRET_KEY) < 50 or SECRET_KEY == "local-demo-only-change-before-deployment"):
    raise ImproperlyConfigured("Set a unique TOWNLIGHT_SECRET_KEY of at least 50 characters for deployment")
ALLOWED_HOSTS = os.environ.get("TOWNLIGHT_ALLOWED_HOSTS", "localhost,127.0.0.1,testserver").split(",")
CSRF_TRUSTED_ORIGINS = [item for item in os.environ.get("TOWNLIGHT_CSRF_TRUSTED_ORIGINS", "").split(",") if item]
CSRF_FAILURE_VIEW = "website.records_views.csrf_failure"
SESSION_COOKIE_SECURE = not DEBUG
SESSION_ENGINE = "website.session_store"
CSRF_COOKIE_SECURE = not DEBUG
SECURE_SSL_REDIRECT = not DEBUG
SECURE_HSTS_SECONDS = 31536000 if not DEBUG else 0
# Enable only behind a proxy which removes incoming forwarded headers and sets
# X-Forwarded-Proto itself. The default never trusts a caller-supplied header.
if os.environ.get("TOWNLIGHT_TRUST_TLS_PROXY") == "1":
    SECURE_PROXY_SSL_HEADER = ("HTTP_X_FORWARDED_PROTO", "https")
INSTALLED_APPS = ["website", "wagtail.contrib.forms", "wagtail.contrib.redirects", "wagtail.embeds", "wagtail.sites", "wagtail.users", "wagtail.snippets", "wagtail.documents", "wagtail.images", "wagtail.search", "wagtail.admin", "wagtail", "modelcluster", "taggit", "django.contrib.admin", "django.contrib.auth", "django.contrib.contenttypes", "django.contrib.sessions", "django.contrib.messages", "django.contrib.staticfiles"]
MIDDLEWARE = ["django.middleware.security.SecurityMiddleware", "django.contrib.sessions.middleware.SessionMiddleware", "django.middleware.common.CommonMiddleware", "django.middleware.csrf.CsrfViewMiddleware", "django.contrib.auth.middleware.AuthenticationMiddleware", "django.contrib.messages.middleware.MessageMiddleware", "django.middleware.clickjacking.XFrameOptionsMiddleware", "wagtail.contrib.redirects.middleware.RedirectMiddleware"]
ROOT_URLCONF = "portal.urls"
TEMPLATES = [{"BACKEND":"django.template.backends.django.DjangoTemplates", "DIRS":[BASE_DIR / "website/templates"], "APP_DIRS":True, "OPTIONS":{"context_processors":["django.template.context_processors.request", "django.contrib.auth.context_processors.auth", "django.contrib.messages.context_processors.messages", "website.context_processors.brand"]}}]
WSGI_APPLICATION = "portal.wsgi.application"
_DATABASE_URL = os.environ.get("TOWNLIGHT_DATABASE_URL", "").strip()
if not _DATABASE_URL:
    raise ImproperlyConfigured(
        "Set TOWNLIGHT_DATABASE_URL to a PostgreSQL connection URL, for example "
        "postgresql://townlight:password@localhost:5432/townlight"
    )
_DATABASE = urlparse(_DATABASE_URL)
if _DATABASE.scheme not in ("postgresql", "postgres"):
    raise ImproperlyConfigured(
        "TOWNLIGHT_DATABASE_URL must be a PostgreSQL connection URL starting with "
        f"postgresql:// (got scheme {_DATABASE.scheme!r})"
    )
DATABASES = {
    "default": {
        "ENGINE": "django.db.backends.postgresql",
        "NAME": unquote(_DATABASE.path.lstrip("/")),
        "USER": unquote(_DATABASE.username or ""),
        "PASSWORD": unquote(_DATABASE.password or ""),
        "HOST": _DATABASE.hostname or "",
        "PORT": str(_DATABASE.port or ""),
        "CONN_MAX_AGE": 60,
        "CONN_HEALTH_CHECKS": True,
    }
}
STATIC_URL = "/static/"
STATIC_ROOT = Path(os.environ.get("TOWNLIGHT_STATIC_ROOT", str(BASE_DIR / "static-collected")))
MEDIA_URL = "/media/"
MEDIA_ROOT = Path(os.environ.get("TOWNLIGHT_MEDIA_ROOT", str(BASE_DIR / "media")))
DATA_UPLOAD_MAX_MEMORY_SIZE = 15 * 1024**2
FILE_UPLOAD_MAX_MEMORY_SIZE = 2 * 1024**2
DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"
USE_TZ = True
TIME_ZONE = "UTC"
WAGTAIL_SITE_NAME = os.environ.get("TOWNLIGHT_BRAND", "Townlight Beta 1")
WAGTAILADMIN_BASE_URL = os.environ.get("TOWNLIGHT_BASE_URL", "http://localhost:8000")
AUTH_PASSWORD_VALIDATORS = [
    {"NAME": "django.contrib.auth.password_validation.UserAttributeSimilarityValidator"},
    {"NAME": "django.contrib.auth.password_validation.MinimumLengthValidator"},
    {"NAME": "django.contrib.auth.password_validation.CommonPasswordValidator"},
    {"NAME": "django.contrib.auth.password_validation.NumericPasswordValidator"},
]
