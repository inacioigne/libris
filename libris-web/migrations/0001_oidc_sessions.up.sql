CREATE SCHEMA IF NOT EXISTS libris_web;

CREATE TABLE IF NOT EXISTS libris_web.sessions (
    session_id_hash BYTEA PRIMARY KEY CHECK (octet_length(session_id_hash) = 32),
    user_sub TEXT NOT NULL,
    key_id TEXT NOT NULL,
    nonce BYTEA NOT NULL CHECK (octet_length(nonce) = 12),
    auth_tag BYTEA NOT NULL CHECK (octet_length(auth_tag) = 16),
    encrypted_data BYTEA NOT NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    expires_at TIMESTAMPTZ NOT NULL,
    revoked_at TIMESTAMPTZ,
    CHECK (expires_at > created_at)
);

CREATE INDEX IF NOT EXISTS sessions_expiration_idx
    ON libris_web.sessions (expires_at)
    WHERE revoked_at IS NULL;

CREATE INDEX IF NOT EXISTS sessions_user_idx
    ON libris_web.sessions (user_sub);

CREATE INDEX IF NOT EXISTS sessions_revoked_idx
    ON libris_web.sessions (revoked_at)
    WHERE revoked_at IS NOT NULL;

