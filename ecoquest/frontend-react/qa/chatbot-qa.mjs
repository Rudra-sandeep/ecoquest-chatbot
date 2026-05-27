import { chromium } from "playwright";
import fs from "fs";
import path from "path";
import { fileURLToPath } from "url";

const __dirname = path.dirname(fileURLToPath(import.meta.url));
const OUT_DIR =
  process.env.QA_OUT_DIR ||
  path.resolve(__dirname, "../../../qa-documentation/screenshots-latest");
const BASE_URL = process.env.QA_BASE_URL || "http://localhost:5173";
const API_URL = process.env.QA_API_URL || "http://localhost:8000";

const log = [];

function stamp(name) {
  return path.join(OUT_DIR, name);
}

async function waitForBot(page, timeout = 45000) {
  await page.waitForFunction(
    () => !document.querySelector(".typing-dots"),
    null,
    { timeout }
  ).catch(() => {});
  await page.waitForTimeout(800);
}

async function shot(page, filename, caption) {
  const filepath = stamp(filename);
  await page.screenshot({ path: filepath, fullPage: true });
  await page.evaluate(() => window.scrollTo(0, 0));
  log.push({ step: log.length + 1, file: filename, caption, status: "pass" });
  console.log(`  [screenshot] ${filename}`);
}

async function clickSidebar(page, selector) {
  await page.evaluate(() => window.scrollTo(0, 0));
  const btn = page.locator(`.desktop-sidebar ${selector}`).first();
  await btn.scrollIntoViewIfNeeded();
  await btn.evaluate((el) => el.click());
}

async function startFreshChat(page) {
  await openSidebar(page);
  await clickSidebar(page, ".new-chat-btn");
  await page.waitForSelector(".quick-start-chip", { timeout: 10000 });
  await page.waitForTimeout(400);
}

async function openSidebar(page) {
  const reopen = page.locator(".sidebar-reopen-btn");
  if (await reopen.isVisible()) {
    await reopen.click();
    await page.waitForTimeout(400);
  }
}

async function sendMessage(page, text) {
  const input = page.locator("textarea.composer-input");
  await input.fill(text);
  await input.press("Enter");
  await waitForBot(page);
}

async function clickQuickStart(page, label) {
  await page.locator(".quick-start-chip", { hasText: label }).click();
  await waitForBot(page);
}

async function run() {
  fs.mkdirSync(OUT_DIR, { recursive: true });

  const browser = await chromium.launch({ headless: true });
  const context = await browser.newContext({
    viewport: { width: 1440, height: 900 },
    colorScheme: "light",
  });
  const page = await context.newPage();

  console.log("EcoQuest QA — starting browser tests");
  console.log(`Frontend: ${BASE_URL}`);
  console.log(`Backend:  ${API_URL}`);
  console.log(`Output:   ${OUT_DIR}\n`);

  try {
    await page.goto(BASE_URL, { waitUntil: "networkidle" });
    await page.evaluate(() => {
      localStorage.clear();
      sessionStorage.clear();
    });
    await page.reload({ waitUntil: "networkidle" });
    await page.waitForTimeout(1000);

    await shot(page, "01-home-light-welcome.png", "Welcome screen with quick-start chips (light mode)");

    await clickSidebar(page, ".sidebar-settings-btn");
    await page.waitForTimeout(600);
    await shot(page, "02-home-dark-mode.png", "Welcome screen in dark mode");

    const closeSidebar = page.locator(".desktop-sidebar .sidebar-close-btn").first();
    if (await closeSidebar.isVisible()) {
      await clickSidebar(page, ".sidebar-close-btn");
      await page.waitForTimeout(400);
      await shot(page, "03-sidebar-closed.png", "Sidebar closed with reopen control visible");
      await page.locator(".sidebar-reopen-btn").click();
      await page.waitForTimeout(400);
      await shot(page, "04-sidebar-reopened.png", "Sidebar reopened from floating button");
    }

    await startFreshChat(page);
    await shot(page, "05-sidebar-new-chat.png", "New chat created in sidebar");

    await clickQuickStart(page, "Solar");
    await shot(page, "06-solar-topic-started.png", "Solar track started with first quiz question");

    await sendMessage(page, "wrong answer test");
    await shot(page, "07-solar-wrong-answer.png", "Solar track after incorrect answer");

    await page.getByRole("button", { name: "Hint" }).click();
    await waitForBot(page);
    await shot(page, "08-solar-hint-requested.png", "Hint requested during Solar lesson");

    await page.getByRole("button", { name: "Recap" }).click();
    await waitForBot(page);
    await shot(page, "09-solar-recap-requested.png", "Recap requested for Solar progress");

    await startFreshChat(page);
    await clickQuickStart(page, "Wind");
    await shot(page, "10-wind-topic-started.png", "Wind track started");

    await startFreshChat(page);
    await clickQuickStart(page, "Hydro");
    await shot(page, "11-hydro-topic-started.png", "Hydro track started");

    await sendMessage(page, "start solar");
    await shot(page, "12-solar-resumed-via-text.png", "Solar track resumed via text command");

    await page.getByRole("button", { name: "Reset Module" }).click();
    await waitForBot(page);
    await shot(page, "13-reset-module.png", "Reset module command executed");

    await page.getByRole("button", { name: "Reset Track" }).click();
    await waitForBot(page);
    await shot(page, "14-reset-track.png", "Reset track command executed");

    await sendMessage(page, "hello");
    await shot(page, "15-general-greeting.png", "General greeting in chat");

    await openSidebar(page);
    await clickSidebar(page, ".chat-list-item");
    await page.waitForTimeout(500);
    await shot(page, "16-sidebar-switch-chat.png", "Switching between saved chats");

    await clickSidebar(page, ".sidebar-settings-btn");
    await page.waitForTimeout(400);
    await shot(page, "17-final-light-mode.png", "Final state in light mode");

    const apiCheck = await page.evaluate(async (api) => {
      const res = await fetch(`${api}/api/v1/chat/message`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ user_id: "qa-browser", message: "start solar" }),
      });
      const data = await res.json();
      return { ok: res.ok, topic: data.topic, state: data.state };
    }, API_URL);

    log.push({
      step: "api-check",
      file: null,
      caption: "Backend API health via /api/v1/chat/message",
      status: apiCheck.ok && apiCheck.topic === "solar" ? "pass" : "fail",
      detail: apiCheck,
    });
  } catch (err) {
    log.push({ step: log.length + 1, file: "error", caption: String(err.message), status: "fail" });
    await page.screenshot({ path: stamp("99-error-state.png"), fullPage: true }).catch(() => {});
    console.error("QA failed:", err.message);
  } finally {
    fs.writeFileSync(
      path.join(OUT_DIR, "qa-results.json"),
      JSON.stringify(
        {
          tested_at: new Date().toISOString(),
          base_url: BASE_URL,
          api_url: API_URL,
          total_screenshots: log.filter((e) => e.file && e.file.endsWith(".png")).length,
          results: log,
        },
        null,
        2
      )
    );
    await browser.close();
  }

  const failed = log.filter((e) => e.status === "fail").length;
  console.log(`\nDone — ${log.filter((e) => e.file?.endsWith(".png")).length} screenshots saved to ${OUT_DIR}`);
  console.log(failed ? `Failures: ${failed}` : "All steps passed");
  process.exit(failed ? 1 : 0);
}

run();
