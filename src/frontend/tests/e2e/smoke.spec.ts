import { test, expect } from "@playwright/test";

/**
 * The one test that catches ~90% of "did the app ship broken?" regressions:
 *
 *   1. Boot — the home page renders something recognisable.
 *   2. Backend health is reachable.
 *   3. Navigate to Notes.
 *   4. Create a note, give it a unique title.
 *   5. Reload the page; the note still appears.
 *
 * If any of these fails the build is not safe to ship.  Prerequisites:
 * the backend is running on :8000 with the default config (auth off or
 * a pre-existing logged-in session) and the frontend on :3000.
 *
 * Run directly with:  `npm run test:e2e`      (from repo root)
 *                or   `npm --prefix src/frontend run test:e2e`
 */

test.describe("smoke", () => {
  test("backend /api/v1/health responds", async ({ request }) => {
    const base = process.env.E2E_API_BASE_URL ?? "http://127.0.0.1:8000";
    const res = await request.get(`${base}/api/v1/health`);
    expect(res.status(), "backend health should be 200").toBe(200);
    const body = await res.json();
    expect(body).toMatchObject({ status: "ok" });
  });

  test("boot, create a note, reload, see it", async ({ page }) => {
    const title = `Smoke ${Date.now()}`;

    await page.goto("/");
    await expect(page).toHaveTitle(/Kairos/i);

    await page.goto("/notes");
    await expect(page.locator("body")).toContainText(/notes/i);

    const newButton = page
      .getByRole("button", { name: /new note|add note|\+/i })
      .first();
    await newButton.click();

    // Prefer the explicit title input so a future redesign of the note
    // editor doesn't silently break the smoke test.  Fall back to the
    // generic keyboard route when the placeholder changes.
    const titleInput = page.locator('input[placeholder="Title" i]').first();
    if (await titleInput.count()) {
      await titleInput.fill(title);
      await titleInput.press("Tab");
    } else {
      await page.keyboard.type(title);
      await page.keyboard.press("Tab");
    }

    await expect(page.locator("body")).toContainText(title);

    await page.reload();
    await expect(page.locator("body")).toContainText(title);
  });
});
