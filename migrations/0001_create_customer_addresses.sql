-- 0001_create_customer_addresses.sql — schema for the customer address book.
--
-- Creates the PostGIS extension and the "identity" schema if missing, then two
-- tables. identity.customer_addresses holds one row per saved address: label,
-- full text and instructions as application-encrypted tokens (never plaintext),
-- the geo point as geometry(Point, 4326), the default flag and a soft-delete
-- timestamp. A partial unique index allows at most one default per customer.
-- identity.customer_address_audit_log is the append-only audit trail with
-- before/after snapshots. It defines one function,
-- identity.reject_address_audit_mutation(), used by two triggers that reject
-- UPDATE, DELETE and TRUNCATE on the audit log. Plain SQL: fold into the
-- Alembic pipeline when it lands.

CREATE EXTENSION IF NOT EXISTS postgis;
CREATE SCHEMA IF NOT EXISTS identity;

CREATE TABLE identity.customer_addresses (
    id               UUID PRIMARY KEY,
    seq              BIGINT GENERATED ALWAYS AS IDENTITY UNIQUE,
    -- No foreign key yet: the customer accounts table is owned by the OTP sign-up task.
    customer_id      UUID NOT NULL,
    label_enc        TEXT NOT NULL,
    full_text_enc    TEXT NOT NULL,
    instructions_enc TEXT,
    location         geometry(Point, 4326) NOT NULL,
    is_default       BOOLEAN NOT NULL DEFAULT FALSE,
    created_at       TIMESTAMPTZ NOT NULL DEFAULT clock_timestamp(),
    updated_at       TIMESTAMPTZ NOT NULL DEFAULT clock_timestamp(),
    deleted_at       TIMESTAMPTZ,
    CONSTRAINT ck_customer_addresses_deleted_not_default
        CHECK (NOT (is_default AND deleted_at IS NOT NULL))
);

-- At most one default per customer; "at least one" is kept by the repository.
CREATE UNIQUE INDEX uq_customer_addresses_one_default
    ON identity.customer_addresses (customer_id)
    WHERE is_default;

CREATE INDEX ix_customer_addresses_customer_active
    ON identity.customer_addresses (customer_id, seq)
    WHERE deleted_at IS NULL;

CREATE INDEX ix_customer_addresses_location
    ON identity.customer_addresses USING GIST (location);

CREATE TABLE identity.customer_address_audit_log (
    id              BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    address_id      UUID NOT NULL REFERENCES identity.customer_addresses (id),
    customer_id     UUID NOT NULL,
    actor_id        UUID NOT NULL,
    actor_device_id TEXT NOT NULL,
    action          TEXT NOT NULL
        CHECK (action IN ('create', 'update', 'set_default', 'unset_default', 'delete')),
    occurred_at     TIMESTAMPTZ NOT NULL DEFAULT clock_timestamp(),
    before_state    JSONB,
    after_state     JSONB NOT NULL
);

CREATE INDEX ix_customer_address_audit_log_customer
    ON identity.customer_address_audit_log (customer_id, id);

CREATE FUNCTION identity.reject_address_audit_mutation() RETURNS trigger
LANGUAGE plpgsql AS $$
BEGIN
    RAISE EXCEPTION 'identity.customer_address_audit_log is append-only';
END;
$$;

CREATE TRIGGER trg_customer_address_audit_log_no_row_change
    BEFORE UPDATE OR DELETE ON identity.customer_address_audit_log
    FOR EACH ROW EXECUTE FUNCTION identity.reject_address_audit_mutation();

CREATE TRIGGER trg_customer_address_audit_log_no_truncate
    BEFORE TRUNCATE ON identity.customer_address_audit_log
    FOR EACH STATEMENT EXECUTE FUNCTION identity.reject_address_audit_mutation();
