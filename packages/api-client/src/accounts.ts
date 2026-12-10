export type UserProfile = {
  id: string;
  email: string | null;
  email_verified: boolean;
  display_name: string;
  role: "user" | "admin" | "superadmin";
  is_active: boolean;
  created_at: string;
  updated_at: string;
};

export type Category = {
  id: string;
  name: string;
  slug: string;
  description: string | null;
  sort_order: number;
};

export class ApiError extends Error {
  status: number;
  constructor(status: number, message: string) {
    super(message);
    this.name = "ApiError";
    this.status = status;
  }
}

function record(value: unknown): value is Record<string, unknown> {
  return typeof value === "object" && value !== null;
}

function profile(value: unknown): UserProfile {
  if (
    !record(value) ||
    typeof value.id !== "string" ||
    (value.email !== null && typeof value.email !== "string") ||
    typeof value.display_name !== "string" ||
    typeof value.email_verified !== "boolean" ||
    typeof value.is_active !== "boolean" ||
    !["user", "admin", "superadmin"].includes(String(value.role)) ||
    typeof value.created_at !== "string" ||
    typeof value.updated_at !== "string"
  )
    throw new Error("The service returned an unexpected profile.");
  return value as UserProfile;
}

export function createAccountClient(
  baseUrl: string,
  getToken: () => Promise<string>,
  request: typeof fetch = globalThis.fetch,
) {
  async function call(
    path: string,
    method = "GET",
    body?: unknown,
  ): Promise<unknown> {
    const token = await getToken();
    const controller = new AbortController();
    const timeout = setTimeout(() => controller.abort(), 12000);
    try {
      const response = await request(`${baseUrl.replace(/\/+$/, "")}${path}`, {
        method,
        headers: {
          Authorization: `Bearer ${token}`,
          Accept: "application/json",
          ...(body ? { "Content-Type": "application/json" } : {}),
        },
        body: body ? JSON.stringify(body) : undefined,
        cache: "no-store",
        signal: controller.signal,
      });
      if (!response.ok) {
        const message =
          response.status === 401
            ? "Your session has expired. Please sign in again."
            : response.status === 403
              ? "You do not have access to this account or action."
              : response.status === 422
                ? "Check the information you entered and try again."
                : "The service is unavailable. Please try again later.";
        throw new ApiError(response.status, message);
      }
      return await response.json();
    } catch (error) {
      if (controller.signal.aborted)
        throw new Error("The connection timed out. Please try again.");
      if (error instanceof TypeError)
        throw new Error(
          "Unable to connect. Check your connection and try again.",
        );
      throw error;
    } finally {
      clearTimeout(timeout);
    }
  }
  return {
    me: async () => profile(await call("/me")),
    updateProfile: async (displayName: string) =>
      profile(await call("/me", "PATCH", { display_name: displayName.trim() })),
    categories: async (): Promise<Category[]> => {
      const data = await call("/categories");
      if (
        !Array.isArray(data) ||
        !data.every(
          (item) =>
            record(item) &&
            typeof item.id === "string" &&
            typeof item.name === "string" &&
            typeof item.slug === "string" &&
            (item.description === null ||
              typeof item.description === "string") &&
            typeof item.sort_order === "number",
        )
      ) {
        throw new Error("The service returned unexpected categories.");
      }
      return data as Category[];
    },
    adminOverview: async (): Promise<{
      user_count: number;
      active_category_count: number;
    }> => {
      const data = await call("/admin/overview");
      if (
        !record(data) ||
        typeof data.user_count !== "number" ||
        typeof data.active_category_count !== "number"
      )
        throw new Error("The service returned an unexpected overview.");
      return {
        user_count: data.user_count,
        active_category_count: data.active_category_count,
      };
    },
  };
}
