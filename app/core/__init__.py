"""Cross-cutting seams shared by every QuickBites capability module.

``app.core`` contains the small, stable interfaces that capability modules
depend on instead of depending on each other. ``auth.py`` defines the
authenticated ``Principal``, the ``AccountType`` enumeration and the FastAPI
dependencies ``get_current_principal`` and ``require_customer``. ``pii.py``
defines the ``PiiCipher`` protocol through which personal data is encrypted
before persistence. Both are ports: the token session layer
(task-76YRuJDJ05U) and the KMS envelope cipher (task-D1TNsb3SJqs) supply the
real implementations, and until they are wired in both seams fail closed.
This module defines no functions or classes of its own and has no import-time
side effects.
"""
