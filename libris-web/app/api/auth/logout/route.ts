import { type NextRequest, NextResponse } from "next/server";
import { loginCookieName, oidcSettings } from "../oidc";
import { revokeSession, sessionCookieName, sessionCookieOptions } from "../session";

const responseHeaders = {
  "Cache-Control": "no-store",
  "Referrer-Policy": "no-referrer",
};

export async function POST(request: NextRequest) {
  const { issuer, redirectUri, clientId, loginCookie } = oidcSettings();
  if (request.headers.get("origin") !== redirectUri.origin) {
    return new NextResponse(null, { status: 403, headers: responseHeaders });
  }

  const home = new URL("/", redirectUri);
  // Revoke locally before redirecting; a Keycloak outage must not preserve a valid local session.
  await revokeSession(request.cookies.get(sessionCookieName)?.value);
  let target = home;
  if (request.cookies.has(sessionCookieName)) {
    target = new URL(
      "protocol/openid-connect/logout",
      issuer.href.endsWith("/") ? issuer.href : issuer.href + "/",
    );
    target.searchParams.set("client_id", clientId);
    target.searchParams.set("post_logout_redirect_uri", home.href);
  }

  const response = NextResponse.redirect(target, { status: 303, headers: responseHeaders });
  response.cookies.set(sessionCookieName, "", sessionCookieOptions(0));
  response.cookies.set(loginCookieName, "", { ...loginCookie, maxAge: 0 });
  return response;
}
