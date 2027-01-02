import AxeBuilder from "@axe-core/playwright";
import { expect, type Page, test } from "@playwright/test";
import { cli } from "./env";

const PASSWORD = "korrekt-pferd-batterie";

async function signUp(page: Page, link: string, name: string) {
  await page.goto(link);
  await page.getByLabel("Dein Name").fill(name);
  await page.getByLabel("Benutzername").fill(name.toLowerCase());
  await page.getByLabel("Passwort", { exact: true }).fill(PASSWORD);
  await page.getByRole("button", { name: "Konto anlegen" }).click();
  await expect(page.getByRole("heading", { name: "Übersicht" })).toBeVisible();
}

async function signIn(page: Page, name: string) {
  await page.getByLabel("Benutzername").fill(name);
  await page.getByLabel("Passwort", { exact: true }).fill(PASSWORD);
  await page.getByRole("button", { name: "Anmelden", exact: true }).click();
}

test.describe.configure({ mode: "serial" });

test("first account, sign out, sign in and return to the page", async ({ page }) => {
  await page.goto("/");
  await page.getByLabel("Dein Name").fill("Anna");
  await page.getByLabel("Benutzername").fill("anna");
  await page.getByLabel("Passwort", { exact: true }).fill(PASSWORD);
  await page.getByRole("button", { name: "Konto anlegen" }).click();
  await expect(page.getByRole("heading", { name: "Übersicht" })).toBeVisible();
  await page.goto("/profil");
  await page.getByRole("button", { name: "Abmelden", exact: true }).click();
  await expect(page.getByRole("button", { name: "Anmelden", exact: true })).toBeVisible();
  await page.goto("/daten");
  await expect(page).toHaveURL(/anmelden\?weiter=%2Fdaten/);
  await signIn(page, "anna");
  await expect(page.getByRole("heading", { name: "Daten" })).toBeVisible();
});

test("passkey: add and sign in with it", async ({ page }) => {
  const session = await page.context().newCDPSession(page);
  await session.send("WebAuthn.enable");
  await session.send("WebAuthn.addVirtualAuthenticator", {
    options: {
      protocol: "ctap2",
      transport: "internal",
      hasResidentKey: true,
      hasUserVerification: true,
      isUserVerified: true,
      automaticPresenceSimulation: true,
    },
  });
  await page.goto("/anmelden?weiter=/profil");
  await signIn(page, "anna");
  await page.getByLabel("Name für den Passkey").fill("Testgerät");
  await page.getByLabel("Passwort zur Bestätigung").fill(PASSWORD);
  await page.getByRole("button", { name: "Passkey hinzufügen" }).click();
  await expect(page.getByRole("button", { name: "Testgerät entfernen" })).toBeVisible();
  await page.getByRole("button", { name: "Abmelden", exact: true }).click();
  await page.getByRole("button", { name: "Mit Passkey anmelden" }).click();
  await expect(page.getByRole("heading", { name: "Übersicht" })).toBeVisible();
});

test("admin invites, the new person imports a file and has no user page", async ({
  page,
  browser,
}) => {
  await page.goto("/anmelden?weiter=/nutzer");
  await signIn(page, "anna");
  await page.getByLabel("Für wen?").fill("Ben");
  await page.getByRole("button", { name: "Einladungslink erstellen" }).click();
  const link = await page.getByRole("textbox", { name: "Einmal-Link" }).inputValue();
  expect(link).toContain("/einladung#");

  const ben = await (await browser.newContext()).newPage();
  await signUp(ben, link, "Ben");
  await expect(ben.getByText("Noch keine Daten")).toBeVisible();
  await ben.goto("/nutzer");
  await expect(ben.getByText("Nur für Admins")).toBeVisible();

  await ben.goto("/daten");
  const today = new Date().toLocaleDateString("sv-SE", { timeZone: "Europe/Berlin" });
  await ben.getByLabel("Exportdatei").setInputFiles({
    name: "werte.csv",
    mimeType: "text/csv",
    buffer: Buffer.from(`metric,start,value\nbody_mass,${today}T00:01:00,81.4\n`),
  });
  await expect(ben.getByText("1 neue Werte")).toBeVisible({ timeout: 20_000 });
  await ben.goto("/");
  await expect(ben.getByText("81,4 kg")).toBeVisible();

  await ben.goto("/messwerte/body_mass");
  await ben.getByRole("button", { name: "Wert eintragen" }).click();
  await ben.getByLabel("Wert in kg").fill("80,2");
  await ben.getByRole("button", { name: "Speichern" }).click();
  await expect(ben.getByText("80,2 kg").first()).toBeVisible();
  await ben.getByRole("button", { name: "Eintrag löschen" }).click();
  await expect(ben.getByRole("button", { name: "Eintrag löschen" })).toHaveCount(0);
});

test("connect apps: QR code for Android and the FreeReps consent page", async ({ page }) => {
  await page.goto("/anmelden?weiter=/daten");
  await signIn(page, "anna");
  await page.getByRole("button", { name: "Android koppeln" }).click();
  await page.getByLabel("Dein Passwort zur Bestätigung").fill(PASSWORD);
  await page.getByRole("button", { name: "Code anzeigen" }).click();
  await expect(page.getByRole("img", { name: "QR-Code zum Koppeln" })).toBeVisible();
  await expect(page.getByLabel("Code", { exact: true })).toHaveValue(/^hcp_[0-9a-f]{32}$/);

  const query = new URLSearchParams({
    code_challenge: "a".repeat(43),
    code_challenge_method: "S256",
    state: "s1",
    device_name: "iPhone von Anna",
  });
  await page.goto(`/app-login/authorize?${query}`);
  await expect(page.getByText("iPhone von Anna")).toBeVisible();
  await expect(page.getByRole("button", { name: "Erlauben" })).toBeVisible();
  await page.goto("/app-login/authorize?state=s1");
  await expect(page.getByText("Diese Anfrage ist unvollständig")).toBeVisible();
  await expect(page.getByRole("button", { name: "Erlauben" })).toHaveCount(0);
});

const PAGES = [
  ["uebersicht", "/"],
  ["entdecken", "/entdecken"],
  ["schritte", "/messwerte/steps"],
  ["schritte-tag", "/messwerte/steps?zeitraum=day"],
  ["puls", "/messwerte/heart_rate?zeitraum=month"],
  ["schlaf", "/messwerte/sleep?zeitraum=week"],
  ["nacht", "/messwerte/sleep?zeitraum=day"],
  ["gewicht", "/messwerte/body_mass?zeitraum=half_year"],
  ["blutdruck", "/messwerte/blood_pressure?zeitraum=year"],
  ["ringe", "/messwerte/activity_rings"],
  ["trainings", "/trainings"],
  ["daten", "/daten"],
  ["profil", "/profil"],
  ["nutzer", "/nutzer"],
] as const;

for (const width of [390, 1280]) {
  for (const scheme of ["light", "dark"] as const) {
    test(`all pages at ${width}px, ${scheme}`, async ({ browser }, info) => {
      test.setTimeout(150_000);
      const context = await browser.newContext({
        viewport: { width, height: 844 },
        colorScheme: scheme,
      });
      const page = await context.newPage();
      const problems: string[] = [];
      page.on("pageerror", (error) => problems.push(error.message));
      page.on("console", (message) => {
        // Der 401 vor der Anmeldung ist erwartet.
        if (message.type() === "error" && !message.text().includes("401")) {
          problems.push(message.text());
        }
      });
      await page.goto("/anmelden");
      await signIn(page, "anna");
      await expect(page.getByRole("heading", { name: "Übersicht" })).toBeVisible();
      if (await page.getByText("Noch keine Daten").isVisible()) cli("demo", "anna");

      const check = async (name: string) => {
        await page.waitForLoadState("networkidle");
        await expect(page.locator("[aria-busy]")).toHaveCount(0);
        const overflow = await page.evaluate(
          () => document.documentElement.scrollWidth - window.innerWidth,
        );
        expect.soft(overflow, `${name} scrollt waagerecht`).toBeLessThanOrEqual(0);
        const axe = await new AxeBuilder({ page }).analyze();
        expect
          .soft(
            axe.violations.map((v) => `${v.id}: ${v.nodes[0]?.html.slice(0, 120)}`),
            name,
          )
          .toEqual([]);
        await page.screenshot({
          path: info.outputPath(`${name}.png`),
          fullPage: true,
        });
      };

      for (const [name, path] of PAGES) {
        await page.goto(path);
        await expect(page.locator("h1")).toBeVisible();
        await check(name);
      }
      await page.goto("/trainings");
      await page.locator("main a[href^='/trainings/']").first().click();
      await expect(page.getByText("Pulsverlauf")).toBeVisible();
      await check("training");
      expect(problems).toEqual([]);
      await context.close();
    });
  }
}
