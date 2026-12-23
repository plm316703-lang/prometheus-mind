// 실제 브라우저 두 탭에서 확인한다. 모든 API는 가짜 응답만 사용한다.
import { expect, test } from "@playwright/test";
import { randomUUID } from "node:crypto";
import sample from "../../cases/review-today.json" with { type: "json" };

test("다른 탭에서 로그아웃하고 B로 로그인하면 A의 설명이 남지 않는다", async ({ context, page }) => {
  const a = { id: "a", email: "a@example.org" };
  const b = { id: "b", email: "b@example.org" };
  let user: typeof a | null = a;
  await context.route("**/api/**", async route => {
    const path = new URL(route.request().url()).pathname;
    if (path === "/api/auth/logout") {
      user = null;
      return route.fulfill({ status: 204 });
    }
    if (path === "/api/auth/login") {
      user = b;
      return route.fulfill({ json: b });
    }
    if (path === "/api/auth/me") return route.fulfill({ status: user ? 200 : 401, json: user ?? {} });
    if (path === "/api/cases/review-today") return route.fulfill({ json: sample });
    return route.fulfill({ status: 404, json: {} });
  });
  await page.goto("/study");
  const input = page.getByLabel(/내 설명/).first();
  const marker = randomUUID();
  await input.fill(marker);
  const other = await context.newPage();
  await other.goto("/learn");
  await other.getByRole("button", { name: "내 계정" }).click();
  await other.getByRole("button", { name: "로그아웃" }).click();
  await expect(page.locator("textarea")).toHaveCount(0);
  await other.locator("button.account").click();
  await other.locator("input[name=email]").fill(b.email);
  await other.locator("input[name=password]").fill(randomUUID());
  await other.locator('dialog button[type="submit"]').click();
  await expect(other.getByRole("button", { name: "내 계정" })).toBeVisible();
  await page.bringToFront();
  await expect(input).toHaveValue("");
  await expect(page.getByRole("button", { name: "내 계정" })).toHaveText("B");
  const stored = await page.evaluate(() => JSON.stringify([localStorage, sessionStorage, history.state]));
  expect(stored).not.toContain(marker);
});
