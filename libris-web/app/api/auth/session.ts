import "server-only";

import { createCipheriv, createDecipheriv, createHash, randomBytes } from "node:crypto";
import { Pool, type PoolClient } from "pg";
import { oidcSettings } from "./oidc";

export const sessionCookieName = "libris_session";
const sessionCookiePath = "/";
const maxSessionSeconds = 60 * 60 * 24 * 30;
const idPattern = /^[A-Za-z0-9_-]{43}$/;

type SessionPayload = {
  oidcIssuer: string;
  sub: string;
  accessToken: string;
  refreshToken?: string;
  accessTokenExpiresAt: number;
  displayName?: string;
  roles?: unknown;
  pictureUrl?: string | null;
};

function configuredKeys() {
  let keys: Record<string, Buffer>;
  try {
    const raw = JSON.parse(process.env.WEB_SESSION_KEYS ?? "{}");
    if (!raw || Array.isArray(raw) || typeof raw !== "object") throw new Error();
    keys = Object.fromEntries(Object.entries(raw).map(([id, value]) => {
      if (!/^[A-Za-z0-9_-]{1,64}$/.test(id) || typeof value !== "string") throw new Error();
      const key = Buffer.from(value, "base64");
      if (key.length !== 32 || key.toString("base64") !== value) throw new Error();
      return [id, key];
    }));
  } catch {
    throw new Error("WEB_SESSION_KEYS deve ser um JSON de chaves Base64 de 32 bytes.");
  }
  const active = process.env.WEB_SESSION_ACTIVE_KEY ?? "";
  if (!keys[active]) throw new Error("WEB_SESSION_ACTIVE_KEY não identifica uma chave configurada.");
  return { keys, active };
}

function pool() {
  const connectionString = process.env.WEB_SESSION_DATABASE_URL;
  if (!connectionString) throw new Error("WEB_SESSION_DATABASE_URL não configurada.");
  const global = globalThis as typeof globalThis & { librisSessionPool?: Pool };
  global.librisSessionPool ??= new Pool({ connectionString, max: 10, application_name: "libris-web-sessions" });
  return global.librisSessionPool;
}

function encrypt(payload: SessionPayload) {
  const { keys, active } = configuredKeys();
  const iv = randomBytes(12);
  const cipher = createCipheriv("aes-256-gcm", keys[active], iv);
  cipher.setAAD(Buffer.from(`libris-session:v1:${active}`));
  const ciphertext = Buffer.concat([cipher.update(JSON.stringify(payload)), cipher.final()]);
  return { keyId: active, iv, tag: cipher.getAuthTag(), ciphertext };
}

function decrypt(keyId: string, iv: Buffer, tag: Buffer, ciphertext: Buffer): SessionPayload {
  const { keys } = configuredKeys();
  const key = keys[keyId];
  if (!key) throw new Error("Chave de sessão indisponível.");
  const decipher = createDecipheriv("aes-256-gcm", key, iv);
  decipher.setAAD(Buffer.from(`libris-session:v1:${keyId}`));
  decipher.setAuthTag(tag);
  const payload = JSON.parse(Buffer.concat([decipher.update(ciphertext), decipher.final()]).toString("utf8"));
  if (!payload || typeof payload.sub !== "string" || typeof payload.oidcIssuer !== "string" ||
      typeof payload.accessToken !== "string" || typeof payload.accessTokenExpiresAt !== "number") {
    throw new Error("Conteúdo de sessão inconsistente.");
  }
  return payload as SessionPayload;
}

function digest(sessionId: string) {
  if (!idPattern.test(sessionId)) return null;
  return createHash("sha256").update(sessionId).digest();
}

export function sessionCookieOptions(maxAge: number) {
  const { redirectUri } = oidcSettings();
  return {
    httpOnly: true,
    secure: redirectUri.protocol === "https:",
    sameSite: "lax" as const,
    path: sessionCookiePath,
    maxAge: Math.max(0, maxAge),
  };
}

export async function createSession(payload: SessionPayload) {
  const sessionId = randomBytes(32).toString("base64url");
  const { keyId, iv, tag, ciphertext } = encrypt(payload);
  const configuredLifetime = Number(process.env.WEB_SESSION_SECONDS ?? "28800");
  const lifetime = Number.isSafeInteger(configuredLifetime) && configuredLifetime > 0
    ? Math.min(configuredLifetime, maxSessionSeconds) : 28800;
  const expiresAt = new Date(Date.now() + lifetime * 1000);
  await pool().query(
    `INSERT INTO libris_web.sessions (session_id_hash, user_sub, key_id, nonce, auth_tag, encrypted_data, expires_at)
     VALUES ($1, $2, $3, $4, $5, $6, $7)`,
    [digest(sessionId), payload.sub, keyId, iv, tag, ciphertext, expiresAt],
  );
  return { sessionId, maxAge: lifetime };
}

async function load(client: Pool | PoolClient, sessionId: string, lock = false) {
  const idHash = digest(sessionId);
  if (!idHash) return null;
  const result = await client.query(
    `SELECT key_id, nonce, auth_tag, encrypted_data, expires_at, revoked_at
       FROM libris_web.sessions WHERE session_id_hash = $1${lock ? " FOR UPDATE" : ""}`,
    [idHash],
  );
  const row = result.rows[0];
  if (!row || row.revoked_at || new Date(row.expires_at).getTime() <= Date.now()) return null;
  try {
    const payload = decrypt(row.key_id, row.nonce, row.auth_tag, row.encrypted_data);
    if (payload.oidcIssuer !== oidcSettings().issuer.href || !payload.sub.trim()) return null;
    return { payload, row };
  } catch {
    return null;
  }
}

async function authenticatedPayload(sessionId: string | undefined) {
  if (!sessionId) return null;
  const idHash = digest(sessionId);
  if (!idHash) return null;
  const client = await pool().connect();
  try {
    await client.query("BEGIN");
    const loaded = await load(client, sessionId, true);
    if (!loaded) { await client.query("ROLLBACK"); return null; }
    let { payload } = loaded;
    let needsWrite = configuredKeys().active !== loaded.row.key_id;
    if (payload.accessTokenExpiresAt <= Math.floor(Date.now() / 1000) + 30) {
      if (!payload.refreshToken) { await client.query("UPDATE libris_web.sessions SET revoked_at=now(), encrypted_data=''::bytea WHERE session_id_hash=$1", [idHash]); await client.query("COMMIT"); return null; }
      try {
        const { allowInsecureRequests, discovery, ClientSecretPost, refreshTokenGrant } = await import("openid-client");
        const { issuer, clientId } = oidcSettings();
        const clientSecret = process.env.OIDC_CLIENT_SECRET;
        if (!clientSecret) throw new Error("OIDC client secret unavailable");
        const config = await discovery(issuer, clientId, undefined, ClientSecretPost(clientSecret), {
          execute: issuer.protocol === "http:" && issuer.hostname === "localhost" ? [allowInsecureRequests] : [],
        });
        const tokens = await refreshTokenGrant(config, payload.refreshToken);
        const claims = tokens.claims();
        const expiresIn = tokens.expiresIn();
        if (!tokens.access_token || expiresIn == null || (claims?.sub && claims.sub !== payload.sub)) throw new Error("Invalid token refresh");
        payload = { ...payload, accessToken: tokens.access_token, accessTokenExpiresAt: Math.floor(Date.now() / 1000) + expiresIn,
          refreshToken: tokens.refresh_token ?? payload.refreshToken };
        needsWrite = true;
      } catch {
        await client.query("UPDATE libris_web.sessions SET revoked_at=now(), encrypted_data=''::bytea WHERE session_id_hash=$1", [idHash]);
        await client.query("COMMIT");
        return null;
      }
    }
    if (needsWrite) {
      const encrypted = encrypt(payload);
      await client.query(
        `UPDATE libris_web.sessions SET key_id=$2, nonce=$3, auth_tag=$4, encrypted_data=$5, updated_at=now()
         WHERE session_id_hash=$1`, [idHash, encrypted.keyId, encrypted.iv, encrypted.tag, encrypted.ciphertext],
      );
    }
    await client.query("COMMIT");
    return payload;
  } catch (error) {
    await client.query("ROLLBACK").catch(() => undefined);
    throw error;
  } finally { client.release(); }
}

export async function authenticatedAccessToken(sessionId: string | undefined) {
  const payload = await authenticatedPayload(sessionId);
  return payload?.accessToken ?? null;
}

export async function authenticatedIdentity(sessionId: string | undefined) {
  const payload = await authenticatedPayload(sessionId);
  if (!payload) return null;
  return {
    issuer: payload.oidcIssuer,
    subject: payload.sub,
    displayName: payload.displayName ?? null,
    roles: Array.isArray(payload.roles) ? payload.roles.filter((role): role is string => typeof role === "string" && role.trim() !== "") : [],
    pictureUrl: payload.pictureUrl ?? null,
  };
}

export async function revokeSession(sessionId: string | undefined) {
  const idHash = sessionId ? digest(sessionId) : null;
  if (!idHash) return;
  await pool().query("UPDATE libris_web.sessions SET revoked_at=COALESCE(revoked_at, now()), encrypted_data=''::bytea WHERE session_id_hash=$1", [idHash]);
}
