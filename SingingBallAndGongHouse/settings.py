import os
from pathlib import Path

import dj_database_url
from dotenv import load_dotenv
from django.core.exceptions import ImproperlyConfigured

# Base directory
BASE_DIR = Path(__file__).resolve().parent.parent

# Load .env file
load_dotenv(BASE_DIR / ".env", override=True)
# ---------------------------
# HELPERS
# ---------------------------
def _env_bool(name, default="0"):
    return os.getenv(name, default).strip().lower() in ["1", "true", "yes"]

def _env_csv(name, default=""):
    return [x.strip() for x in os.getenv(name, default).split(",") if x.strip()]

# ---------------------------
# CORE SETTINGS
# ---------------------------
SECRET_KEY = os.getenv("SECRET_KEY", "")

DEBUG = _env_bool("DEBUG", "1")

if not SECRET_KEY:
    if DEBUG:
        SECRET_KEY = "django-insecure-dev-key"
    else:
        raise ImproperlyConfigured("SECRET_KEY is required")

ALLOWED_HOSTS = _env_csv(
    "ALLOWED_HOSTS",
    "127.0.0.1,localhost" if DEBUG else "",
)

if not DEBUG and not ALLOWED_HOSTS:
    raise ImproperlyConfigured("ALLOWED_HOSTS is required when DEBUG=False")

# ---------------------------
# INSTALLED APPS (FIXED)
# ---------------------------
INSTALLED_APPS = [
    "django.contrib.admin",
    "django.contrib.auth",
    "django.contrib.contenttypes",
    "django.contrib.sessions",
    "django.contrib.messages",
    "django.contrib.staticfiles",
    "django.contrib.sites",  # ✅ REQUIRED (fixes your error)
    "django.contrib.sitemaps",  # required so the built-in sitemap.xml template is loadable
    "main",
]

# ✅ REQUIRED FOR SITES
SITE_ID = 1

# ---------------------------
# MIDDLEWARE
# ---------------------------
MIDDLEWARE = [
    "django.middleware.security.SecurityMiddleware",
    "whitenoise.middleware.WhiteNoiseMiddleware",
    "django.contrib.sessions.middleware.SessionMiddleware",
    "django.middleware.common.CommonMiddleware",
    "django.middleware.csrf.CsrfViewMiddleware",
    "django.contrib.auth.middleware.AuthenticationMiddleware",
    "django.contrib.messages.middleware.MessageMiddleware",
    "django.middleware.clickjacking.XFrameOptionsMiddleware",
]

# ---------------------------
# URLS / WSGI (FIXED NAME)
# ---------------------------
ROOT_URLCONF = "SingingBallAndGongHouse.urls"
WSGI_APPLICATION = "SingingBallAndGongHouse.wsgi.application"

# ---------------------------
# TEMPLATES
# ---------------------------
TEMPLATES = [
    {
        "BACKEND": "django.template.backends.django.DjangoTemplates",
        "DIRS": [BASE_DIR / "main" / "templates"],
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

# ---------------------------
# DATABASE
# ---------------------------
def _database_settings():
    database_url = os.getenv("DATABASE_URL", "").strip()
    if database_url:
        return {
            "default": dj_database_url.parse(
                database_url,
                conn_max_age=600,
                ssl_require=not DEBUG,
            )
        }

    if DEBUG:
        return {
            "default": {
                "ENGINE": "django.db.backends.sqlite3",
                "NAME": BASE_DIR / "db.sqlite3",
            }
        }

    raise ImproperlyConfigured("DATABASE_URL is required when DEBUG=False")


DATABASES = _database_settings()

# ---------------------------
# PASSWORD VALIDATION
# ---------------------------
AUTH_PASSWORD_VALIDATORS = [
    {"NAME": "django.contrib.auth.password_validation.UserAttributeSimilarityValidator"},
    {"NAME": "django.contrib.auth.password_validation.MinimumLengthValidator"},
    {"NAME": "django.contrib.auth.password_validation.CommonPasswordValidator"},
    {"NAME": "django.contrib.auth.password_validation.NumericPasswordValidator"},
]

# ---------------------------
# INTERNATIONALIZATION
# ---------------------------
LANGUAGE_CODE = "en-us"
TIME_ZONE = "Asia/Kathmandu"
USE_I18N = True
USE_TZ = True

# ---------------------------
# STATIC / MEDIA
# ---------------------------
STATIC_URL = "/static/"
STATIC_ROOT = BASE_DIR / "staticfiles"
STATICFILES_DIRS = [BASE_DIR / "static"]

MEDIA_URL = "/media/"
MEDIA_ROOT = BASE_DIR / "media"

DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"

# ---------------------------
# EMAIL (Resend API — no SMTP)
# ---------------------------
# Required .env:
#   RESEND_API_KEY, DEFAULT_FROM_EMAIL, ADMIN_EMAIL
RESEND_API_KEY = os.getenv("RESEND_API_KEY", "").strip()
DEFAULT_FROM_EMAIL = os.getenv(
    "DEFAULT_FROM_EMAIL",
    "healing@singingbowlandgonghouse.com",
).strip()
SERVER_EMAIL = os.getenv("SERVER_EMAIL", DEFAULT_FROM_EMAIL).strip()
ADMIN_EMAIL = os.getenv(
    "ADMIN_EMAIL",
    "healing@singingbowlandgonghouse.com",
).strip()
ADMINS = [
    ("Site Admin", addr)
    for addr in _env_csv("ADMINS", ADMIN_EMAIL)
]
ADMIN_WHATSAPP_NUMBER = os.getenv("ADMIN_WHATSAPP_NUMBER", "+9779843213802").strip()

# Console backend only for Django internals (password reset, etc.). App booking
# emails use the Resend SDK directly and do not use EMAIL_BACKEND / SMTP.
EMAIL_BACKEND = "django.core.mail.backends.console.EmailBackend"

if not DEBUG and not RESEND_API_KEY:
    raise ImproperlyConfigured(
        "RESEND_API_KEY is required when DEBUG=False"
    )

# ---------------------------
# LOGGING (Resend errors → gunicorn stdout/stderr)
# ---------------------------
LOGGING = {
    "version": 1,
    "disable_existing_loggers": False,
    "formatters": {
        "verbose": {
            "format": "[{asctime}] {levelname} {name}: {message}",
            "style": "{",
        },
    },
    "handlers": {
        "console": {
            "class": "logging.StreamHandler",
            "formatter": "verbose",
        },
    },
    "root": {
        "handlers": ["console"],
        "level": "INFO",
    },
    "loggers": {
        "main": {
            "handlers": ["console"],
            "level": "INFO",
            "propagate": False,
        },
        "services": {
            "handlers": ["console"],
            "level": "INFO",
            "propagate": False,
        },
        "django.request": {
            "handlers": ["console"],
            "level": "ERROR",
            "propagate": False,
        },
    },
}

# ---------------------------
# SECURITY (PRODUCTION)
# ---------------------------
if not DEBUG:
    SECURE_PROXY_SSL_HEADER = ("HTTP_X_FORWARDED_PROTO", "https")
    SECURE_SSL_REDIRECT = True
    SESSION_COOKIE_SECURE = True
    CSRF_COOKIE_SECURE = True
