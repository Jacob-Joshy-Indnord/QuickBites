"""
File description: Acceptance and edge-case tests for the admin-only POST /rooms
endpoint (task-0ASivXUdINU, spec "Room creation API"). It covers the two
scenarios in the approved spec: "Admin creates room" (201 with the new id and
the stored values) and "Staff cannot create room" (403, nothing stored). It
also checks the parts the manager confirmed for equipment tags: free-form,
trimmed, lowercased and de-duplicated, 1-50 characters each, at most 20 per
room, stored in the room_equipment_tags table. Other tests cover missing or
unknown API keys (401), invalid input (422), the unique name per floor rule
(409) and the audit record written for each room created (actor, action, UTC
time). Helper functions: `_post_room` sends the request and `_room_count` and
`_audit_rows` read the database directly.
"""

from datetime import timezone

from sqlalchemy import func, select

from app.models import AuditLog, Room, RoomEquipmentTag

VALID_ROOM = {
    "name": "Orion",
    "floor": 2,
    "capacity": 8,
    "equipment": ["projector", "whiteboard"],
}


def _post_room(client, payload, api_key=None):
    headers = {"X-API-Key": api_key} if api_key else {}
    return client.post("/rooms", json=payload, headers=headers)


def _room_count(session_factory):
    with session_factory() as session:
        return session.scalar(select(func.count()).select_from(Room))


def _audit_rows(session_factory):
    with session_factory() as session:
        return list(session.scalars(select(AuditLog).order_by(AuditLog.id)))


# --- Scenario: Admin creates room -------------------------------------------


def test_admin_creates_room_returns_id_and_stored_values(client, admin_key, session_factory):
    response = _post_room(client, VALID_ROOM, admin_key)

    assert response.status_code == 201
    body = response.json()
    assert isinstance(body["id"], int)
    assert body["name"] == "Orion"
    assert body["floor"] == 2
    assert body["capacity"] == 8
    assert body["equipment"] == ["projector", "whiteboard"]
    assert body["retired"] is False
    assert response.headers["location"] == f"/rooms/{body['id']}"

    with session_factory() as session:
        room = session.get(Room, body["id"])
        assert room is not None
        assert (room.name, room.floor, room.capacity, room.retired) == ("Orion", 2, 8, False)
        tags = session.scalars(
            select(RoomEquipmentTag.tag).where(RoomEquipmentTag.room_id == room.id)
        ).all()
        assert sorted(tags) == ["projector", "whiteboard"]


def test_equipment_tags_are_normalised(client, admin_key):
    payload = {**VALID_ROOM, "equipment": ["  Projector ", "projector", "Video-Conf", "WHITEBOARD"]}

    response = _post_room(client, payload, admin_key)

    assert response.status_code == 201
    assert response.json()["equipment"] == ["projector", "video-conf", "whiteboard"]


def test_room_without_equipment_is_allowed(client, admin_key):
    payload = {key: value for key, value in VALID_ROOM.items() if key != "equipment"}

    response = _post_room(client, payload, admin_key)

    assert response.status_code == 201
    assert response.json()["equipment"] == []


def test_room_name_is_trimmed(client, admin_key):
    response = _post_room(client, {**VALID_ROOM, "name": "  Orion  "}, admin_key)

    assert response.status_code == 201
    assert response.json()["name"] == "Orion"


# --- Scenario: Staff cannot create room -------------------------------------


def test_staff_cannot_create_room(client, staff_key, session_factory):
    response = _post_room(client, VALID_ROOM, staff_key)

    assert response.status_code == 403
    assert _room_count(session_factory) == 0
    assert _audit_rows(session_factory) == []


# --- Authentication ---------------------------------------------------------


def test_missing_api_key_is_unauthorised(client, session_factory):
    response = _post_room(client, VALID_ROOM)

    assert response.status_code == 401
    assert _room_count(session_factory) == 0


def test_unknown_api_key_is_unauthorised(client, admin_key, session_factory):
    response = _post_room(client, VALID_ROOM, "not-a-real-key")

    assert response.status_code == 401
    assert _room_count(session_factory) == 0


# --- Validation -------------------------------------------------------------


def test_invalid_payloads_are_rejected(client, admin_key, session_factory):
    invalid_payloads = [
        {**VALID_ROOM, "name": ""},
        {**VALID_ROOM, "name": "   "},
        {**VALID_ROOM, "name": "x" * 101},
        {**VALID_ROOM, "capacity": 0},
        {**VALID_ROOM, "capacity": -3},
        {**VALID_ROOM, "capacity": "eight"},
        {**VALID_ROOM, "floor": "second"},
        {**VALID_ROOM, "equipment": [""]},
        {**VALID_ROOM, "equipment": ["   "]},
        {**VALID_ROOM, "equipment": ["x" * 51]},
        {**VALID_ROOM, "equipment": [f"tag-{i}" for i in range(21)]},
        {key: value for key, value in VALID_ROOM.items() if key != "name"},
        {key: value for key, value in VALID_ROOM.items() if key != "floor"},
        {key: value for key, value in VALID_ROOM.items() if key != "capacity"},
        {**VALID_ROOM, "retired": True},
    ]
    for payload in invalid_payloads:
        response = _post_room(client, payload, admin_key)
        assert response.status_code == 422, payload

    assert _room_count(session_factory) == 0


def test_twenty_tags_after_deduplication_are_allowed(client, admin_key):
    tags = [f"tag-{i}" for i in range(20)] + ["TAG-0", " tag-1 "]

    response = _post_room(client, {**VALID_ROOM, "equipment": tags}, admin_key)

    assert response.status_code == 201
    assert len(response.json()["equipment"]) == 20


# --- Unique name per floor --------------------------------------------------


def test_duplicate_name_on_same_floor_conflicts(client, admin_key, session_factory):
    assert _post_room(client, VALID_ROOM, admin_key).status_code == 201

    response = _post_room(client, {**VALID_ROOM, "capacity": 4}, admin_key)

    assert response.status_code == 409
    assert _room_count(session_factory) == 1
    assert len(_audit_rows(session_factory)) == 1


def test_same_name_on_other_floor_is_allowed(client, admin_key, session_factory):
    assert _post_room(client, VALID_ROOM, admin_key).status_code == 201

    response = _post_room(client, {**VALID_ROOM, "floor": 3}, admin_key)

    assert response.status_code == 201
    assert _room_count(session_factory) == 2


# --- Audit trail ------------------------------------------------------------


def test_room_creation_is_audited(client, admin_key, session_factory):
    response = _post_room(client, VALID_ROOM, admin_key)
    room_id = response.json()["id"]

    rows = _audit_rows(session_factory)
    assert len(rows) == 1
    entry = rows[0]
    assert entry.action == "room.create"
    assert entry.entity_type == "room"
    assert entry.entity_id == str(room_id)
    assert entry.actor_user_id is not None
    assert entry.occurred_at is not None
    occurred_at = entry.occurred_at
    if occurred_at.tzinfo is not None:
        assert occurred_at.utcoffset() == timezone.utc.utcoffset(None)
    assert entry.details == {
        "name": "Orion",
        "floor": 2,
        "capacity": 8,
        "equipment": ["projector", "whiteboard"],
    }
