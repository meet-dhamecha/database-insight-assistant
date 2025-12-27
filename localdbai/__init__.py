"""
LocalDB AI - Django Project Initialization

This module ensures the Celery app is loaded when Django starts,
so that @shared_task decorators in tasks.py use the correct app.
"""

# Import Celery app for shared_task decorator support
from .celery import app as celery_app

__all__ = ('celery_app',)
