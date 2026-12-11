import { cookies } from "next/headers";
import {
  authenticatedIdentity,
  sessionCookieName,
} from "@/app/api/auth/session";

export async function requestIdentity() {
  const cookieStore = await cookies();
  return authenticatedIdentity(cookieStore.get(sessionCookieName)?.value);
}
