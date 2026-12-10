import Image from "next/image";
import { SignInForm } from "@/components/sign-in-form";
export default function SignInPage() {
  return (
    <main className="mx-auto min-h-screen max-w-lg px-6 py-12 sm:py-20">
      <header className="mb-14 flex items-center gap-3">
        <Image src="/prayerpath-icon.png" alt="" width={48} height={48} />
        <span className="text-xl font-bold">PrayerPath</span>
      </header>
      <p className="mb-3 text-sm font-semibold uppercase tracking-widest text-[#79561d]">
        Administration
      </p>
      <h1 className="mb-4 font-serif text-4xl">Care for the prayer library.</h1>
      <p className="mb-8 text-[#465c55]">
        Sign in with your administrator account to continue.
      </p>
      <SignInForm />
    </main>
  );
}
