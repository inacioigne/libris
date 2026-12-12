import { jwtDecrypt } from "jose";
import { oidcSettings } from "./oidc";

export const sessionCookieName = "libris_session";

export function sessionKey() {
  const secret = process.env.AUTH_SESSION_SECRET ?? "";
  return /^[0-9a-fA-F]{64}$/.test(secret) ? Buffer.from(secret, "hex") : null;
}

async function readSession(session: string | undefined) {
  const key = sessionKey();
  if (!session || !key) {
    return null;
  }

  const { issuer } = oidcSettings();
  try {
    const { payload } = await jwtDecrypt(session, key, {
      keyManagementAlgorithms: ["dir"],
      contentEncryptionAlgorithms: ["A256GCM"],
      requiredClaims: ["exp", "sub", "oidcIssuer"],
    });

    if (payload.oidcIssuer !== issuer.href || !payload.sub?.trim()) {
      return null;
    }

    return payload;
  } catch {
    return null;
  }
}

export async function authenticatedAccessToken(session: string | undefined) {
  const payload = await readSession(session);
  return typeof payload?.accessToken === "string" ? payload.accessToken : null;
}

export async function authenticatedIdentity(session: string | undefined) {
  const payload = await readSession(session);
  if (!payload?.sub || typeof payload.oidcIssuer !== "string") {
    return null;
  }

  return {
    issuer: payload.oidcIssuer,
    subject: payload.sub,
    displayName:
      typeof payload.displayName === "string" ? payload.displayName : null,
    roles: Array.isArray(payload.roles)
      ? payload.roles.filter(
          (role): role is string =>
            typeof role === "string" && role.trim() !== "",
        )
      : [],
    pictureUrl:
      typeof payload.pictureUrl === "string" ? payload.pictureUrl : null,
  };
}
