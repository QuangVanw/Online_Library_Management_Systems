import os

from django.core.exceptions import ImproperlyConfigured

os.environ["DJANGO_SKIP_DOTENV"] = "1"
from .settings import *

if not os.getenv("WORKER_DB_USER") or not os.getenv("WORKER_DB_PASSWORD"):
    raise ImproperlyConfigured("Cần thiết lập thông tin riêng WORKER_DB_USER và WORKER_DB_PASSWORD.")
DATABASES["default"] = {
    **DATABASES["default"],
    "USER": os.environ["WORKER_DB_USER"],
    "PASSWORD": os.environ["WORKER_DB_PASSWORD"],
}
