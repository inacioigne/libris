import "server-only";

import { cookies } from "next/headers";
import {
  authenticatedAccessToken,
  revokeSession,
  sessionCookieName,
} from "@/app/api/auth/session";

export type WorkspaceList = {
  items: {
    id: string;
    state: string;
    revision: number;
    title: string | null;
    authors: string[];
    updated_at: string;
  }[];
  total: number;
  limit: number;
  offset: number;
};

type ListResult =
  | { status: "ok"; data: WorkspaceList }
  | { status: "unauthenticated" }
  | { status: "error" };

export async function listWorkspaces({
  limit,
  offset,
}: {
  limit: number;
  offset: number;
}): Promise<ListResult> {
  const cookieStore = await cookies();
  const token = await authenticatedAccessToken(cookieStore.get(sessionCookieName)?.value);
  if (!token) {
    return { status: "unauthenticated" };
  }

  try {
    const url = new URL("/bibliographic/workspaces", process.env.LIBRIS_API_URL ?? "http://localhost:8000");
    url.search = new URLSearchParams({ limit: String(limit), offset: String(offset) }).toString();
    const response = await fetch(url, {
      headers: { Authorization: `Bearer ${token}` },
      cache: "no-store",
      redirect: "error",
    });

    if (response.status === 401) {
      await revokeSession(cookieStore.get(sessionCookieName)?.value);
      return { status: "unauthenticated" };
    }
    if (!response.ok) {
      return { status: "error" };
    }

    return { status: "ok", data: await response.json() };
  } catch {
    return { status: "error" };
  }
}
