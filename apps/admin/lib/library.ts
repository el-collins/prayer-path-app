import "server-only";
import { sessionToken } from "@/lib/session";

export type AdminCategory = {
  id: string;
  name: string;
  slug: string;
  description: string | null;
  sort_order: number;
  is_active: boolean;
};
export type Guide = {
  id: string;
  title: string;
  description: string | null;
  category_id: string | null;
  publisher: string | null;
  publication_date: string | null;
  status: string;
  approved_point_count: number;
  total_point_count: number;
};
export async function libraryRequest<T>(
  path: string,
  method = "GET",
  body?: unknown,
): Promise<T> {
  const token = await sessionToken();
  if (!token) throw new Error("Please sign in again.");
  const base =
    process.env.API_BASE_URL ??
    process.env.NEXT_PUBLIC_API_BASE_URL ??
    "http://localhost:8000/api/v1";
  const response = await fetch(`${base.replace(/\/+$/, "")}/admin/${path}`, {
    method,
    headers: {
      Authorization: `Bearer ${token}`,
      "Content-Type": "application/json",
    },
    body: body === undefined ? undefined : JSON.stringify(body),
    cache: "no-store",
    signal: AbortSignal.timeout(12000),
  });
  if (!response.ok) {
    // Only display deliberate document API messages, never raw infrastructure errors.
    if ([404, 409, 413, 422].includes(response.status)) {
      const body: unknown = await response.json().catch(() => null);
      if (
        body &&
        typeof body === "object" &&
        "detail" in body &&
        typeof body.detail === "string"
      )
        throw new Error(body.detail);
    }
    const messages: Record<number, string> = {
      401: "Your session expired. Please sign in again.",
      403: "A verified administrator account is required.",
      404: "This record no longer exists. Reload the library.",
      413: "This PDF exceeds the configured upload size limit.",
      409: "That category slug already exists, or a reference changed. Check your entries.",
      422: "Check all fields. Titles and names cannot be blank; slugs use lowercase letters, numbers and hyphens.",
    };
    throw new Error(
      messages[response.status] ??
        "The library is unavailable. Please try again.",
    );
  }
  return response.status === 204
    ? (undefined as T)
    : (response.json() as Promise<T>);
}
