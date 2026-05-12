import math

from django.apps import AppConfig
from django.db.backends.signals import connection_created


def _register_sqlite_math(sender, connection, **kwargs):
    """Register Python math functions into SQLite so Haversine RawSQL works."""
    if connection.vendor == 'sqlite':
        conn = connection.connection
        conn.create_function('ASIN', 1, math.asin)
        conn.create_function('SQRT', 1, math.sqrt)
        conn.create_function('POWER', 2, pow)
        conn.create_function('COS', 1, math.cos)
        conn.create_function('SIN', 1, math.sin)
        conn.create_function('RADIANS', 1, math.radians)


class ApiConfig(AppConfig):
    default_auto_field = 'django.db.models.BigAutoField'
    name = 'api'

    def ready(self):
        connection_created.connect(_register_sqlite_math)
