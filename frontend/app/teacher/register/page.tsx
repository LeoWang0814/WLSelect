"use client";

import Link from "next/link";
import { useEffect, useState } from "react";
import { useRouter } from "next/navigation";

import { Card } from "@/components/card";
import { CourseMultiSelect } from "@/components/course-multi-select";
import { useIdentity } from "@/components/identity-provider";
import { useLocale } from "@/components/locale-provider";
import { loginWithCredentials } from "@/lib/auth-client";

interface CourseItem {
  id: string;
  name: string;
  code: string;
  subject: string;
}

export default function TeacherRegisterPage() {
  const { locale } = useLocale();
  const { selectTeacher } = useIdentity();
  const router = useRouter();
  const [courses, setCourses] = useState<CourseItem[]>([]);
  const [loadingCourses, setLoadingCourses] = useState(true);
  const [submitting, setSubmitting] = useState(false);
  const [requestingCourse, setRequestingCourse] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [requestMessage, setRequestMessage] = useState<string | null>(null);
  const [form, setForm] = useState({
    name: "",
    email: "",
    password: "",
    confirmPassword: "",
    department: "",
    subjectArea: "",
    shortBio: "",
    teachingStyle: "",
    courseIds: [] as string[],
    requestName: "",
    requestSubject: "",
    requestGradeLevels: ["G11", "G12"] as string[]
  });

  useEffect(() => {
    selectTeacher();
  }, [selectTeacher]);

  useEffect(() => {
    let cancelled = false;

    async function loadCourses() {
      const response = await fetch("/api/courses");
      const payload = await response.json().catch(() => null);
      if (!cancelled) {
        setCourses(payload?.items ?? []);
        setLoadingCourses(false);
      }
    }

    void loadCourses();

    return () => {
      cancelled = true;
    };
  }, []);

  async function registerTeacher() {
    if (form.password !== form.confirmPassword) {
      setError("Passwords do not match.");
      return;
    }

    if (form.courseIds.length === 0) {
      setError("Please select at least one official course.");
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
        role: "teacher",
        name: form.name,
        language: locale,
        department: form.department,
        subjectArea: form.subjectArea,
        shortBio: form.shortBio,
        teachingStyle: form.teachingStyle,
        courseIds: form.courseIds
      })
    });

    if (!response.ok) {
      const payload = await response.json().catch(() => null);
      setSubmitting(false);
      setError(payload?.error ?? payload?.detail ?? "Teacher registration failed.");
      return;
    }

    await loginWithCredentials({
      email: form.email,
      password: form.password,
      expectedRole: "teacher"
    });

    selectTeacher();
    setSubmitting(false);
    router.push("/teacher/dashboard");
    router.refresh();
  }

  async function submitCourseRequest() {
    if (!form.requestName.trim() || !form.requestSubject.trim()) {
      setRequestMessage("Please provide the requested course name and subject.");
      return;
    }

    setRequestingCourse(true);
    setRequestMessage(null);

    const response = await fetch("/api/course-requests", {
      method: "POST",
      headers: {
        "Content-Type": "application/json"
      },
      body: JSON.stringify({
        requesterName: form.name || undefined,
        requesterEmail: form.email || undefined,
        name: form.requestName,
        subject: form.requestSubject,
        gradeLevels: form.requestGradeLevels
      })
    });

    const payload = await response.json().catch(() => null);
    setRequestingCourse(false);

    if (!response.ok) {
      setRequestMessage(payload?.error ?? payload?.detail ?? "Unable to submit course request.");
      return;
    }

    setRequestMessage("Course request submitted. You can track it later from the teacher dashboard.");
    setForm((current) => ({ ...current, requestName: "", requestSubject: "" }));
  }

  return (
    <div className="mx-auto max-w-4xl py-8">
      <Card>
        <h1 className="text-3xl font-semibold tracking-tight">Teacher registration</h1>
        <p className="mt-2 text-sm leading-6 text-[var(--muted)]">
          Teachers register with email and choose taught courses from the official list.
        </p>

        <div className="mt-6 grid gap-4 md:grid-cols-2">
          <input value={form.name} onChange={(event) => setForm((current) => ({ ...current, name: event.target.value }))} placeholder="Name" className="rounded-2xl border border-[var(--border)] px-4 py-3 outline-none focus:border-[var(--primary)]" />
          <input type="email" value={form.email} onChange={(event) => setForm((current) => ({ ...current, email: event.target.value }))} placeholder="Email" className="rounded-2xl border border-[var(--border)] px-4 py-3 outline-none focus:border-[var(--primary)]" />
          <input type="password" value={form.password} onChange={(event) => setForm((current) => ({ ...current, password: event.target.value }))} placeholder="Password" className="rounded-2xl border border-[var(--border)] px-4 py-3 outline-none focus:border-[var(--primary)]" />
          <input type="password" value={form.confirmPassword} onChange={(event) => setForm((current) => ({ ...current, confirmPassword: event.target.value }))} placeholder="Confirm password" className="rounded-2xl border border-[var(--border)] px-4 py-3 outline-none focus:border-[var(--primary)]" />
          <input value={form.department} onChange={(event) => setForm((current) => ({ ...current, department: event.target.value }))} placeholder="Department" className="rounded-2xl border border-[var(--border)] px-4 py-3 outline-none focus:border-[var(--primary)]" />
          <input value={form.subjectArea} onChange={(event) => setForm((current) => ({ ...current, subjectArea: event.target.value }))} placeholder="Subject area" className="rounded-2xl border border-[var(--border)] px-4 py-3 outline-none focus:border-[var(--primary)]" />
          <textarea value={form.shortBio} onChange={(event) => setForm((current) => ({ ...current, shortBio: event.target.value }))} rows={3} placeholder="Short bio" className="rounded-3xl border border-[var(--border)] px-4 py-3 outline-none focus:border-[var(--primary)] md:col-span-2" />
          <textarea value={form.teachingStyle} onChange={(event) => setForm((current) => ({ ...current, teachingStyle: event.target.value }))} rows={3} placeholder="Teaching style" className="rounded-3xl border border-[var(--border)] px-4 py-3 outline-none focus:border-[var(--primary)] md:col-span-2" />
        </div>

        <div className="mt-8">
          <div className="text-lg font-semibold">Choose taught courses</div>
          <div className="mt-4">
            {loadingCourses ? (
              <div className="rounded-2xl border border-[var(--border)] px-4 py-6 text-sm text-[var(--muted)]">Loading course list...</div>
            ) : (
              <CourseMultiSelect items={courses} value={form.courseIds} onChange={(next) => setForm((current) => ({ ...current, courseIds: next }))} />
            )}
          </div>
        </div>

        <div className="mt-8 rounded-[28px] border border-[var(--border)] bg-[var(--surface-alt)] p-5">
          <div className="text-lg font-semibold">Course missing from the list?</div>
          <div className="mt-4 grid gap-4 md:grid-cols-2">
            <input value={form.requestName} onChange={(event) => setForm((current) => ({ ...current, requestName: event.target.value }))} placeholder="Requested course name" className="rounded-2xl border border-[var(--border)] bg-white px-4 py-3 outline-none focus:border-[var(--primary)]" />
            <input value={form.requestSubject} onChange={(event) => setForm((current) => ({ ...current, requestSubject: event.target.value }))} placeholder="Subject" className="rounded-2xl border border-[var(--border)] bg-white px-4 py-3 outline-none focus:border-[var(--primary)]" />
          </div>
          {requestMessage ? <div className="mt-3 text-sm text-[var(--muted)]">{requestMessage}</div> : null}
          <div className="mt-4">
            <button type="button" onClick={() => void submitCourseRequest()} className="rounded-full border border-[var(--border)] bg-white px-4 py-2 text-sm font-semibold">
              {requestingCourse ? "Submitting..." : "Submit course request"}
            </button>
          </div>
        </div>

        {error ? <div className="mt-5 text-sm text-[var(--danger)]">{error}</div> : null}
        <div className="mt-6 flex flex-wrap gap-3">
          <button type="button" onClick={() => void registerTeacher()} className="rounded-full bg-[var(--primary)] px-5 py-3 text-sm font-semibold text-white">
            {submitting ? "Creating account..." : "Create teacher account"}
          </button>
          <Link href="/teacher/login" className="rounded-full border border-[var(--border)] px-5 py-3 text-sm font-semibold">
            Already registered? Log in
          </Link>
        </div>
      </Card>
    </div>
  );
}
