// 내 계정 화면 테스트: 로그인 확인, 프로필 표시, 기기 로그아웃 (AI 작성: Claude)
import { afterEach, describe, expect, it, vi } from "vitest";
import { fireEvent, screen, waitFor, within } from "@testing-library/react";
import { App } from "../App";
import { mockApi, renderAt } from "../test/helpers";
import { deviceName } from "./device";

const CHROME = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/143.0.0.0 Safari/537.36";
const IPHONE = "Mozilla/5.0 (iPhone; CPU iPhone OS 19_0 like Mac OS X) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/19.0 Mobile/15E148 Safari/604.1";
const ME = { email: "learner@example.com", display_name: null };
const HERE = { id: "a", user_agent: CHROME, created_at: "2026-12-20T01:00:00+00:00", last_seen_at: "2026-12-22T01:00:00+00:00", current: true };
const PHONE = { ...HERE, id: "b", user_agent: IPHONE, last_seen_at: null, current: false };

function open(routes: Record<string, [number, unknown]>) {
  const fetchMock = mockApi({ "/api/auth/me": [200, ME], "/api/auth/sessions": [200, [HERE, PHONE]], ...routes });
  renderAt("/account", <App />);
  return fetchMock;
}

describe("내 계정 화면", () => {
  it("로그인하지 않았으면 안내만 보여 주고 기기 목록을 부르지 않는다", async () => {
    const fetchMock = open({ "/api/auth/me": [401, { detail: "로그인이 필요합니다." }] });
    expect(await screen.findByText(/로그인이 필요합니다/)).toBeTruthy();
    expect(fetchMock.mock.calls.map(([url]) => url)).not.toContain("/api/auth/sessions");
  });

  it("닉네임이 없으면 '닉네임 없음', 인증 여부를 모르면 아무 배지도 붙이지 않는다", async () => {
    open({});
    const profile = within(await screen.findByRole("region", { name: "프로필" }));
    expect(profile.getByText("닉네임 없음")).toBeTruthy();
    expect(profile.queryByText(/인증/)).toBeNull();
  });

  it.each([[true, "인증됨"], [false, "미인증"]])("email_verified가 %s이면 '%s'으로 표시한다", async (email_verified, label) => {
    open({ "/api/auth/me": [200, { ...ME, email_verified }] });
    expect(await screen.findByText(label)).toBeTruthy();
  });

  it("이 기기에는 로그아웃 버튼이 없고, 다른 기기는 로그아웃하면 목록에서 빠진다", async () => {
    const fetchMock = open({ "/api/auth/sessions/b": [200, null] });
    expect(await screen.findByText("이 기기")).toBeTruthy();
    expect(screen.queryByRole("button", { name: "Windows · Chrome 로그아웃" })).toBeNull();
    fireEvent.click(screen.getByRole("button", { name: "iPhone · Safari 로그아웃" }));
    expect(await screen.findByText("iPhone · Safari 기기를 로그아웃했습니다.")).toBeTruthy();
    expect(fetchMock.mock.calls.at(-1)![1]?.method).toBe("DELETE");
    expect(screen.queryByText("iPhone · Safari")).toBeNull();
    expect(screen.getByText("Windows · Chrome")).toBeTruthy();
  });

  it("이미 로그아웃된 기기(404)는 성공으로, 서버 오류(500)는 기기를 남기고 문장만 보여 준다", async () => {
    open({ "/api/auth/sessions/b": [500, { detail: "잠시 뒤 다시 시도하세요." }] });
    fireEvent.click(await screen.findByRole("button", { name: "iPhone · Safari 로그아웃" }));
    expect((await screen.findByRole("alert")).textContent).toBe("잠시 뒤 다시 시도하세요.");
    expect(screen.getByText("iPhone · Safari")).toBeTruthy();
    mockApi({ "/api/auth/sessions/b": [404, { detail: "그런 로그인 기기가 없습니다." }] });
    fireEvent.click(screen.getByRole("button", { name: "iPhone · Safari 로그아웃" }));
    await waitFor(() => expect(screen.queryByText("iPhone · Safari")).toBeNull());
    expect(screen.queryByRole("alert")).toBeNull();
  });

  it("모든 기기에서 로그아웃하면 처리하는 동안 버튼을 막고, 끝나면 로그인 안내로 바뀐다", async () => {
    open({});
    const button = await screen.findByRole<HTMLButtonElement>("button", { name: "모든 기기에서 로그아웃" });
    fireEvent.click(button);
    expect(button.disabled).toBe(true);
    expect(screen.getByRole<HTMLButtonElement>("button", { name: "iPhone · Safari 로그아웃" }).disabled).toBe(true);
    expect(await screen.findByText(/오른쪽 위의 로그인 버튼/)).toBeTruthy();
  });

  it("그 사이 로그인이 끝났으면(401) 로그인 안내로 바뀐다", async () => {
    open({ "/api/auth/sessions": [401, { detail: "로그인이 필요합니다." }] });
    expect(await screen.findByText(/오른쪽 위의 로그인 버튼/)).toBeTruthy();
    expect(screen.getByRole("button", { name: "로그인" })).toBeTruthy();
  });
});

describe("닉네임 수정", () => {
  const NAMED = { ...ME, display_name: "처음" };
  // 화면을 연 뒤의 PATCH 응답을 바꿔 끼우고, 입력 칸에 적어 저장한다
  async function edit(value: string, answer: [number, unknown]) {
    open({ "/api/auth/me": [200, NAMED] });
    fireEvent.click(await screen.findByRole("button", { name: "닉네임 수정" }));
    const input = screen.getByLabelText<HTMLInputElement>("닉네임");
    expect(input.value).toBe("처음");
    const fetchMock = mockApi({ "/api/auth/me": answer });
    fireEvent.change(input, { target: { value } });
    fireEvent.submit(input.closest("form")!);
    return fetchMock;
  }
  const profile = () => within(screen.getByRole("region", { name: "프로필" }));

  it("적은 이름만 PATCH로 보내고, 서버가 정리한 이름을 보여 준다", async () => {
    const fetchMock = await edit("  민혁  ", [200, { ...ME, display_name: "민혁" }]);
    expect(await screen.findByText("닉네임을 저장했습니다.")).toBeTruthy();
    expect(profile().getByText("민혁")).toBeTruthy();
    expect(fetchMock.mock.calls).toHaveLength(1);
    const [url, init] = fetchMock.mock.calls[0];
    expect([url, init?.method, JSON.parse(init!.body as string)]).toEqual(["/api/auth/me", "PATCH", { display_name: "  민혁  " }]);
  });

  it("비워서 저장하면 닉네임을 지운다", async () => {
    await edit("", [200, ME]);
    expect(await screen.findByText("닉네임을 지웠습니다.")).toBeTruthy();
    expect(profile().getByText("닉네임 없음")).toBeTruthy();
  });

  it("거절되면(422) 이유를 알리고 기존 닉네임과 적은 내용을 남긴다", async () => {
    await edit("가".repeat(51), [422, { detail: "이름은 50자 이하여야 합니다." }]);
    expect((await screen.findByRole("alert")).textContent).toBe("이름은 50자 이하여야 합니다.");
    expect(profile().getByText("처음")).toBeTruthy();
    expect(screen.getByLabelText<HTMLInputElement>("닉네임").value).toBe("가".repeat(51));
  });

  it("그 사이 로그인이 끝났으면(401) 로그인 안내로 바뀐다", async () => {
    await edit("민혁", [401, { detail: "로그인이 필요합니다." }]);
    expect(await screen.findByText(/오른쪽 위의 로그인 버튼/)).toBeTruthy();
  });

  it("취소하면 아무것도 보내지 않는다", async () => {
    const fetchMock = open({ "/api/auth/me": [200, NAMED] });
    fireEvent.click(await screen.findByRole("button", { name: "닉네임 수정" }));
    fireEvent.change(screen.getByLabelText("닉네임"), { target: { value: "다른 이름" } });
    fireEvent.click(screen.getByRole("button", { name: "취소" }));
    expect(profile().getByText("처음")).toBeTruthy();
    expect(fetchMock.mock.calls.every(([, init]) => init?.method !== "PATCH")).toBe(true);
  });
});

describe("내 데이터 내려받기", () => {
  afterEach(() => vi.restoreAllMocks());

  // jsdom에는 파일 저장 기능이 없어서, 임시 주소와 링크 클릭을 가짜로 바꿔 무엇을 저장하려 했는지 본다
  function stubDownload() {
    const saved: { name: string; blob: Blob }[] = [];
    let blob: Blob;
    URL.createObjectURL = vi.fn((value: Blob) => ((blob = value), "blob:test"));
    URL.revokeObjectURL = vi.fn();
    vi.spyOn(HTMLAnchorElement.prototype, "click").mockImplementation(function (this: HTMLAnchorElement) {
      saved.push({ name: this.download, blob });
    });
    return saved;
  }

  it("서버가 정한 이름으로 받은 내용을 그대로 저장하고 임시 주소를 지운다", async () => {
    const saved = stubDownload();
    const fetchMock = open({});
    const button = await screen.findByRole("button", { name: "내 데이터 내려받기" });
    const fallback = fetchMock.getMockImplementation()!;
    fetchMock.mockImplementation(async (url, init) => {
      if (url !== "/api/auth/export") return fallback(url, init);
      return new Response('{"format":"prometheus-export"}', {
        headers: { "Content-Disposition": 'attachment; filename="prometheus-export-20261222.json"' },
      });
    });
    fireEvent.click(button);
    expect(await screen.findByText("prometheus-export-20261222.json 파일을 내려받았습니다.")).toBeTruthy();
    expect(fetchMock.mock.calls.some(([url]) => url === "/api/auth/export")).toBe(true);
    expect(saved.map(({ name }) => name)).toEqual(["prometheus-export-20261222.json"]);
    expect(await saved[0].blob.text()).toBe('{"format":"prometheus-export"}');
    expect(URL.revokeObjectURL).toHaveBeenCalledWith("blob:test");
  });

  it.each([
    [500, "잠시 뒤 다시 시도하세요.", "잠시 뒤 다시 시도하세요."],
    [401, "로그인이 필요합니다.", /오른쪽 위의 로그인 버튼/],
  ])("실패하면(%i) 오류 내용을 파일로 저장하지 않는다", async (status, detail, shown) => {
    const saved = stubDownload();
    open({ "/api/auth/export": [status, { detail }] });
    fireEvent.click(await screen.findByRole("button", { name: "내 데이터 내려받기" }));
    expect(await screen.findByText(shown)).toBeTruthy();
    expect(saved).toEqual([]);
  });
});

describe("탈퇴", () => {
  const LEAVE = "/api/auth/delete-account";
  async function confirm(answer: [number, unknown]) {
    const fetchMock = open({ [LEAVE]: answer });
    fireEvent.click(await screen.findByRole("button", { name: "탈퇴하기" }));
    const input = screen.getByLabelText("탈퇴 확인용 비밀번호");
    fireEvent.change(input, { target: { value: "my-password" } });
    const sent = () => fetchMock.mock.calls.filter(([url]) => url === LEAVE);
    return { sent, submit: () => fireEvent.submit(input.closest("form")!) };
  }

  it("비밀번호를 확인하기 전에는 보내지 않고, 취소하면 칸이 닫힌다", async () => {
    const { sent } = await confirm([202, { delete_after: "2026-12-29T01:00:00+00:00" }]);
    fireEvent.click(screen.getByRole("button", { name: "취소" }));
    expect(screen.queryByLabelText("탈퇴 확인용 비밀번호")).toBeNull();
    expect(sent()).toHaveLength(0);
  });

  it("신청하면 한 번만 보내고, 로그아웃된 화면에 삭제 예정 시각을 보여 준다", async () => {
    const { sent, submit } = await confirm([202, { delete_after: "2026-12-29T01:00:00+00:00" }]);
    submit();
    expect(screen.getByRole<HTMLButtonElement>("button", { name: "처리 중…" }).disabled).toBe(true);
    const notice = await screen.findByText(/탈퇴를 신청했습니다/);
    expect(notice.querySelector("time")!.dateTime).toBe("2026-12-29T01:00:00+00:00");
    expect(screen.getByRole("button", { name: "로그인" })).toBeTruthy();
    expect(sent()).toHaveLength(1);
    expect(JSON.parse(sent()[0][1]!.body as string)).toEqual({ password: "my-password" });
  });

  it("비밀번호가 틀리면(403) 이유를 알리고 로그인을 유지한다", async () => {
    const { submit } = await confirm([403, { detail: "현재 비밀번호가 맞지 않습니다." }]);
    submit();
    expect((await screen.findByRole("alert")).textContent).toBe("현재 비밀번호가 맞지 않습니다.");
    expect(screen.getByRole("button", { name: "내 계정" })).toBeTruthy();
  });

  it("로그인이 끝났으면(401) 탈퇴를 신청했다고 알리지 않는다", async () => {
    const { submit } = await confirm([401, { detail: "로그인이 필요합니다." }]);
    submit();
    expect(await screen.findByText(/오른쪽 위의 로그인 버튼/)).toBeTruthy();
    expect(screen.queryByText(/탈퇴를 신청했습니다/)).toBeNull();
  });
});

describe("비밀번호 변경", () => {
  async function submit(confirm: string) {
    const form = (await screen.findByLabelText("현재 비밀번호")).closest("form")!;
    const values = { current: "old-password", next: "new-password", confirm };
    for (const [name, value] of Object.entries(values))
      fireEvent.change(form.querySelector(`input[name=${name}]`)!, { target: { value } });
    fireEvent.submit(form);
  }
  const listed = (fetchMock: ReturnType<typeof open>) => fetchMock.mock.calls.filter(([url]) => url === "/api/auth/sessions").length;

  it("성공하면 알리고 기기 목록을 새로 받는다", async () => {
    const fetchMock = open({ "/api/auth/password": [200, null] });
    await screen.findByText("이 기기");
    expect(listed(fetchMock)).toBe(1);
    await submit("new-password");
    expect(await screen.findByText(/비밀번호를 바꿨습니다/)).toBeTruthy();
    await waitFor(() => expect(listed(fetchMock)).toBe(2));
  });

  it("5번 틀려 로그아웃되면(401) 이유를 알리고, 로그인 창을 열면 지운다", async () => {
    const reason = "비밀번호를 5번 틀려 이 기기에서 로그아웃했습니다. 다시 로그인하세요.";
    HTMLDialogElement.prototype.showModal ??= () => {}; // jsdom에는 창을 여는 기능이 없을 수 있다
    open({ "/api/auth/password": [401, { code: "NOT_AUTHENTICATED", detail: reason }] });
    await submit("new-password");
    expect(await screen.findByText(reason)).toBeTruthy();
    expect(screen.getByText(/오른쪽 위의 로그인 버튼/)).toBeTruthy();
    fireEvent.click(document.querySelector("button.account")!);
    expect(screen.queryByText(reason)).toBeNull();
  });

  it("실패하면 이유를 보여 주고 기기 목록은 그대로 둔다", async () => {
    const fetchMock = open({ "/api/auth/password": [403, { detail: "현재 비밀번호가 맞지 않습니다." }] });
    await screen.findByText("이 기기");
    await submit("new-password");
    expect((await screen.findByRole("alert")).textContent).toBe("현재 비밀번호가 맞지 않습니다.");
    expect(listed(fetchMock)).toBe(1);
  });
});

describe("deviceName", () => {
  it.each([
    [CHROME, "Windows · Chrome"],
    [`${CHROME} Edg/143.0.0.0`, "Windows · Edge"],
    [IPHONE, "iPhone · Safari"],
    ["curl/8.0", "알 수 없는 기기"],
    [null, "알 수 없는 기기"],
  ])("%s → %s", (agent, name) => expect(deviceName(agent)).toBe(name));
});
