// ============================================================
// 격리된 방(sandbox iframe) 안에서 도는 Worker: 진짜 Python(Pyodide)으로 학습자 코드를 실행한다
// (결정 0020, AI 작성: Claude)
//
// 이 파일은 일반 모듈로 불러오지 않는다. 문자열로 읽어서(?raw) 방 안으로 넘기고, 방이 blob 주소로 Worker를 만든다.
// 그래서 import/export 없이 혼자 동작하게 쓴다.
//
// 큰 흐름:
//   init: 바깥이 넘겨준 Pyodide 파일 5개로 Python을 켠다. 네트워크는 한 번도 쓰지 않는다
//         (fetch를 "넘겨받은 파일만 돌려주는 가짜"로 바꿔 둔다 → 그 밖의 주소는 모두 실패)
//   run:  실행마다 새 변수 공간(globals)에서 실행 → 출력·오류를 모아 돌려준다
//
// 진짜 안전장치는 이 파일이 아니라 방의 규칙(CSP: 바깥 요청 금지)이다 (sandbox.html).
// 여기의 가짜 fetch, 빈 js 모듈은 "혹시 몰라 한 겹 더" 두는 것이다.
// ============================================================

let pyodide = null;

// 오류 이름별로 메시지 마지막 줄만 뽑고, 학습자 코드의 몇 번째 줄인지 찾는다
//   Pyodide 오류 메시지 = 여러 줄 Traceback. 마지막 줄이 "NameError: name 'x' is not defined" 모양이다
//   학습자 코드는 "<exec>"라는 파일 이름으로 실행되므로 'File "<exec>", line 3' 중 마지막 것을 쓴다
function describeError(error) {
  const text = String((error && error.message) || error);
  const lines = text.trim().split("\n");
  const last = lines[lines.length - 1] || text;
  const type = (error && error.type) || (/^(\w+):/.exec(last) || [])[1] || "Error";
  const message = last.startsWith(type + ":") ? last.slice(type.length + 1).trim() : last;
  const found = [...text.matchAll(/File "<exec>", line (\d+)/g)];
  const line = found.length ? Number(found[found.length - 1][1]) : null;
  return { type, message, line };
}

self.onmessage = async (event) => {
  const msg = event.data;

  if (msg.type === "init") {
    try {
      const files = msg.files;
      // 가짜 fetch: Pyodide가 파일을 달라고 하면 넘겨받은 것만 돌려준다. 그 밖의 주소는 모두 실패
      self.fetch = async (url) => {
        const name = String(url).split("/").pop().split("?")[0];
        if (!Object.prototype.hasOwnProperty.call(files, name)) throw new TypeError("이 실행기는 네트워크를 쓸 수 없습니다.");
        const type = name.endsWith(".wasm") ? "application/wasm" : "application/octet-stream";
        return new Response(files[name].slice(0), { headers: { "Content-Type": type } });
      };
      const moduleUrl = (name) => URL.createObjectURL(new Blob([files[name]], { type: "text/javascript" }));
      const { loadPyodide } = await import(moduleUrl("pyodide.mjs"));
      const asm = await import(moduleUrl("pyodide.asm.mjs"));
      pyodide = await loadPyodide({
        indexURL: "https://pyodide.invalid/",          // 실제로 쓰이지 않는 주소 (가짜 fetch가 파일 이름만 본다)
        createPyodideModule: asm.default,               // 본체를 우리가 직접 불러와 넘긴다 (주소로 불러오지 않게)
        lockFileContents: new TextDecoder().decode(files["pyodide-lock.json"]),
        stdLibURL: "https://pyodide.invalid/python_stdlib.zip",
        jsglobals: {},                                  // Python의 `import js`가 브라우저 기능을 바로 보지 못하게
        stdin: () => null,
      });
      // input()을 "미리 정한 입력값을 차례로 받는 함수"로 바꾼다 (input_shim.py, 키보드를 기다리며 멈추지 않게)
      pyodide.runPython(msg.inputShim, { filename: "<prometheus>" }); // 학습자 코드("<exec>")와 다른 이름 → 오류 줄 번호가 섞이지 않게
      self.postMessage({ type: "ready" });
    } catch (error) {
      self.postMessage({ type: "failed", message: String((error && error.message) || error) });
    }
    return;
  }

  if (msg.type === "run") {
    const { id, code, maxOutput, inputs } = msg;
    // 이번 실행의 입력값을 넣어 둔다 (빈 목록·없음 = 이 단원엔 입력값이 없음 → input()은 안내 오류)
    try {
      const setInputs = pyodide.globals.get("_prometheus_set_inputs");
      // 입력값이 없으면 undefined를 넘긴다: Python에서 None이 된다 (null은 None이 아니라 JsNull이 되어 오류)
      const values = Array.isArray(inputs) && inputs.length ? pyodide.toPy(inputs) : undefined;
      setInputs(values);
      setInputs.destroy();
      if (values) values.destroy();
    } catch (error) {
      // 준비 단계에서 실패해도 "시간 초과"로 숨지 않게, 실행기 오류로 바로 알린다
      self.postMessage({ type: "result", id, result: { stdout: "", stderr: "", error: { type: "RunnerError", message: String((error && error.message) || error), line: null }, truncated: false } });
      return;
    }
    let stdout = "";
    let stderr = "";
    let count = 0;          // 지금까지 내보낸 글자 수 (유니코드 문자 단위)
    let truncated = false;
    const decoder = new TextDecoder();
    // 출력 받기: 제한을 넘으면 잘라서 표시하고, 예외를 던져 Python의 print를 멈춘다
    pyodide.setStdout({
      write(bytes) {
        for (const char of decoder.decode(bytes, { stream: true })) {
          if (count >= maxOutput) {
            truncated = true;
            throw new Error("output limit");
          }
          stdout += char;
          count += 1;
        }
        return bytes.length;
      },
    });
    pyodide.setStderr({ batched: (text) => { stderr += text + "\n"; } });

    const globals = pyodide.globals.get("dict")(); // 실행마다 새 변수 공간 → 앞 실행의 변수가 남지 않는다
    try {
      await pyodide.runPythonAsync(code, { globals, filename: "<exec>" });
      self.postMessage({ type: "result", id, result: { stdout, stderr, error: null, truncated } });
    } catch (error) {
      // 출력 제한으로 멈춘 것은 오류가 아니라 "잘림"
      const result = truncated ? { stdout, stderr, error: null, truncated } : { stdout, stderr, error: describeError(error), truncated };
      self.postMessage({ type: "result", id, result });
    } finally {
      globals.destroy();
    }
  }
};
