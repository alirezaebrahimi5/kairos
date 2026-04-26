/**
 * Tiny Tauri-detection helper.
 *
 * The Kairos frontend runs unchanged in a browser and inside the
 * desktop shell; everything that's cosmetically different (window
 * chrome, native dialogs, "Quit" menu item) goes through this module
 * so React components never have to probe for ``window.__TAURI__``
 * directly.
 *
 * Keep this file dependency-free so the browser bundle doesn't pay for
 * Tauri code at runtime — the imports below are dynamic.
 */

export const isDesktop = (): boolean => {
  if (typeof window === "undefined") return false;
  // Tauri 2 injects these two globals before any user code runs.
  // @ts-expect-error — Tauri-only globals.
  return Boolean(window.__TAURI_INTERNALS__ ?? window.__TAURI__);
};

export type DesktopAppInfo = {
  name: string;
  version: string;
  runtime: string;
};

/**
 * Calls the Rust ``app_info`` command when running under Tauri.
 * Returns ``null`` in the browser so web callers can branch cleanly.
 */
export const getDesktopAppInfo = async (): Promise<DesktopAppInfo | null> => {
  if (!isDesktop()) return null;
  try {
    const mod = await import(/* webpackIgnore: true */ "@tauri-apps/api/core");
    return (await mod.invoke("app_info")) as DesktopAppInfo;
  } catch {
    return null;
  }
};

/**
 * Open a native "Save as" dialog and write the given bytes to disk.
 * Falls back to the browser's anchor-download flow in non-desktop mode
 * so callers can use one helper for both environments.
 */
export const saveBlobToDisk = async (
  blob: Blob,
  suggestedFilename: string,
): Promise<{ path: string | null; cancelled: boolean }> => {
  if (!isDesktop()) {
    const url = URL.createObjectURL(blob);
    try {
      const a = document.createElement("a");
      a.href = url;
      a.download = suggestedFilename;
      document.body.appendChild(a);
      a.click();
      a.remove();
    } finally {
      URL.revokeObjectURL(url);
    }
    return { path: null, cancelled: false };
  }

  const dialog = await import(/* webpackIgnore: true */ "@tauri-apps/plugin-dialog");
  // The fs plugin is optional at runtime — if a future build drops it
  // we still hand the chosen path back so callers can fall back to
  // server-side writing.  We use a string-typed dynamic import target
  // so the bundler doesn't fail when the module is intentionally
  // absent.
  const fsModuleName = "@tauri-apps/plugin-fs";
  const fs = await import(/* webpackIgnore: true */ /* @vite-ignore */ fsModuleName).catch(
    () => null,
  );

  const chosen = await dialog.save({
    defaultPath: suggestedFilename,
    filters: [{ name: "Archive", extensions: ["zip"] }],
  });
  if (!chosen) return { path: null, cancelled: true };

  if (fs && typeof (fs as { writeFile?: unknown }).writeFile === "function") {
    const bytes = new Uint8Array(await blob.arrayBuffer());
    await (fs as { writeFile: (p: string, d: Uint8Array) => Promise<void> }).writeFile(
      chosen as string,
      bytes,
    );
    return { path: chosen as string, cancelled: false };
  }

  return { path: chosen as string, cancelled: false };
};
