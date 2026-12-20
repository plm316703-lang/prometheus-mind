// 코드 편집기: CodeMirror 6 (MIT)를 React에서 쓰기 위한 얇은 감싸개
// - value가 바깥에서 바뀌면(예: "처음 코드로") 편집기 내용도 바꾼다
// - 학습자가 고치면 onChange로 새 글자를 알려 준다
// 테스트(jsdom)에서는 이 파일을 textarea로 바꿔 끼운다 (vi.mock). 화면 크기 측정이 필요한 편집기라서
import { useEffect, useRef } from "react";
import { basicSetup } from "codemirror";
import { EditorState } from "@codemirror/state";
import { EditorView, keymap } from "@codemirror/view";
import { indentWithTab } from "@codemirror/commands";
import { python } from "@codemirror/lang-python";

interface Props {
  value: string;
  onChange: (value: string) => void;
  label: string; // 화면 읽기 프로그램이 읽을 편집기 이름
  readOnly?: boolean;
}

// 색은 디자인 토큰(CSS 변수)을 따른다 → 밝은/어두운 모드가 자동으로 맞춰진다
const tokenTheme = EditorView.theme({
  "&": {
    fontSize: "15px",
    backgroundColor: "var(--surface-code)",
    color: "var(--text-primary)",
    border: "1px solid var(--border-subtle)",
    borderRadius: "var(--radius-md)",
  },
  "&.cm-focused": { outline: "none", boxShadow: "var(--focus-ring)" },
  ".cm-content": { fontFamily: "var(--font-mono)", padding: "12px 0", caretColor: "var(--color-accent)" },
  ".cm-gutters": {
    backgroundColor: "transparent",
    color: "var(--text-secondary)",
    border: "none",
    borderTopLeftRadius: "var(--radius-md)",
  },
  ".cm-activeLine, .cm-activeLineGutter": { backgroundColor: "color-mix(in srgb, var(--surface-sunken) 55%, transparent)" },
  ".cm-scroller": { minHeight: "10rem", lineHeight: "1.6" },
});

export function CodeEditor({ value, onChange, label, readOnly = false }: Props) {
  const hostRef = useRef<HTMLDivElement>(null);
  const viewRef = useRef<EditorView | null>(null);
  const onChangeRef = useRef(onChange); // 최신 onChange를 기억 (편집기는 한 번만 만든다)
  onChangeRef.current = onChange;

  // 처음 그릴 때 편집기를 한 번 만들고, 화면에서 사라질 때 정리한다
  useEffect(() => {
    const view = new EditorView({
      parent: hostRef.current!,
      state: EditorState.create({
        doc: value,
        extensions: [
          basicSetup,
          keymap.of([indentWithTab]), // Tab 키로 들여쓰기 (Esc 뒤 Tab이면 편집기 밖으로 이동)
          python(),
          tokenTheme,
          EditorState.readOnly.of(readOnly),
          EditorView.contentAttributes.of({ "aria-label": label }),
          EditorView.updateListener.of((update) => {
            if (update.docChanged) onChangeRef.current(update.state.doc.toString());
          }),
        ],
      }),
    });
    viewRef.current = view;
    return () => {
      view.destroy();
      viewRef.current = null;
    };
  }, []);

  // 바깥 value가 편집기 내용과 다르면 바꿔 넣는다 (학습자가 친 글자로 다시 바꾸는 일은 없다: 이미 같으므로)
  useEffect(() => {
    const view = viewRef.current;
    if (view && view.state.doc.toString() !== value) {
      view.dispatch({ changes: { from: 0, to: view.state.doc.length, insert: value } });
    }
  }, [value]);

  return <div ref={hostRef} className="code-editor" />;
}
