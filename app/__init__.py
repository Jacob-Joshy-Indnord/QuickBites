"""QuickBites backend application package.

This package holds the FastAPI service for the QuickBite food delivery
marketplace, organised as a modular monolith: one sub-package per capability
plus ``app.core`` for cross-cutting seams. Present so far are ``app.core``
(authentication principal and PII cipher ports), ``app.addresses`` (the
customer address book: schemas, domain records, repositories, service and
router) and ``app.main`` (the ``create_app`` application factory). Import the
factory with ``from app.main import create_app`` and serve it with
``uvicorn app.main:create_app --factory``. This module itself defines no
functions or classes and has no import-time side effects; it only marks the
directory as a package.
"""
