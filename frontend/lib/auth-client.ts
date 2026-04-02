interface LoginInput {
  email: string;
  password: string;
  expectedRole?: "student" | "teacher" | "admin";
}

export async function loginWithCredentials(input: LoginInput) {
  const response = await fetch("/api/auth/login", {
    method: "POST",
    headers: {
      "Content-Type": "application/json"
    },
    body: JSON.stringify(input)
  });

  if (!response.ok) {
    const payload = await response.json().catch(() => null);
    return {
      ok: false as const,
      error: payload?.detail ?? payload?.error ?? "Login failed."
    };
  }

  const payload = await response.json().catch(() => null);
  return {
    ok: true as const,
    user: payload?.user ?? null
  };
}

export async function logoutSession() {
  await fetch("/api/auth/logout", {
    method: "POST"
  });
}
