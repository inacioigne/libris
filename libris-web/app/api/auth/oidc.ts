export const loginCookieName = "libris_oidc_login";

export function loginReturnUrl(value: unknown, redirectUri: URL): URL {
  const fallback = new URL("/", redirectUri);
  if (typeof value !== "string" || !value.startsWith("/") || value.startsWith("//")) {
    return fallback;
  }

  const target = URL.parse(value, redirectUri);
  if (!target || target.origin !== redirectUri.origin) {
    return fallback;
  }
  return target;
}

export function oidcSettings() {
  const issuer = new URL(process.env.OIDC_ISSUER ?? "http://localhost:8080/realms/libris");
  const redirectUri = new URL(
    "/api/auth/callback/keycloak",
    process.env.APP_ORIGIN ?? "http://localhost:3000",
  );

  return {
    issuer,
    redirectUri,
    clientId: process.env.OIDC_CLIENT_ID ?? "libris-web",
    loginCookie: {
      httpOnly: true,
      secure: redirectUri.protocol === "https:",
      sameSite: "lax" as const,
      path: redirectUri.pathname,
      maxAge: 600,
    },
  };
}
