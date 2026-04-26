"use client";

import { StoreProvider } from "@/lib/store";
import { AuthProvider, useAuth } from "@/lib/auth";
import { LocaleProvider } from "@/lib/i18n";
import { TopBar } from "./TopBar";
import { Chatbot } from "./Chatbot";
import { CommandPalette } from "./CommandPalette";
import { QuickCapture } from "./QuickCapture";
import { ToastProvider } from "./Toaster";

export function Providers({ children }: { children: React.ReactNode }) {
  return (
    <LocaleProvider>
      <ToastProvider>
        <AuthProvider>
          <AuthGate>{children}</AuthGate>
        </AuthProvider>
      </ToastProvider>
    </LocaleProvider>
  );
}

/**
 * Boot the store + chrome only once the auth layer has decided
 * whether a real user is needed. This avoids the store firing a
 * hundred requests against a backend that will immediately 401.
 */
function AuthGate({ children }: { children: React.ReactNode }) {
  const { ready, authRequired, user } = useAuth();
  if (!ready) {
    return null;
  }
  if (authRequired && !user) {
    // AuthProvider will route to /login; but the /login page itself
    // still needs to render, so we pass-through without the store.
    return <>{children}</>;
  }
  return (
    <StoreProvider>
      <TopBar />
      <div style={{ minHeight: "calc(100vh - 53px)" }}>{children}</div>
      <CommandPalette />
      <QuickCapture />
      <Chatbot />
    </StoreProvider>
  );
}
