import os

from django.core.wsgi import get_wsgi_application

os.environ.setdefault("DJANGO_SETTINGS_MODULE", "kim_backend.settings")

application = get_wsgi_application()

from kim_backend.observability import configure_logfire  # noqa: E402

configure_logfire()
