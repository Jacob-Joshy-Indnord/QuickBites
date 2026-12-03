"""HTTP endpoints of the customer address book, mounted at ``/addresses``.

All routes require an authenticated customer (``require_customer``) and act
only on that customer's own addresses. ``create_address`` (POST, 201) saves an
address; ``list_addresses`` (GET) returns them default first;
``update_address`` (PATCH ``/{address_id}``) changes label, text, location or
instructions; ``delete_address`` (DELETE, 204) removes one;
``set_default_address`` (PUT ``/{address_id}/default``) makes one address the
only default and is idempotent. Helpers: ``get_address_service`` reads the
service from application state, ``_actor`` turns the principal into an audit
actor, and ``_not_found`` builds the 404 used for missing, deleted and foreign
addresses alike.
"""

from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Request, Response, status

from app.addresses.errors import AddressLimitExceeded, AddressNotFound
from app.addresses.models import Actor
from app.addresses.schemas import AddressCreate, AddressOut, AddressUpdate
from app.addresses.service import AddressService
from app.core.auth import Principal, require_customer

router = APIRouter(prefix="/addresses", tags=["addresses"])

_NOT_FOUND = {status.HTTP_404_NOT_FOUND: {"description": "Address not found"}}


def get_address_service(request: Request) -> AddressService:
    return request.app.state.address_service


def _actor(principal: Principal) -> Actor:
    return Actor(account_id=principal.account_id, device_id=principal.device_id)


def _not_found() -> HTTPException:
    return HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Address not found")


@router.post(
    "",
    response_model=AddressOut,
    status_code=status.HTTP_201_CREATED,
    responses={status.HTTP_409_CONFLICT: {"description": "Address limit reached"}},
)
def create_address(
    body: AddressCreate,
    principal: Principal = Depends(require_customer),
    service: AddressService = Depends(get_address_service),
) -> AddressOut:
    """Save an address. The first address, or one sent with ``is_default``, becomes the default."""
    try:
        return AddressOut.from_domain(service.create(_actor(principal), body))
    except AddressLimitExceeded as exc:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail=str(exc)) from exc


@router.get("", response_model=list[AddressOut])
def list_addresses(
    principal: Principal = Depends(require_customer),
    service: AddressService = Depends(get_address_service),
) -> list[AddressOut]:
    """List the caller's addresses, default first, then newest first."""
    return [AddressOut.from_domain(a) for a in service.list(_actor(principal))]


@router.patch("/{address_id}", response_model=AddressOut, responses=_NOT_FOUND)
def update_address(
    address_id: UUID,
    body: AddressUpdate,
    principal: Principal = Depends(require_customer),
    service: AddressService = Depends(get_address_service),
) -> AddressOut:
    """Change the supplied fields. Use the set-default operation to change the default."""
    try:
        return AddressOut.from_domain(service.update(_actor(principal), address_id, body))
    except AddressNotFound as exc:
        raise _not_found() from exc


@router.delete(
    "/{address_id}", status_code=status.HTTP_204_NO_CONTENT, responses=_NOT_FOUND
)
def delete_address(
    address_id: UUID,
    principal: Principal = Depends(require_customer),
    service: AddressService = Depends(get_address_service),
) -> Response:
    """Delete an address. Deleting the default promotes the newest remaining address."""
    try:
        service.delete(_actor(principal), address_id)
    except AddressNotFound as exc:
        raise _not_found() from exc
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.put("/{address_id}/default", response_model=AddressOut, responses=_NOT_FOUND)
def set_default_address(
    address_id: UUID,
    principal: Principal = Depends(require_customer),
    service: AddressService = Depends(get_address_service),
) -> AddressOut:
    """Make this address the default; the previous default is unset."""
    try:
        return AddressOut.from_domain(service.set_default(_actor(principal), address_id))
    except AddressNotFound as exc:
        raise _not_found() from exc
