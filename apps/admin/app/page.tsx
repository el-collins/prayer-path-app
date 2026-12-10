import Image from "next/image";
import Link from "next/link";
import { redirect } from "next/navigation";
import { ApiError } from "@prayerpath/api-client/accounts";
import { ConnectionCheck } from "@/components/connection-check";
import { SessionControls } from "@/components/session-controls";
import { serverApi, sessionToken } from "@/lib/session";

export default async function Home() {
  const token = await sessionToken();
  if (!token) redirect("/sign-in");
  const api = serverApi(token);
  const result = await Promise.all([api.me(), api.adminOverview()]).then(
    ([user, overview]) => ({ user, overview, error: null }),
    (error: unknown) => ({ user: null, overview: null, error }),
  );
  if (
    result.error instanceof ApiError &&
    [401, 403].includes(result.error.status)
  )
    redirect("/sign-in");
  if (!result.user || !result.overview)
    return (
      <main className="mx-auto max-w-xl px-6 py-16">
        <h1 className="text-3xl font-bold">
          PrayerPath is temporarily unavailable.
        </h1>
        <p className="my-6">
          We could not load your administration workspace. Please try again.
        </p>
        <Link className="underline" href="/">
          Retry
        </Link>
        <div className="mt-6">
          <SessionControls />
        </div>
      </main>
    );
  return (
    <main className="mx-auto min-h-screen max-w-5xl px-6 py-10 sm:py-16">
      <header className="flex flex-wrap items-center justify-between gap-4 border-b border-[#143b33]/15 pb-8">
        <div className="flex items-center gap-3">
          <Image src="/prayerpath-icon.png" alt="" width={48} height={48} />
          <p className="text-lg font-bold">PrayerPath · Administration</p>
        </div>
        <SessionControls />
      </header>
      <section className="py-12">
        <p className="mb-4 text-sm font-semibold uppercase tracking-widest text-[#79561d]">
          Welcome, {result.user.display_name || "administrator"}
        </p>
        <h1 className="font-serif text-4xl sm:text-5xl">
          A home for your prayer library.
        </h1>
        <p className="mt-5 max-w-2xl text-lg text-[#465c55]">
          Create guide records and organise prayer categories in your library.
        </p>
      </section>
      <dl className="mb-10 grid gap-4 sm:grid-cols-2">
        {[
          ["Registered accounts", result.overview.user_count],
          ["Active prayer categories", result.overview.active_category_count],
        ].map(([label, value]) => (
          <div
            key={label}
            className="rounded-2xl border border-[#143b33]/15 bg-white p-6"
          >
            <dt className="text-[#465c55]">{label}</dt>
            <dd className="mt-3 text-4xl font-bold">{value}</dd>
          </div>
        ))}
      </dl>
      <Link
        className="mb-8 inline-block rounded-lg bg-[#143b33] px-6 py-3 font-semibold text-white"
        href="/library"
      >
        Manage prayer library
      </Link>
      <ConnectionCheck />
    </main>
  );
}
