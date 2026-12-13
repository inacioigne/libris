import { readFile } from "node:fs/promises";
import pg from "pg";
import nextEnv from "@next/env";

nextEnv.loadEnvConfig(process.cwd());
const connectionString = process.env.WEB_SESSION_DATABASE_URL;
if (!connectionString) throw new Error("WEB_SESSION_DATABASE_URL não configurada.");
const pool = new pg.Pool({ connectionString, max: 1, application_name: "libris-web-session-migrate" });
try {
  const sql = await readFile(new URL("../migrations/0001_oidc_sessions.up.sql", import.meta.url), "utf8");
  await pool.query("BEGIN");
  try {
    await pool.query(sql);
    await pool.query("COMMIT");
    console.log("Migração de sessões OIDC aplicada.");
  } catch (error) {
    await pool.query("ROLLBACK");
    throw error;
  }
} finally {
  await pool.end();
}
