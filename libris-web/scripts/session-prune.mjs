import pg from "pg";
import nextEnv from "@next/env";

nextEnv.loadEnvConfig(process.cwd());
const connectionString = process.env.WEB_SESSION_DATABASE_URL;
if (!connectionString) throw new Error("WEB_SESSION_DATABASE_URL não configurada.");
const pool = new pg.Pool({ connectionString, max: 1, application_name: "libris-web-session-prune" });
try {
  const result = await pool.query(
    `WITH expired AS (
       SELECT session_id_hash FROM libris_web.sessions
       WHERE expires_at <= now() OR revoked_at <= now() - interval '30 days'
       ORDER BY expires_at LIMIT 5000 FOR UPDATE SKIP LOCKED
     ) DELETE FROM libris_web.sessions s USING expired e
       WHERE s.session_id_hash=e.session_id_hash`,
  );
  console.log(`Registros de sessão removidos: ${result.rowCount ?? 0}`);
} finally {
  await pool.end();
}
