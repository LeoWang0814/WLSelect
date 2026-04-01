"use client";

import { type ReactNode } from "react";

import { IdentityGate } from "@/components/identity-gate";
import { IdentityProvider } from "@/components/identity-provider";
import { LocaleProvider } from "@/components/locale-provider";
import { RightRail } from "@/components/right-rail";
import { Sidebar } from "@/components/sidebar";
import { Topbar } from "@/components/topbar";
import { ViewerProvider } from "@/components/viewer-provider";
import { useApiData } from "@/hooks/use-api-data";
import { AppUser, Course, NotificationItem, TeacherProfile } from "@/lib/types";

export function AppShell({
  children,
  initialLocale,
  viewer,
  teachers,
  courses,
  notifications,
  unreadNotifications
}: {
  children: ReactNode;
  initialLocale: "en" | "zh";
  viewer: AppUser | null;
  teachers: TeacherProfile[];
  courses: Course[];
  notifications: NotificationItem[];
  unreadNotifications: number;
}) {
  const { data } = useApiData<{
    currentUser: AppUser | null;
    teachers: TeacherProfile[];
    courses: Course[];
    notifications: NotificationItem[];
  }>("/api/bootstrap");

  const resolvedViewer = data?.currentUser ?? viewer;
  const resolvedTeachers = (data?.teachers ?? teachers).slice(0, 2);
  const resolvedCourses = (data?.courses ?? courses).slice(0, 3);
  const resolvedNotifications = data?.notifications ?? notifications;
  const resolvedUnreadNotifications = data
    ? resolvedNotifications.filter((notification) => !notification.read).length
    : unreadNotifications;
  const resolvedLocale = resolvedViewer?.language ?? initialLocale;

  return (
    <ViewerProvider viewer={resolvedViewer}>
      <IdentityProvider viewer={resolvedViewer}>
        <LocaleProvider key={`${resolvedViewer?.id ?? "guest"}-${resolvedLocale}`} initialLocale={resolvedLocale} persistToAccount={Boolean(resolvedViewer)}>
          <IdentityGate viewer={resolvedViewer}>
            <Topbar user={resolvedViewer} unreadNotifications={resolvedUnreadNotifications} />
            <div className="mx-auto grid max-w-[1480px] gap-6 px-4 pb-8 xl:grid-cols-[280px_minmax(0,1fr)] 2xl:grid-cols-[280px_minmax(0,1fr)_320px] lg:px-6">
              <Sidebar viewer={resolvedViewer} />
              <main className="min-w-0">{children}</main>
              <RightRail teachers={resolvedTeachers} courses={resolvedCourses} notifications={resolvedNotifications} user={resolvedViewer} />
            </div>
          </IdentityGate>
        </LocaleProvider>
      </IdentityProvider>
    </ViewerProvider>
  );
}
