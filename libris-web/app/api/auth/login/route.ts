import { createHash, randomBytes } from "node:crypto";
import { NextResponse } from "next/server";
import { loginCookieName, oidcSettings } from "../oidc";

export function GET() {
  const { issuer, redirectUri, clientId, loginCookie } = oidcSettings();
  const issuerUrl = issuer.href;
  const authorizationUrl = new URL(
    "protocol/openid-connect/auth",
    issuerUrl.endsWith("/") ? issuerUrl : issuerUrl + "/",
  );

  const state = randomBytes(32).toString("base64url");
  const nonce = randomBytes(32).toString("base64url");
  const verifier = randomBytes(32).toString("base64url");

  authorizationUrl.search = new URLSearchParams({
    client_id: clientId,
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
  response.cookies.set(loginCookieName, JSON.stringify({ state, nonce, verifier }), loginCookie);
  return response;
}
