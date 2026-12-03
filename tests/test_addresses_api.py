"""HTTP-level tests for the customer address book API (task-5wKiHW38hJU).

These tests drive ``/addresses`` through FastAPI's TestClient against the
in-memory repository. Helpers: ``payload`` builds a valid create body,
``create`` posts one and returns its JSON, ``defaults`` lists the ids currently
flagged default. Test groups cover create and list, the acceptance scenario
"Single default address" (set-default unsets the previous default) and the
rest of the exactly-one-default invariant (first address, create-as-default,
delete with promotion, idempotent set-default), partial update, soft delete,
input validation, the address cap, authentication and ownership checks,
ciphertext at rest, the append-only audit trail and the fail-closed
application factory.
"""

from uuid import uuid4

import pytest
from fastapi.testclient import TestClient

from app.core.auth import AccountType, Principal, get_current_principal
from app.main import create_app
from tests.conftest import CUSTOMER_A, CUSTOMER_B, customer


def payload(**overrides) -> dict:
    body = {
        "label": "Home",
        "full_text": "Flat 4B, Lotus Residency, 12 MG Road, Bengaluru 560001",
        "location": {"latitude": 12.9716, "longitude": 77.5946},
        "instructions": "Ring the bell twice",
    }
    body.update(overrides)
    return body


def create(client: TestClient, **overrides) -> dict:
    response = client.post("/addresses", json=payload(**overrides))
    assert response.status_code == 201, response.text
    return response.json()


def defaults(client: TestClient) -> list[str]:
    return [a["id"] for a in client.get("/addresses").json() if a["is_default"]]


# --- create and list -------------------------------------------------------


def test_create_returns_the_stored_address(client):
    response = client.post("/addresses", json=payload())

    assert response.status_code == 201
    body = response.json()
    assert body["label"] == "Home"
    assert body["full_text"] == "Flat 4B, Lotus Residency, 12 MG Road, Bengaluru 560001"
    assert body["location"] == {"latitude": 12.9716, "longitude": 77.5946}
    assert body["instructions"] == "Ring the bell twice"
    assert body["id"] and body["created_at"] and body["updated_at"]


def test_instructions_are_optional(client):
    body = payload()
    del body["instructions"]

    response = client.post("/addresses", json=body)

    assert response.status_code == 201
    assert response.json()["instructions"] is None


def test_list_is_empty_for_a_new_customer(client):
    response = client.get("/addresses")

    assert response.status_code == 200
    assert response.json() == []


def test_list_returns_all_addresses_with_the_default_first(client):
    home = create(client, label="Home")
    work = create(client, label="Work")
    client.put(f"/addresses/{work['id']}/default")

    listed = client.get("/addresses").json()

    assert [a["id"] for a in listed] == [work["id"], home["id"]]
    assert [a["is_default"] for a in listed] == [True, False]


# --- exactly one default ---------------------------------------------------


def test_first_address_becomes_the_default(client):
    assert create(client)["is_default"] is True


def test_later_addresses_are_not_default_unless_requested(client):
    home = create(client, label="Home")
    work = create(client, label="Work")

    assert work["is_default"] is False
    assert defaults(client) == [home["id"]]


def test_single_default_address(client):
    """Scenario: a customer marks a second address as default."""
    home = create(client, label="Home")
    work = create(client, label="Work")
    assert defaults(client) == [home["id"]]

    response = client.put(f"/addresses/{work['id']}/default")

    assert response.status_code == 200
    assert response.json()["id"] == work["id"]
    assert response.json()["is_default"] is True
    by_id = {a["id"]: a for a in client.get("/addresses").json()}
    assert by_id[home["id"]]["is_default"] is False
    assert by_id[work["id"]]["is_default"] is True
    assert defaults(client) == [work["id"]]


def test_set_default_on_the_current_default_is_idempotent(client):
    home = create(client)

    response = client.put(f"/addresses/{home['id']}/default")

    assert response.status_code == 200
    assert defaults(client) == [home["id"]]


def test_creating_an_address_as_default_unsets_the_previous_default(client):
    create(client, label="Home")
    work = create(client, label="Work", is_default=True)

    assert work["is_default"] is True
    assert defaults(client) == [work["id"]]


def test_deleting_the_default_promotes_the_most_recent_remaining_address(client):
    home = create(client, label="Home")
    create(client, label="Work")
    gym = create(client, label="Gym")

    assert client.delete(f"/addresses/{home['id']}").status_code == 204

    assert defaults(client) == [gym["id"]]


def test_deleting_a_non_default_address_keeps_the_default(client):
    home = create(client, label="Home")
    work = create(client, label="Work")

    assert client.delete(f"/addresses/{work['id']}").status_code == 204

    assert defaults(client) == [home["id"]]


def test_default_flag_cannot_be_changed_through_update(client):
    home = create(client, label="Home")
    work = create(client, label="Work")

    response = client.patch(f"/addresses/{work['id']}", json={"is_default": True})

    assert response.status_code == 422
    assert defaults(client) == [home["id"]]


def test_default_is_tracked_per_customer(client, as_principal):
    mine = create(client)
    as_principal(customer(CUSTOMER_B))
    theirs = create(client)

    assert defaults(client) == [theirs["id"]]
    as_principal(customer(CUSTOMER_A))
    assert defaults(client) == [mine["id"]]


# --- update ----------------------------------------------------------------


def test_update_changes_only_the_supplied_fields(client):
    home = create(client)

    response = client.patch(f"/addresses/{home['id']}", json={"label": "Parents"})

    assert response.status_code == 200
    body = response.json()
    assert body["label"] == "Parents"
    assert body["full_text"] == home["full_text"]
    assert body["location"] == home["location"]
    assert body["instructions"] == home["instructions"]
    assert body["is_default"] is True


def test_update_can_move_the_geo_point_and_clear_instructions(client):
    home = create(client)

    response = client.patch(
        f"/addresses/{home['id']}",
        json={"location": {"latitude": 13.0827, "longitude": 80.2707}, "instructions": None},
    )

    assert response.status_code == 200
    assert response.json()["location"] == {"latitude": 13.0827, "longitude": 80.2707}
    assert response.json()["instructions"] is None
    assert client.get("/addresses").json()[0]["instructions"] is None


@pytest.mark.parametrize(
    "body",
    [{}, {"label": None}, {"full_text": None}, {"location": None}, {"label": "   "}],
)
def test_update_rejects_empty_or_null_required_fields(client, body):
    home = create(client)

    assert client.patch(f"/addresses/{home['id']}", json=body).status_code == 422


# --- delete ----------------------------------------------------------------


def test_deleted_address_is_no_longer_listed_or_addressable(client):
    home = create(client)

    assert client.delete(f"/addresses/{home['id']}").status_code == 204

    assert client.get("/addresses").json() == []
    assert client.delete(f"/addresses/{home['id']}").status_code == 404
    assert client.patch(f"/addresses/{home['id']}", json={"label": "X"}).status_code == 404
    assert client.put(f"/addresses/{home['id']}/default").status_code == 404


def test_unknown_address_returns_404(client):
    missing = uuid4()

    assert client.patch(f"/addresses/{missing}", json={"label": "X"}).status_code == 404
    assert client.delete(f"/addresses/{missing}").status_code == 404
    assert client.put(f"/addresses/{missing}/default").status_code == 404


# --- validation ------------------------------------------------------------


@pytest.mark.parametrize(
    "overrides",
    [
        {"label": ""},
        {"label": "   "},
        {"label": "x" * 51},
        {"full_text": ""},
        {"full_text": "x" * 501},
        {"instructions": "x" * 301},
        {"location": {"latitude": 91, "longitude": 77.5}},
        {"location": {"latitude": 12.9, "longitude": 181}},
        {"location": {"latitude": 12.9}},
        {"location": None},
        {"unexpected": "field"},
    ],
)
def test_create_rejects_invalid_input(client, overrides):
    response = client.post("/addresses", json=payload(**overrides))

    assert response.status_code == 422
    assert client.get("/addresses").json() == []


def test_address_cap_is_enforced(address_repository, cipher):
    app = create_app(
        address_repository=address_repository, pii_cipher=cipher, max_addresses_per_customer=2
    )
    app.dependency_overrides[get_current_principal] = lambda: customer(CUSTOMER_A)
    client = TestClient(app)
    first = create(client)
    create(client)

    assert client.post("/addresses", json=payload()).status_code == 409

    client.delete(f"/addresses/{first['id']}")
    assert client.post("/addresses", json=payload()).status_code == 201


# --- access control --------------------------------------------------------


def test_unauthenticated_requests_are_rejected(client, as_principal):
    as_principal(None)

    assert client.get("/addresses").status_code == 401
    assert client.post("/addresses", json=payload()).status_code == 401
    assert client.patch(f"/addresses/{uuid4()}", json={"label": "X"}).status_code == 401
    assert client.delete(f"/addresses/{uuid4()}").status_code == 401
    assert client.put(f"/addresses/{uuid4()}/default").status_code == 401


@pytest.mark.parametrize(
    "account_type",
    [AccountType.DELIVERY_PARTNER, AccountType.RESTAURANT, AccountType.OPS],
)
def test_non_customer_accounts_are_forbidden(client, as_principal, account_type):
    as_principal(Principal(account_id=uuid4(), account_type=account_type, device_id="d"))

    assert client.get("/addresses").status_code == 403
    assert client.post("/addresses", json=payload()).status_code == 403


def test_session_without_a_device_binding_is_rejected(client, as_principal):
    as_principal(customer(CUSTOMER_A, device_id=""))

    assert client.get("/addresses").status_code == 401


def test_a_customer_cannot_see_or_change_another_customers_address(client, as_principal):
    mine = create(client)
    as_principal(customer(CUSTOMER_B))
    create(client, label="Their home")

    assert [a["label"] for a in client.get("/addresses").json()] == ["Their home"]
    assert client.patch(f"/addresses/{mine['id']}", json={"label": "X"}).status_code == 404
    assert client.delete(f"/addresses/{mine['id']}").status_code == 404
    assert client.put(f"/addresses/{mine['id']}/default").status_code == 404

    as_principal(customer(CUSTOMER_A))
    listed = client.get("/addresses").json()
    assert [(a["id"], a["label"], a["is_default"]) for a in listed] == [
        (mine["id"], "Home", True)
    ]


# --- PII at rest -----------------------------------------------------------


def test_address_fields_are_stored_as_ciphertext(client, address_repository, cipher):
    home = create(client)

    (stored,) = address_repository.list_active(CUSTOMER_A)
    raw = repr(stored)
    assert "Lotus Residency" not in raw
    assert "Home" not in raw
    assert "Ring the bell" not in raw
    assert cipher.decrypt(stored.full_text_enc) == home["full_text"]
    assert cipher.decrypt(stored.label_enc) == "Home"
    assert cipher.decrypt(stored.instructions_enc) == "Ring the bell twice"


def test_audit_trail_holds_no_plaintext_address_fields(client, address_repository):
    home = create(client)
    client.patch(f"/addresses/{home['id']}", json={"full_text": "9 Church Street"})

    raw = repr(address_repository.list_audit_events(CUSTOMER_A))
    assert "Lotus Residency" not in raw
    assert "Church Street" not in raw


# --- audit trail -----------------------------------------------------------


def test_every_change_is_recorded_with_actor_device_and_time(
    client, address_repository, as_principal
):
    home = create(client, label="Home")
    as_principal(customer(CUSTOMER_A, device_id="device-2"))
    work = create(client, label="Work")
    client.patch(f"/addresses/{work['id']}", json={"label": "Office"})
    client.put(f"/addresses/{work['id']}/default")
    client.delete(f"/addresses/{work['id']}")

    events = address_repository.list_audit_events(CUSTOMER_A)

    assert [(e.action, str(e.address_id)) for e in events] == [
        ("create", home["id"]),
        ("create", work["id"]),
        ("update", work["id"]),
        ("unset_default", home["id"]),
        ("set_default", work["id"]),
        ("delete", work["id"]),
        ("set_default", home["id"]),
    ]
    assert [e.actor_device_id for e in events] == ["device-1"] + ["device-2"] * 6
    assert all(e.actor_id == CUSTOMER_A for e in events)
    assert all(e.occurred_at.tzinfo is not None for e in events)
    assert [e.occurred_at for e in events] == sorted(e.occurred_at for e in events)


def test_audit_trail_keeps_the_previous_values(client, address_repository, cipher):
    home = create(client, label="Home")
    client.patch(f"/addresses/{home['id']}", json={"label": "Parents"})
    client.delete(f"/addresses/{home['id']}")

    created, updated, deleted = address_repository.list_audit_events(CUSTOMER_A)

    assert created.before is None
    assert cipher.decrypt(created.after["label_enc"]) == "Home"
    assert cipher.decrypt(updated.before["label_enc"]) == "Home"
    assert cipher.decrypt(updated.after["label_enc"]) == "Parents"
    assert cipher.decrypt(deleted.before["label_enc"]) == "Parents"
    assert deleted.before["is_default"] is True
    assert deleted.after["deleted_at"] is not None
    assert deleted.after["is_default"] is False


def test_failed_requests_leave_no_audit_events(client, address_repository):
    client.post("/addresses", json=payload(label=""))
    client.delete(f"/addresses/{uuid4()}")

    assert address_repository.list_audit_events(CUSTOMER_A) == []


# --- application wiring ----------------------------------------------------


def test_app_refuses_to_start_without_a_pii_cipher(address_repository):
    with pytest.raises(RuntimeError, match="PII cipher"):
        create_app(address_repository=address_repository)


def test_openapi_documents_the_address_operations(client):
    paths = client.get("/openapi.json").json()["paths"]

    assert set(paths["/addresses"]) == {"get", "post"}
    assert set(paths["/addresses/{address_id}"]) == {"patch", "delete"}
    assert set(paths["/addresses/{address_id}/default"]) == {"put"}
