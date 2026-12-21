// ============================================================
// 진짜 브라우저 + 진짜 Pyodide로 input() 바꿔치기를 확인한다 (결정 0020, AI 작성: Claude)
// 가짜 방 테스트(src/runner.test.ts)는 "메시지를 보냈는가"만 본다. 여기서는 Python이 실제로 그 값을 받는지 본다.
// ============================================================
import { test, expect, type Page } from "@playwright/test";

type RunResult = { stdout: string; error: { type: string; message: string; line: number | null } | null };

async function openRunner(page: Page) {
  await page.goto("/");
  await page.evaluate(async () => {
    (window as unknown as { runner: unknown }).runner = await import("/src/runner.ts");
  });
}

function run(page: Page, code: string, inputs?: string[]): Promise<RunResult> {
  return page.evaluate(
    ([c, i]) =>
      (window as unknown as { runner: { run: (c: string, o: object) => Promise<RunResult> } }).runner.run(c as string, { inputs: i }),
    [code, inputs] as const,
  );
}

test.describe("input(): 미리 정한 입력값을 받는다", () => {
  test.setTimeout(120_000); // 첫 실행은 Python을 켜느라 오래 걸릴 수 있다

  test("입력값을 차례로 받고, 터미널에서 친 것처럼 보여 준다", async ({ page }) => {
    await openRunner(page);
    const result = await run(page, 'name = input("이름: ")\nage = int(input("나이: "))\nprint(name, "님은 내년에", age + 1, "살")', ["민혁", "20"]);
    expect(result.error).toBeNull();
    expect(result.stdout).toBe("이름: 민혁\n나이: 20\n민혁 님은 내년에 21 살\n");
  });

  test("실행마다 입력값을 새로 받는다 (앞 실행에서 남은 값이 섞이지 않는다)", async ({ page }) => {
    await openRunner(page);
    expect((await run(page, "print(input())", ["첫째", "남는 값"])).stdout).toBe("첫째\n첫째\n");
    expect((await run(page, "print(input())", ["둘째"])).stdout).toBe("둘째\n둘째\n");
  });

  test("입력값이 없으면 안내하고, 모자라면 EOFError로 몇 번째 줄인지 알려 준다", async ({ page }) => {
    await openRunner(page);
    const none = await run(page, "input()");
    expect(none.error?.message).toContain("미리 정한 입력값이 없어요");
    const short = await run(page, 'a = input()\nb = input()', ["하나"]);
    expect(short.error).toMatchObject({ type: "EOFError", line: 2 });
  });
});
