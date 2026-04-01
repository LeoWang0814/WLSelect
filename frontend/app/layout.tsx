import type { Metadata } from "next";
import type { ReactNode } from "react";

import "@/app/globals.css";
import { AppShell } from "@/components/app-shell";
import { defaultLocale } from "@/lib/i18n";

export const metadata: Metadata = {
  title: "WLSelect",
  description: "School community platform for exploring teachers and courses."
};

export default function RootLayout({
  children
}: Readonly<{
  children: ReactNode;
}>) {
  return (
    <html lang="en">
      <body>
        <AppShell
          initialLocale={defaultLocale}
          viewer={null}
          teachers={[]}
          courses={[]}
          notifications={[]}
          unreadNotifications={0}
        >
          {children}
        </AppShell>
      </body>
    </html>
  );
}
