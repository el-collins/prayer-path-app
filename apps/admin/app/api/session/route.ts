import { NextRequest, NextResponse } from "next/server";
import { ApiError } from "@prayerpath/api-client/accounts";
import { serverApi, SESSION_COOKIE } from "@/lib/session";
function sameOrigin(request: NextRequest) {
  const origin = request.headers.get("origin");
  if (!origin) return false;

  const allowed = process.env.ADMIN_ORIGIN;
  if (allowed) return origin === allowed;

  const host =
    request.headers.get("x-forwarded-host") ?? request.headers.get("host");
  const proto =
    request.headers.get("x-forwarded-proto") ??
    request.nextUrl.protocol.replace(":", "");
  return origin === `${proto}://${host}`;
}
const cookieOptions = {
  httpOnly: true,
  secure: process.env.NODE_ENV === "production",
  sameSite: "strict" as const,
  path: "/",
};
export async function POST(request: NextRequest) {
  if (!sameOrigin(request))
    return NextResponse.json(
      { error: "Request origin rejected." },
      { status: 403 },
    );
  const header = request.headers.get("authorization") ?? "";
  const token = header.startsWith("Bearer ") ? header.slice(7) : "";
  if (!token || token.length > 3800 || token.trim() !== token)
    return NextResponse.json(
      { error: "Invalid sign-in token." },
      { status: 401 },
    );
  try {
    const user = await serverApi(token).me();
    if (!user.email_verified || !["admin", "superadmin"].includes(user.role))
      return NextResponse.json(
        {
          error: "An administrator account with a verified email is required.",
        },
        { status: 403 },
      );
    const response = NextResponse.json(
      { ok: true },
      { headers: { "Cache-Control": "no-store" } },
    );
    response.cookies.set(SESSION_COOKIE, token, {
      ...cookieOptions,
      maxAge: 3600,
    });
    return response;
  } catch (error) {
    const status = error instanceof ApiError ? error.status : 503;
    return NextResponse.json(
      {
        error:
          status === 401
            ? "Your sign-in has expired. Please sign in again."
            : "Unable to verify administrator access. Please try again.",
      },
      { status, headers: { "Cache-Control": "no-store" } },
    );
  }
}
export async function DELETE(request: NextRequest) {
  if (!sameOrigin(request))
    return NextResponse.json(
      { error: "Request origin rejected." },
      { status: 403 },
    );
  const response = NextResponse.json(
    { ok: true },
    { headers: { "Cache-Control": "no-store" } },
  );
  response.cookies.set(SESSION_COOKIE, "", { ...cookieOptions, maxAge: 0 });
  return response;
}
