import { expect, test } from "@playwright/test";

const ROUTES = ["/", "/parallel", "/midnight", "/dna", "/postcards", "/archive", "/campus", "/explorer", "/profile", "/settings", "/about", "/demo", "/onboarding", "/connection/demo-mei", "/wrapped"];

test("every route renders without uncaught errors", async ({ page }) => {
  const errors: string[] = [];
  page.on("pageerror", (e) => errors.push(`${page.url()}: ${e.message}`));
  for (const r of ROUTES) {
    await page.goto(r);
    await page.waitForLoadState("networkidle");
  }
  expect(errors).toEqual([]);
});

test("home draws the network and lists listeners accessibly", async ({ page }) => {
  await page.goto("/");
  await expect(page.getByTestId("network-canvas")).toBeVisible();
  const list = page.getByRole("list", { name: "listener network" });
  await expect(list.getByRole("button").first()).toBeAttached();
  const mei = list.getByRole("button", { name: /^mei, 22/ });
  await mei.focus();
  await page.keyboard.press("Enter");
  await expect(page.getByRole("complementary", { name: /about mei/ })).toBeVisible();
  await expect(page.getByText("resonance").first()).toBeVisible();
});

test("a connection explains itself", async ({ page }) => {
  await page.goto("/connection/demo-mei");
  await expect(page.getByRole("heading", { level: 1 })).toContainText("mei");
  await expect(page.getByText(/you both listen to/)).toBeVisible();
  await expect(page.getByRole("heading", { name: "two timelines" })).toBeVisible();
});

test("onboarding enforces the adult gate", async ({ page }) => {
  await page.goto("/onboarding");
  await page.getByLabel("alias", { exact: true }).fill("e2e listener");
  await page.getByRole("button", { name: "next", exact: true }).click();
  await expect(page.getByRole("alert").filter({ hasText: "18+" })).toBeVisible();
});

test("wrapped twin finder shows the demo card, its mutual twin and the board", async ({ page }) => {
  await page.goto("/wrapped");
  await expect(page.getByRole("heading", { name: "find your wrapped twin." })).toBeVisible();
  await expect(page.getByText("this is the demo listener's card.")).toBeVisible();
  await expect(page.getByRole("heading", { name: /you found each other/ })).toBeVisible();
  await expect(page.getByRole("article", { name: /^mei: your cards point at each other/ })).toBeVisible();
  await page.getByRole("searchbox", { name: "search the board" }).fill("tokyo");
  await expect(page.getByRole("heading", { name: /the board · \d+/ })).toBeVisible();
});
