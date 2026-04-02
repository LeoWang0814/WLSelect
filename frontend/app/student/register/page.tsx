"use client";

import Link from "next/link";
import { useEffect, useState } from "react";
import { useRouter } from "next/navigation";

import { Card } from "@/components/card";
import { useIdentity } from "@/components/identity-provider";
import { useLocale } from "@/components/locale-provider";
import { loginWithCredentials } from "@/lib/auth-client";

export default function StudentRegisterPage() {
  const { copy } = useLocale();
  const { selectStudent } = useIdentity();
  const router = useRouter();
  const [form, setForm] = useState({
    email: "",
    password: "",
    confirmPassword: "",
    name: "",
    gradeLevel: "G11",
    system: "AP"
  });
  const [error, setError] = useState<string | null>(null);
  const [submitting, setSubmitting] = useState(false);

  useEffect(() => {
    selectStudent();
  }, [selectStudent]);

  async function handleSignup() {
    if (form.password !== form.confirmPassword) {
      setError("Passwords do not match.");
      return;
    }

    setSubmitting(true);
    setError(null);

    const response = await fetch("/api/signup", {
      method: "POST",
      headers: {
        "Content-Type": "application/json"
      },
      body: JSON.stringify({
        email: form.email,
        password: form.password,
        role: "student",
        name: form.name,
        language: "en",
        gradeLevel: form.gradeLevel,
        system: form.system
      })
    });

    if (!response.ok) {
      const payload = await response.json().catch(() => null);
      setSubmitting(false);
      setError(payload?.error ?? payload?.detail ?? "Signup failed.");
      return;
    }

    await loginWithCredentials({
      email: form.email,
      password: form.password,
      expectedRole: "student"
    });

    selectStudent();
    setSubmitting(false);
    router.push("/");
    router.refresh();
  }

  return (
    <div className="mx-auto max-w-2xl py-8">
      <Card>
        <h1 className="text-3xl font-semibold tracking-tight">Student registration</h1>
        <p className="mt-2 text-sm leading-6 text-[var(--muted)]">
          Create a student account to save favorites and activity while keeping discussion display privacy-aware.
        </p>
        <div className="mt-5 rounded-2xl bg-amber-50 px-4 py-3 text-sm text-amber-800">{copy.privacyWarning}</div>
        <form className="mt-6 grid gap-4 md:grid-cols-2">
          <input
            type="email"
            value={form.email}
            onChange={(event) => setForm((current) => ({ ...current, email: event.target.value }))}
            placeholder="Email"
            className="rounded-2xl border border-[var(--border)] px-4 py-3 outline-none focus:border-[var(--primary)] md:col-span-2"
          />
          <input
            type="password"
            value={form.password}
            onChange={(event) => setForm((current) => ({ ...current, password: event.target.value }))}
            placeholder="Password"
            className="rounded-2xl border border-[var(--border)] px-4 py-3 outline-none focus:border-[var(--primary)]"
          />
          <input
            type="password"
            value={form.confirmPassword}
            onChange={(event) => setForm((current) => ({ ...current, confirmPassword: event.target.value }))}
            placeholder="Confirm password"
            className="rounded-2xl border border-[var(--border)] px-4 py-3 outline-none focus:border-[var(--primary)]"
          />
          <input
            value={form.name}
            onChange={(event) => setForm((current) => ({ ...current, name: event.target.value }))}
            placeholder="Account name"
            className="rounded-2xl border border-[var(--border)] px-4 py-3 outline-none focus:border-[var(--primary)] md:col-span-2"
          />
          <select
            value={form.gradeLevel}
            onChange={(event) => setForm((current) => ({ ...current, gradeLevel: event.target.value }))}
            className="rounded-2xl border border-[var(--border)] px-4 py-3 outline-none focus:border-[var(--primary)]"
          >
            <option>G9</option>
            <option>G10</option>
            <option>G11</option>
            <option>G12</option>
          </select>
          <select
            value={form.system}
            onChange={(event) => setForm((current) => ({ ...current, system: event.target.value }))}
            className="rounded-2xl border border-[var(--border)] px-4 py-3 outline-none focus:border-[var(--primary)]"
          >
            <option>AP</option>
            <option>AL</option>
            <option>GENERAL</option>
          </select>
          {error ? <div className="text-sm text-[var(--danger)] md:col-span-2">{error}</div> : null}
          <button type="button" onClick={() => void handleSignup()} className="rounded-full bg-[var(--primary)] px-5 py-3 text-sm font-semibold text-white md:col-span-2">
            {submitting ? "Creating account..." : "Create account"}
          </button>
        </form>
        <div className="mt-4 text-sm text-[var(--muted)]">
          Already registered?{" "}
          <Link href="/student/login" className="font-semibold text-[var(--primary)]">
            Log in
          </Link>
        </div>
      </Card>
    </div>
  );
}
