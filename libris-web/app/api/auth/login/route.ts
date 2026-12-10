import { createHash, randomBytes } from "node:crypto";
import { NextResponse } from "next/server";

const callbackPath = "/api/auth/callback/keycloak";

export function GET() {
  const issuer = process.env.OIDC_ISSUER ?? "http://localhost:8080/realms/libris";
  const appOrigin = process.env.APP_ORIGIN ?? "http://localhost:3000";
  const redirectUri = new URL(callbackPath, appOrigin);
  const authorizationUrl = new URL(
    "protocol/openid-connect/auth",
    issuer.endsWith("/") ? issuer : issuer + "/",
  );

  const state = randomBytes(32).toString("base64url");
  const nonce = randomBytes(32).toString("base64url");
  const verifier = randomBytes(32).toString("base64url");

  authorizationUrl.search = new URLSearchParams({
    client_id: process.env.OIDC_CLIENT_ID ?? "libris-web",
    redirect_uri: redirectUri.href,
    response_type: "code",
    scope: "openid",
    state,
    nonce,
    code_challenge: createHash("sha256").update(verifier).digest("base64url"),
    code_challenge_method: "S256",
  }).toString();

  const response = NextResponse.redirect(authorizationUrl, {
    status: 302,
    headers: { "Cache-Control": "no-store" },
  });
  response.cookies.set("libris_oidc_login", JSON.stringify({ state, nonce, verifier }), {
    httpOnly: true,
    secure: redirectUri.protocol === "https:",
    sameSite: "lax",
    path: callbackPath,
    maxAge: 600,
  });
  return response;
}
