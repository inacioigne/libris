import assert from "node:assert/strict";
import { createHash, randomBytes } from "node:crypto";
import { after, before, test } from "node:test";
import { Pool } from "pg";

const testDatabaseUrl = process.env.SESSION_TEST_DATABASE_URL;
let db: Pool | undefined;
let api: typeof import("../app/api/auth/session");

if (testDatabaseUrl) {
  const parsed = new URL(testDatabaseUrl);
  if (!/^(localhost|127\.0\.0\.1|postgres)$/.test(parsed.hostname) || !parsed.pathname.includes("test")) {
    throw new Error("SESSION_TEST_DATABASE_URL deve apontar para localhost/postgres e um banco com 'test' no nome.");
  }
  process.env.WEB_SESSION_DATABASE_URL = testDatabaseUrl;
  process.env.OIDC_ISSUER = "http://localhost:8080/realms/libris";
  process.env.WEB_SESSION_ACTIVE_KEY = "test-key";
  process.env.WEB_SESSION_KEYS = JSON.stringify({ "test-key": randomBytes(32).toString("base64") });
  process.env.WEB_SESSION_SECONDS = "600";
  db = new Pool({ connectionString: testDatabaseUrl });
}

before(async () => {
  if (testDatabaseUrl) api = await import("../app/api/auth/session");
});
after(async () => {
  await db?.end();
  await (globalThis as typeof globalThis & { librisSessionPool?: Pool }).librisSessionPool?.end();
});

test("persiste payload cifrado recuperável via PostgreSQL", { skip: !testDatabaseUrl }, async () => {
  const payload = {
    oidcIssuer: "http://localhost:8080/realms/libris",
    sub: `integration-${randomBytes(8).toString("hex")}`,
    accessToken: `access-${randomBytes(16).toString("hex")}`,
    refreshToken: `refresh-${randomBytes(16).toString("hex")}`,
    accessTokenExpiresAt: Math.floor(Date.now() / 1000) + 600,
    displayName: "Catalogador de teste",
    roles: ["libris-cataloger"],
  };
  const { sessionId } = await api!.createSession(payload);
  assert.match(sessionId, /^[A-Za-z0-9_-]{43}$/);
  assert.equal(sessionId.includes(payload.accessToken), false);
  const hash = createHash("sha256").update(sessionId).digest();
  const stored = await db!.query("SELECT encrypted_data, key_id FROM libris_web.sessions WHERE session_id_hash=$1", [hash]);
  assert.equal(stored.rowCount, 1);
  assert.equal(stored.rows[0].key_id, "test-key");
  assert.equal(stored.rows[0].encrypted_data.includes(Buffer.from(payload.accessToken)), false);
  const [identity, recoveredToken] = await Promise.all([
    api!.authenticatedIdentity(sessionId),
    api!.authenticatedAccessToken(sessionId),
  ]);
  assert.deepEqual(identity, {
    issuer: payload.oidcIssuer,
    subject: payload.sub,
    displayName: payload.displayName,
    roles: payload.roles,
    pictureUrl: null,
  });
  assert.equal(recoveredToken, payload.accessToken);
  await api!.revokeSession(sessionId);
  assert.equal(await api!.authenticatedIdentity(sessionId), null);
  const revoked = await db!.query("SELECT octet_length(encrypted_data) AS payload_size FROM libris_web.sessions WHERE session_id_hash=$1", [hash]);
  assert.equal(revoked.rows[0].payload_size, 0);
});

test("rejeita cookie inválido, sessão inexistente e sessão expirada", { skip: !testDatabaseUrl }, async () => {
  assert.equal(await api!.authenticatedIdentity("bad-id"), null);
  assert.equal(await api!.authenticatedIdentity(randomBytes(32).toString("base64url")), null);
  const { sessionId } = await api!.createSession({
    oidcIssuer: "http://localhost:8080/realms/libris", sub: `expired-${randomBytes(8).toString("hex")}`,
    accessToken: "not-for-browser", accessTokenExpiresAt: Math.floor(Date.now() / 1000) + 600,
  });
  await db!.query("UPDATE libris_web.sessions SET created_at=now()-interval '2 seconds', expires_at=now()-interval '1 second' WHERE session_id_hash=$1", [createHash("sha256").update(sessionId).digest()]);
  assert.equal(await api!.authenticatedIdentity(sessionId), null);
});

test("rotaciona a chave no próximo acesso e valida atributos do cookie", { skip: !testDatabaseUrl }, async () => {
  const oldKey = randomBytes(32).toString("base64");
  const newKey = randomBytes(32).toString("base64");
  process.env.WEB_SESSION_KEYS = JSON.stringify({ "test-key": oldKey, "next-key": newKey });
  process.env.WEB_SESSION_ACTIVE_KEY = "test-key";
  const { sessionId } = await api!.createSession({
    oidcIssuer: "http://localhost:8080/realms/libris", sub: `rotate-${randomBytes(8).toString("hex")}`,
    accessToken: "opaque", accessTokenExpiresAt: Math.floor(Date.now() / 1000) + 600,
  });
  process.env.WEB_SESSION_KEYS = JSON.stringify({ "wrong-key": randomBytes(32).toString("base64") });
  process.env.WEB_SESSION_ACTIVE_KEY = "wrong-key";
  assert.equal(await api!.authenticatedIdentity(sessionId), null);
  process.env.WEB_SESSION_KEYS = JSON.stringify({ "test-key": oldKey, "next-key": newKey });
  process.env.WEB_SESSION_ACTIVE_KEY = "next-key";
  assert.ok(await api!.authenticatedIdentity(sessionId));
  const row = await db!.query("SELECT key_id FROM libris_web.sessions WHERE session_id_hash=$1", [createHash("sha256").update(sessionId).digest()]);
  assert.equal(row.rows[0].key_id, "next-key");
  assert.equal(api!.sessionCookieOptions(3600).httpOnly, true);
  assert.equal(api!.sessionCookieOptions(3600).sameSite, "lax");
  assert.equal(api!.sessionCookieOptions(3600).path, "/");
  assert.equal(api!.sessionCookieOptions(3600).secure, false);
  const previousOrigin = process.env.APP_ORIGIN;
  process.env.APP_ORIGIN = "https://library.example";
  assert.equal(api!.sessionCookieOptions(3600).secure, true);
  if (previousOrigin === undefined) delete process.env.APP_ORIGIN;
  else process.env.APP_ORIGIN = previousOrigin;
});
