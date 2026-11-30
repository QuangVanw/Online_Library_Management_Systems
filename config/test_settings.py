import os
os.environ["DJANGO_SKIP_DOTENV"] = "1"
os.environ["DJANGO_SECRET_KEY"] = "isolated-test-key"
from .settings import *

if os.getenv("LIBRARY_TEST_MYSQL") == "1":
    DATABASES = {"default": {
        "ENGINE": "django.db.backends.mysql", "NAME": "library_ci",
        "HOST": os.getenv("CI_DB_HOST", "127.0.0.1"),
        "PORT": os.getenv("CI_DB_PORT", "3306"),
        "USER": os.getenv("CI_DB_USER", "library_ci"),
        "PASSWORD": os.getenv("CI_DB_PASSWORD", ""),
        "OPTIONS": {"charset": "utf8mb4"},
        "TEST": {"NAME": "library_ci_test"},
    }}
else:
    DATABASES = {"default": {"ENGINE": "django.db.backends.sqlite3", "NAME": ":memory:"}}
PASSWORD_HASHERS = ["django.contrib.auth.hashers.MD5PasswordHasher"]
SESSION_COOKIE_SECURE = CSRF_COOKIE_SECURE = False
EMAIL_BACKEND = "django.core.mail.backends.locmem.EmailBackend"
ALLOWED_HOSTS = ["localhost", "127.0.0.1", "testserver"]
