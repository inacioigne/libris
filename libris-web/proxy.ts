import { type NextRequest, NextResponse } from "next/server";
import { oidcSettings } from "./app/api/auth/oidc";
import { authenticatedIdentity, sessionCookieName } from "./app/api/auth/session";

export async function proxy(request: NextRequest) {
  const identity = await authenticatedIdentity(request.cookies.get(sessionCookieName)?.value);
  if (!identity) {
    const { redirectUri } = oidcSettings();
    const loginUrl = new URL("/api/auth/login", redirectUri);
    loginUrl.searchParams.set("returnTo", request.nextUrl.pathname + request.nextUrl.search);
    return NextResponse.redirect(loginUrl, {
      status: 303,
      headers: { "Cache-Control": "no-store" },
    });
  }

  return NextResponse.next({ headers: { "Cache-Control": "private, no-store" } });
}

export const config = {
  matcher: "/admin/:path*",
};
