"use client";

import { useEffect, useState } from "react";
import { useRouter } from "next/navigation";
import { isAuthenticated } from "@/lib/auth";
import { Sidebar } from "@/components/layout/Sidebar";

export default function DashboardLayout({
  children,
}: {
  children: React.ReactNode;
}) {
  const router = useRouter();
  const [authorized, setAuthorized] = useState<boolean | null>(null);

  useEffect(() => {
    const hasSession = isAuthenticated();
    if (!hasSession) {
      router.replace("/login");
    }
    const update = window.setTimeout(() => setAuthorized(hasSession), 0);
    return () => window.clearTimeout(update);
  }, [router]);

  if (authorized !== true) {
    return (
      <div className="flex min-h-screen items-center justify-center bg-[hsl(222_25%_8%)]" role="status">
        <div className="h-8 w-8 animate-spin rounded-full border-2 border-[hsl(238_66%_58%)] border-t-transparent" />
        <span className="sr-only">Checking your session</span>
      </div>
    );
  }

  return (
    <div className="flex h-screen bg-[hsl(222_25%_8%)] overflow-hidden">
      <Sidebar />
      <main className="min-w-0 flex-1 overflow-hidden">{children}</main>
    </div>
  );
}
