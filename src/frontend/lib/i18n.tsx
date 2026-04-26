"use client";

/**
 * Lightweight i18n scaffold.
 *
 * A deliberate scaffold rather than a full next-intl integration:
 * exposes a ``useT()`` hook, a ``LocaleProvider`` that reads/writes
 * the user's locale from localStorage, and message catalogues as
 * plain TypeScript objects. That keeps us free to either promote to
 * next-intl later, or stay as-is for something self-hosted and
 * offline-friendly.
 *
 * Adding a language: drop a new file under ``lib/i18n/<code>.ts``,
 * register it in ``CATALOGUES`` below, and it shows up in the
 * language switcher automatically.
 */

import {
  createContext,
  useCallback,
  useContext,
  useEffect,
  useMemo,
  useState,
  type ReactNode,
} from "react";

import en from "./i18n/en";
import fa from "./i18n/fa";

export type Locale = "en" | "fa";

export const CATALOGUES: Record<Locale, { name: string; dir: "ltr" | "rtl"; messages: Record<string, string> }> = {
  en: { name: "English", dir: "ltr", messages: en },
  fa: { name: "فارسی", dir: "rtl", messages: fa },
};

type I18nContextValue = {
  locale: Locale;
  setLocale: (l: Locale) => void;
  t: (key: string, vars?: Record<string, string | number>) => string;
};

const I18nContext = createContext<I18nContextValue | null>(null);

const STORAGE_KEY = "kairos.locale";

function readStoredLocale(): Locale {
  if (typeof window === "undefined") return "en";
  const v = window.localStorage.getItem(STORAGE_KEY);
  if (v === "en" || v === "fa") return v;
  return "en";
}

export function LocaleProvider({ children }: { children: ReactNode }) {
  const [locale, setLocaleState] = useState<Locale>("en");

  useEffect(() => {
    setLocaleState(readStoredLocale());
  }, []);

  useEffect(() => {
    if (typeof document === "undefined") return;
    document.documentElement.lang = locale;
    document.documentElement.dir = CATALOGUES[locale].dir;
  }, [locale]);

  const setLocale = useCallback((l: Locale) => {
    setLocaleState(l);
    if (typeof window !== "undefined") {
      window.localStorage.setItem(STORAGE_KEY, l);
    }
  }, []);

  const t = useCallback(
    (key: string, vars?: Record<string, string | number>) => {
      const msg =
        CATALOGUES[locale].messages[key] ??
        CATALOGUES.en.messages[key] ??
        key;
      if (!vars) return msg;
      return Object.entries(vars).reduce(
        (acc, [k, v]) => acc.replaceAll(`{${k}}`, String(v)),
        msg,
      );
    },
    [locale],
  );

  const value = useMemo(() => ({ locale, setLocale, t }), [locale, setLocale, t]);

  return <I18nContext.Provider value={value}>{children}</I18nContext.Provider>;
}

export function useT() {
  const ctx = useContext(I18nContext);
  if (!ctx) {
    // Permissive fallback so components can be rendered in isolation
    // (Storybook, unit tests) without blowing up.
    return {
      locale: "en" as Locale,
      setLocale: () => {},
      t: (k: string) => CATALOGUES.en.messages[k] ?? k,
    };
  }
  return ctx;
}
