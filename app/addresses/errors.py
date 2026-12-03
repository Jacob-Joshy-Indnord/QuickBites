"""Domain exceptions raised by the customer address book.

Repositories and the service raise these instead of HTTP errors so the domain
layer stays independent of FastAPI; ``router.py`` translates them into status
codes. ``AddressError`` is the common base class. ``AddressNotFound`` means
the address does not exist, was deleted, or belongs to another customer — the
three cases are deliberately indistinguishable so that address ids cannot be
probed across accounts (mapped to 404). ``AddressLimitExceeded`` means the
customer already holds the maximum number of active addresses (mapped to 409)
and carries that ``limit``. This module defines no functions; it only declares
these three exception classes.
"""


class AddressError(Exception):
    """Base class for address book domain errors."""


class AddressNotFound(AddressError):
    """No active address with this id exists for this customer."""


class AddressLimitExceeded(AddressError):
    """The customer already holds the maximum number of active addresses."""

    def __init__(self, limit: int) -> None:
        super().__init__(f"A customer can save at most {limit} addresses")
        self.limit = limit
