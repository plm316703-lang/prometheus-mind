import { useEffect, useRef } from "react";

function smooth(start: number, end: number, value: number) {
  const t = Math.max(0, Math.min(1, (value - start) / (end - start)));
  return t * t * (3 - 2 * t);
}

// 같은 입자를 불꽃의 소용돌이와 은하의 나선팔에 대응시켜 역방향 스크롤도 이어지게 한다.
function makeStars(count: number) {
  let seed = 1729;
  const random = () => (seed = seed * 16807 % 2147483647) / 2147483647;
  return Array.from({ length: count }, (_, i) => {
    const r = random() ** 1.35;
    const spread = random() + random() + random() - 1.5;
    const angle = i % 3 * Math.PI * 2 / 3 + r * 5.8 + spread * (i % 4 ? .22 : 1.55);
    return {
      r, angle, ux: Math.cos(angle), uy: Math.sin(angle), spread, phase: random(), depth: random(),
      size: .55 + random() ** 6 * 3.4,
      color: random() < .48 ? 0 : random() < .5 ? 1 : 2,
    };
  });
}

function sprite(rgb: string) {
  const tile = document.createElement("canvas");
  tile.width = tile.height = 48;
  const ctx = tile.getContext("2d")!;
  const glow = ctx.createRadialGradient(24, 24, 0, 24, 24, 24);
  for (const [stop, alpha] of [[0, 1], [.17, 1], [.25, .3], [.48, .085], [1, 0]]) {
    glow.addColorStop(stop, `rgba(${rgb},${alpha})`);
  }
  ctx.fillStyle = glow;
  ctx.fillRect(0, 0, 48, 48);
  return tile;
}

export function Galaxy({ reduced }: { reduced: boolean }) {
  const stage = useRef<HTMLDivElement>(null);
  useEffect(() => {
    const box = stage.current!;
    const journey = box.parentElement!;
    const canvas = box.querySelector("canvas")!;
    const flame = box.querySelector("img")!;
    if (reduced || !box.clientWidth) return;
    const context = canvas.getContext("2d");
    if (!context) return;
    const ctx = context;
    const sprites = ["255,150,61", "137,203,255", "255,247,230"].map(sprite);
    const stars = makeStars(window.innerWidth < 650 ? 1500 : 3300);
    let width = 0, height = 0, flameHeight = 0, center = 0;
    let x = 0, y = 0, targetX = 0, targetY = 0, frame = 0, last = 0;
    let visible = true;

    function resize() {
      width = box.clientWidth;
      height = box.clientHeight;
      const scale = Math.min(1.5, window.devicePixelRatio || 1);
      canvas.width = width * scale;
      canvas.height = height * scale;
      ctx.setTransform(scale, 0, 0, scale, 0, 0);
      flameHeight = flame.offsetHeight;

      center = flame.offsetTop + flameHeight / 2;
      render(performance.now());
    }

    function render(now: number) {
      const scroll = -journey.getBoundingClientRect().top;
      const p = Math.max(0, Math.min(1, scroll / Math.max(1, journey.offsetHeight - height)));
      const galaxy = smooth(.21, .64, p);
      const zoom = smooth(.74, 1, p);
      const scatter = smooth(.02, .32, p);
      const t = now / 1000;
      x += (targetX - x) * .12;
      y += (targetY - y) * .12;
      box.style.setProperty("--night", String(smooth(.19, .48, p)));
      box.style.setProperty("--dusk", String(smooth(.03, .23, p)));
      box.style.setProperty("--reflection", String(1 - smooth(0, .09, p)));
      box.style.setProperty("--burn", String(1 - smooth(.11, .35, p)));
      journey.style.setProperty("--intro", String(1 - smooth(.015, .19, p)));
      journey.style.setProperty("--hit", p >= .19 ? "none" : "auto");
      journey.style.setProperty("--message", String(smooth(.83, .99, p)));
      flame.style.transform = `rotate(${x * 18 + Math.sin(t * 1.6) * 1.6}deg) translateY(${y * 6}px)`;
      ctx.clearRect(0, 0, width, height);
      const radius = Math.min(width * .48, height * .65);
      const mid = center + (height * .5 - center) * smooth(0, .45, p);
      flame.style.translate = `-50% ${mid - center}px`;
      const rotation = .035 * t + p * 2.1;
      const cos = Math.cos(rotation), sin = Math.sin(rotation);
      const reach = scatter * (1 - galaxy);
      const intensity = (1 - zoom) * galaxy;
      if (intensity > 0) {
        ctx.globalAlpha = intensity * .6;
        ctx.drawImage(sprites[2], width / 2 - radius * .24, mid - radius * .24, radius * .48, radius * .48);
      }
      ctx.globalCompositeOperation = p > .4 ? "lighter" : "source-over";
      for (let i = 0; i < stars.length; i++) {
        const s = stars[i];
        const sky = i % 9 === 0;
        if (sky && p < .06) continue;
        if (!sky && i > 100 && scatter < s.phase) continue;
        const drift = (s.phase + t * .27) % 1;
        const a = s.angle + drift * 3;
        const fx = Math.sin(a) * (.17 + .32 * drift) + x * drift * .65;
        const fy = .48 - drift * 1.15 + y * drift * .15;
        const arm = s.r * (1 + 2 * zoom) + zoom * (.48 + s.depth * 1.6);
        const u = s.ux * arm;
        const v = s.uy * arm;
        const gx = u * cos - v * sin;
        const gy = (u * sin + v * cos) * .62 + s.spread * .055 - gx * .2;
        const px = sky ? (s.phase - .5) * width : (fx * flameHeight + reach * (s.phase - .5) * radius * .85) * (1 - galaxy) + gx * radius * galaxy;
        const py = sky ? (s.depth - .5) * height : (fy * flameHeight - reach * (s.spread * .17 + (s.phase - .5) * .65) * radius) * (1 - galaxy) + gy * radius * galaxy;
        const offset = s.depth * galaxy * 24;
        const sx = width / 2 + px + x * offset;
        const sy = (sky ? height / 2 : mid) + py + y * offset;
        if (sx < -15 || sx > width + 15 || sy < -15 || sy > height + 15) continue;
        const size = s.size * (sky ? 2.2 : 2.7 + scatter * 2 + galaxy * 1.8);
        ctx.globalAlpha = sky ? .68 * smooth(.06, .55, p) : (.35 + s.depth * .65) * (galaxy + (1 - galaxy) * Math.sin(drift * Math.PI));
        ctx.drawImage(sprites[galaxy > s.depth ? s.color : 0], sx - size / 2, sy - size / 2, size, size);
      }
      ctx.globalCompositeOperation = "source-over";
      ctx.globalAlpha = 1;
    }

    function tick(now: number) {
      if (now - last >= 30) {
        render(now);
        last = now;
      }
      if (visible) frame = requestAnimationFrame(tick);
    }
    function move(event: PointerEvent) {
      if (event.pointerType === "touch") return;
      targetX = Math.max(-1, Math.min(1, event.clientX / width * 2 - 1));
      targetY = event.clientY / height * 2 - 1;
    }
    function reset() { targetX = targetY = 0; }
    const observer = new IntersectionObserver(([entry]) => {
      visible = entry.isIntersecting;
      cancelAnimationFrame(frame);
      if (visible) frame = requestAnimationFrame(tick);
    });
    observer.observe(box);
    resize();
    window.addEventListener("resize", resize);
    journey.addEventListener("pointermove", move);
    journey.addEventListener("pointerleave", reset);
    return () => {
      observer.disconnect();
      cancelAnimationFrame(frame);
      window.removeEventListener("resize", resize);
      journey.removeEventListener("pointermove", move);
      journey.removeEventListener("pointerleave", reset);
    };
  }, [reduced]);

  return (
    <div className="galaxy" ref={stage} aria-hidden="true">
      <img src="/hero-flame.png" width="256" height="384" alt="" />
      <canvas data-testid={reduced ? undefined : "embers"} />
    </div>
  );
}
