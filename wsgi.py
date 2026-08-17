"""Production WSGI entry point for CultureMate."""

from culturemate import create_app


app = create_app()
