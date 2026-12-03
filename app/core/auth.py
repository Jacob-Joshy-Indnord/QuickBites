"""Authenticated principal and customer access-control dependencies.

This module is the authentication seam used by customer-facing routers. It
defines ``AccountType`` (customer, delivery_partner, restaurant, ops), the
immutable ``Principal`` dataclass carrying the account id, account type and
the device id the access token is bound to, and two FastAPI dependencies.
``get_current_principal`` resolves the caller; it deliberately fails closed
with 401 until the token session layer (task-76YRuJDJ05U) replaces it, so no
endpoint is ever reachable anonymously. ``require_customer`` admits only
customer principals with a device binding: other account types receive 403
and a session without a device id receives 401. No credentials are parsed
here.
"""

from dataclasses import dataclass
from enum import StrEnum
from uuid import UUID

from fastapi import Depends, HTTPException, status


class AccountType(StrEnum):
    CUSTOMER = "customer"
    DELIVERY_PARTNER = "delivery_partner"
    RESTAURANT = "restaurant"
    OPS = "ops"


@dataclass(frozen=True)
class Principal:
    """An authenticated account and the device its access token is bound to."""

    account_id: UUID
    account_type: AccountType
    device_id: str


def get_current_principal() -> Principal:
    """Resolve the authenticated caller.

    Fails closed: the token session layer replaces this dependency via
    ``app.dependency_overrides`` (or by wiring its own resolver) once it lands.
    """
    raise HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="Authentication required",
        headers={"WWW-Authenticate": "Bearer"},
    )


def require_customer(principal: Principal = Depends(get_current_principal)) -> Principal:
    """Admit only customer accounts whose session is bound to a device."""
    if principal.account_type is not AccountType.CUSTOMER:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Customer account required",
        )
    if not principal.device_id:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Session is not bound to a device",
            headers={"WWW-Authenticate": "Bearer"},
        )
    return principal
