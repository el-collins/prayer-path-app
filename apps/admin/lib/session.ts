import "server-only";
import { cookies } from "next/headers";
import { createAccountClient } from "@prayerpath/api-client/accounts";
export const SESSION_COOKIE = "prayerpath_admin";
export function serverApi(token: string) {
  return createAccountClient(
    process.env.API_BASE_URL ??
      process.env.NEXT_PUBLIC_API_BASE_URL ??
      "http://localhost:8000/api/v1",
    async () => token,
  );
}
export async function sessionToken() {
  return (await cookies()).get(SESSION_COOKIE)?.value;
}
