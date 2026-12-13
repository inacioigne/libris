import { type NextRequest, NextResponse } from "next/server";
import {
  allowInsecureRequests,
  authorizationCodeGrant,
  ClientSecretPost,
  discovery,
  enableNonRepudiationChecks,
} from "openid-client";
import { loginCookieName, loginReturnUrl, oidcSettings } from "../../oidc";
import { createSession, sessionCookieName, sessionCookieOptions } from "../../session";

const responseHeaders = {
  "Cache-Control": "no-store",
  "Referrer-Policy": "no-referrer",
};

function readLogin(value: string | undefined) {
  try {
    const login = JSON.parse(value ?? "null");
    const valid = /^[A-Za-z0-9_-]{43}$/;
    if (
      login &&
      typeof login.state === "string" &&
      valid.test(login.state) &&
      typeof login.nonce === "string" &&
      valid.test(login.nonce) &&
      typeof login.verifier === "string" &&
      valid.test(login.verifier)
    ) {
      return {
        state: login.state,
        nonce: login.nonce,
        verifier: login.verifier,
        returnTo: login.returnTo,
      };
    }
  } catch {
    // A malformed cookie is treated as an absent login attempt.
  }
  return null;
}

export async function GET(request: NextRequest) {
  const { issuer, redirectUri, clientId, loginCookie } = oidcSettings();
  const login = readLogin(request.cookies.get(loginCookieName)?.value);
  const callbackUrl = new URL(redirectUri);
  callbackUrl.search = request.nextUrl.search;
  const params = callbackUrl.searchParams;

  function finish(response: NextResponse) {
    response.cookies.set(loginCookieName, "", { ...loginCookie, maxAge: 0 });
    return response;
  }

  if (
    !login ||
    params.has("error") ||
    params.getAll("state").length !== 1 ||
    params.get("state") !== login.state ||
    params.getAll("code").length !== 1 ||
    !params.get("code")
  ) {
    return finish(
      NextResponse.json(
        {
          error: "Não foi possível concluir o login. Inicie o login novamente.",
        },
        { status: 400, headers: responseHeaders },
      ),
    );
  }

  const clientSecret = process.env.OIDC_CLIENT_SECRET;
  if (!clientSecret) {
    return finish(
      NextResponse.json(
        { error: "Autenticação indisponível: configuração incompleta." },
        { status: 500, headers: responseHeaders },
      ),
    );
  }

  try {
    const config = await discovery(
      issuer,
      clientId,
      undefined,
      ClientSecretPost(clientSecret),
      {
        execute:
          issuer.protocol === "http:" && issuer.hostname === "localhost"
            ? [allowInsecureRequests, enableNonRepudiationChecks]
            : [enableNonRepudiationChecks],
      },
    );

    const tokens = await authorizationCodeGrant(config, callbackUrl, {
      expectedState: login.state,
      expectedNonce: login.nonce,
      pkceCodeVerifier: login.verifier,
    });
    const claims = tokens.claims();
    if (!claims) {
      throw new Error("Missing ID token claims");
    }

    // console.log("[claims]", claims);

    const now = Math.floor(Date.now() / 1000);
    const accessTokenExpiresAt = now + (tokens.expiresIn() ?? 0);
    if (claims.exp <= now || accessTokenExpiresAt <= now) {
      throw new Error("Expired ID token");
    }

    const displayName = [claims.name, claims.preferred_username]
      .find(
        (value): value is string =>
          typeof value === "string" && value.trim() !== "",
      )
      ?.trim()
      .slice(0, 120);
    const { sessionId, maxAge } = await createSession({
      oidcIssuer: claims.iss,
      sub: claims.sub,
      accessToken: tokens.access_token,
      refreshToken: tokens.refresh_token,
      accessTokenExpiresAt,
      displayName,
      roles: claims.roles,
      pictureUrl: typeof claims.picture === "string" ? claims.picture : null,
    });

    const response = NextResponse.redirect(
      loginReturnUrl(login.returnTo, redirectUri),
      {
        status: 303,
        headers: responseHeaders,
      },
    );
    response.cookies.set(sessionCookieName, sessionId, sessionCookieOptions(maxAge));
    return finish(response);
  } catch {
    return finish(
      NextResponse.json(
        {
          error: "Não foi possível concluir o login. Inicie o login novamente.",
        },
        { status: 400, headers: responseHeaders },
      ),
    );
  }
}
