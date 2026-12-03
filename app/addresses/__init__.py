"""Customer address book capability (Identity and Accounts, task-5wKiHW38hJU).

A customer keeps several delivery addresses, each with a label, full text,
geo point and optional instructions, and exactly one of them is the default.
The package is layered: ``schemas.py`` (request and response models),
``models.py`` (immutable domain records), ``errors.py`` (domain exceptions),
``repository.py`` (the ``AddressRepository`` port plus an in-memory
implementation), ``postgres_repository.py`` (PostgreSQL/PostGIS
implementation), ``service.py`` (``AddressService``: encryption and use
cases) and ``router.py`` (the ``/addresses`` endpoints). Every create, update,
set-default and delete is written to an append-only audit trail in the same
transaction. This module defines no functions itself.
"""
