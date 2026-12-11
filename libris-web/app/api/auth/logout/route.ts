import { type NextRequest, NextResponse } from "next/server";
import { loginCookieName, oidcSettings } from "../oidc";
import { sessionCookieName } from "../session";

const responseHeaders = {
  "Cache-Control": "no-store",
  "Referrer-Policy": "no-referrer",
};

export function POST(request: NextRequest) {
  const { issuer, redirectUri, clientId, loginCookie } = oidcSettings();
  if (request.headers.get("origin") !== redirectUri.origin) {
    return new NextResponse(null, { status: 403, headers: responseHeaders });
  }

  const home = new URL("/", redirectUri);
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
  response.cookies.set(sessionCookieName, "", { ...loginCookie, path: "/", maxAge: 0 });
  response.cookies.set(loginCookieName, "", { ...loginCookie, maxAge: 0 });
  return response;
}
