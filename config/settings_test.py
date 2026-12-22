from config.settings import *  # NOSONAR # noqa: F401,F403

WHITENOISE_AUTOREFRESH = True
WHITENOISE_MANIFEST_STRICT = False

# Tests must not depend on collectstatic: use plain, unhashed static file URLs
STORAGES = {
    **STORAGES,  # noqa: F405
    "staticfiles": {"BACKEND": "django.contrib.staticfiles.storage.StaticFilesStorage"},
}

FORCE_SCRIPT_NAME = ""
WAGTAILADMIN_BASE_URL = "http://localhost"

# The end-to-end tests run with DEBUG off: serve the uploaded media files anyway (see config/urls.py)
SERVE_MEDIA = True

# The end-to-end tests go through the password reset flow: enable it, and write the emails
# to files that Playwright reads to follow the reset link (see e2e/password_reset.spec.ts)
WAGTAIL_PASSWORD_RESET_ENABLED = True
EMAIL_BACKEND = "django.core.mail.backends.filebased.EmailBackend"
EMAIL_FILE_PATH = BASE_DIR / ".e2e-emails"  # noqa: F405
