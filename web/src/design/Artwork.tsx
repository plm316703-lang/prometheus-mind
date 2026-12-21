import { useEffect, useRef, useState } from "react";
import { galaxy } from "./galaxy";
import { cover } from "./glass";

export function usePause() {
  return useState(
    () =>
      window.matchMedia?.("(prefers-reduced-motion: reduce)").matches ?? false,
  );
}

export function Artwork({
  kind,
  paused,
}: {
  kind: "sky" | "python" | "case";
  paused: boolean;
}) {
  const ref = useRef<HTMLCanvasElement>(null);
  const frozen = useRef(paused);
  const redraw = useRef<() => void>(() => {});
  useEffect(() => {
    frozen.current = paused;
    redraw.current();
  }, [paused]);
  useEffect(() => {
    const c = ref.current!;
    if (!window.IntersectionObserver || !window.ResizeObserver) return;
    let scene: ReturnType<typeof galaxy> | ReturnType<typeof cover>;
    let frame = 0,
      last = 0,
      visible = false;
    function tick(ms: number) {
      frame = 0;
      if (!visible || frozen.current) return;
      if (ms - last >= 32) {
        scene?.draw(Math.min(0.06, (ms - last) / 1000));
        last = ms;
      }
      frame = requestAnimationFrame(tick);
    }
    function refresh() {
      if (!visible) return;
      if (!scene) {
        try {
          scene =
            kind === "sky" ? galaxy(c) : cover(c, kind === "case" ? 1 : 0);
        } catch {
          return;
        }
        if (!scene) return;
      }
      scene.draw(0);
      if (!frame && !frozen.current) frame = requestAnimationFrame(tick);
    }
    redraw.current = refresh;
    const viewport = new IntersectionObserver(([e]) => {
      visible = e.isIntersecting;
      refresh();
    });
    const resize = new ResizeObserver(refresh);
    const theme = new MutationObserver(refresh);
    const system = matchMedia("(prefers-color-scheme: dark)");
    system.addEventListener("change", refresh);
    theme.observe(document.documentElement, {
      attributes: true,
      attributeFilter: ["data-theme"],
    });
    viewport.observe(c);
    resize.observe(c);
    return () => {
      viewport.disconnect();
      resize.disconnect();
      theme.disconnect();
      system.removeEventListener("change", refresh);
      cancelAnimationFrame(frame);
      scene?.dispose();
    };
  }, [kind]);
  return (
    <canvas
      aria-hidden="true"
      className={"artwork artwork--" + kind}
      ref={ref}
    />
  );
}
