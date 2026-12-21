// 두 겹의 나선 성운을 미리 그려 두고 매 프레임 별빛과 회전만 갱신한다.
export function galaxy(c: HTMLCanvasElement) {
  const g = c.getContext("2d")!;
  if (!g) return;
  const tau = Math.PI * 2,
    { sin, cos, pow } = Math;
  let w = 0,
    h = 0,
    d = 1,
    t = 1.35,
    x = 0,
    y = 0,
    seed = 9243;
  function rand() {
    seed = (Math.imul(seed, 1664525) + 1013904223) >>> 0;
    return seed / 4294967296;
  }
  const normal = () => rand() + rand() + rand() + rand() - 2;
  const sky = Array.from({ length: 1350 }, () => [
    rand(),
    rand(),
    rand(),
    rand() * tau,
  ]);

  function glow(a: number, b: number, r: number, col: string, v = 1) {
    g.save();
    g.translate(a, b);
    g.scale(1, v);
    const fill = g.createRadialGradient(0, 0, 0, 0, 0, r);
    fill.addColorStop(0, col);
    fill.addColorStop(1, col.slice(0, 7) + "00");
    g.fillStyle = fill;
    g.fillRect(-r, -r, r * 2, r * 2);
    g.restore();
  }
  function polaris(cx: number, cy: number, R: number) {
    const s =
      Math.min(1.2, Math.max(0.56, R / 410)) * (1 + 0.026 * sin(t * 1.36));
    g.save();
    g.translate(cx, cy);
    g.scale(s, s);
    glow(0, 0, 100, "#050b1af9");
    g.globalCompositeOperation = "lighter";
    glow(0, 0, 155, "#355ec162");
    glow(0, 0, 87, "#589cff5e");
    glow(0, 0, 49, "#99c9ffb0");
    glow(0, 0, 25, "#e7f7ff");
    glow(0, 0, 155, "#86bdff67", 0.018);
    for (let j = 0; j < 8; j++) {
      g.rotate(Math.PI / 4);
      const length = [46, 108, 50, 84][j % 4],
        width = j % 2 === 0 ? 1.7 : 4.8;
      const f = g.createLinearGradient(0, 0, 0, length);
      f.addColorStop(0, "#fff");
      f.addColorStop(0.34, j % 2 === 0 ? "#bbdbff75" : "#d4eaffc9");
      f.addColorStop(1, "#b8d9ff00");
      g.fillStyle = f;
      g.beginPath();
      g.moveTo(-width, 0);
      g.quadraticCurveTo(-0.55, length * 0.22, 0, length);
      g.quadraticCurveTo(0.55, length * 0.22, width, 0);
      g.fill();
    }
    g.beginPath();
    g.arc(0, 0, 15, 0, tau);
    g.fillStyle = "#f8fdff";
    g.fill();
    g.restore();
  }
  function disk(n: number, shift: number) {
    const tile = document.createElement("canvas");
    tile.width = tile.height = 1750;
    const b = tile.getContext("2d")!;
    b.translate(875, 875);
    b.globalCompositeOperation = "lighter";
    const shades = [
      "#a6bcff",
      "#e4eaff",
      "#fff1e4",
      "#a0caff",
      "#c9c6ff",
      "#e3efff",
    ];
    for (let i = 0; i < n; i++) {
      const fog = i < n * 0.17,
        r = 0.065 + rand() * 0.99,
        band = i % 3,
        spiral = 4.75 * Math.log(0.25 + r) + (band * tau) / 3 + shift;
      const v = normal(),
        a =
          spiral +
          v * (i % 6 === 0 ? 2.7 : 0.39) +
          0.11 * sin(r * 24 + band) +
          0.06 * cos(r * 40);
      const xx = 800 * r * cos(a),
        yy = 800 * r * sin(a),
        heat = 0.52 + 0.22 * sin(34 * r + band) + 0.26 * cos(a * 12 - r * 28);
      const fade =
        Math.max(0, Math.min(1, (1.04 - r) * 5, (r - 0.06) * 12)) *
        (0.42 + 0.58 * heat);
      const col =
        shades[
          r < 0.29 || band === 2
            ? rand() < 0.55
              ? 3
              : 5
            : Math.floor(rand() * 5)
        ];
      if (fog) {
        const s = 10 + rand() * 59;
        const p = b.createRadialGradient(xx, yy, 0, xx, yy, s);
        p.addColorStop(0, col);
        p.addColorStop(1, col + "00");
        b.fillStyle = p;
        b.globalAlpha = 0.012 * fade;
        b.fillRect(xx - s, yy - s, 2 * s, 2 * s);
      } else {
        let s = 0.54 + pow(rand(), 6) * 2.72;
        b.globalAlpha = fade * (0.36 + 0.62 * rand());
        b.fillStyle = col;
        b.fillRect(xx, yy, s, s * 1.9);
      }
    }
    return tile;
  }
  const arm = disk(102000, 0),
    haze = disk(41000, 0.21);
  const lights = Array.from({ length: 680 }, (_, i) => {
    const r = 0.12 + rand() * 0.85;
    return [
      r,
      4.75 * Math.log(0.25 + r) + ((i % 3) * tau) / 3 + normal() * 0.44,
      rand(),
      rand() * tau,
    ];
  });
  function draw() {
    if (!w || !h) return;
    const mobile = c.clientWidth <= 680,
      R = mobile ? Math.min(w * 0.566, 315) : w * 0.435,
      cx = w * (mobile ? 0.5 : 0.682) + x * 6,
      cy = h * (mobile ? 0.648 : 0.541) + y * 4;
    g.setTransform(d, 0, 0, d, 0, 0);
    g.fillStyle = "#060910";
    g.fillRect(0, 0, w, h);
    for (const [a, b, r, p] of sky) {
      g.globalAlpha = (0.09 + 0.39 * r) * (0.72 + 0.28 * sin(t + p));
      g.fillStyle = "#dbe6ff";
      g.fillRect(a * w + x * 3 * r, b * h + y * 4 * r, r * 1.24, r * 1.24);
    }
    g.globalAlpha = 1;
    g.save();
    g.translate(cx, cy);
    g.rotate(-0.34 + y * 0.04);
    glow(0, 0, R * 1.32, "#2d407851", 0.48);
    glow(-R * 0.25, 0, R * 0.81, "#3848874a", 0.48);
    const tilt = 0.398 + x * 0.025;
    g.globalCompositeOperation = "lighter";
    g.save();
    g.scale(1, tilt);
    for (const [layer, speed, size, opacity] of [
      [haze, 0.045, 1.26, 0.47],
      [arm, 0.087, 1.094, 0.71],
    ] as const) {
      g.save();
      g.rotate(t * speed);
      g.globalAlpha = opacity;
      g.drawImage(layer, -R * size, -R * size, R * size * 2, R * size * 2);
      g.restore();
    }
    g.restore();
    for (const [r, a, l, p] of lights) {
      let u = a + t * 0.087,
        A = R * r * cos(u),
        B = R * r * tilt * sin(u);
      g.globalAlpha = 0.56 + 0.38 * cos(p + 2 * t);
      g.fillStyle = l > 0.5 ? "#fff1cb" : "#bfd4ff";
      g.beginPath();
      g.arc(A, B, 0.26 + l * l * 0.91, 0, tau);
      g.fill();
      if (l > 0.89) glow(A, B, 5.5, l > 0.95 ? "#cce8ffa1" : "#a4bcff90");
    }
    g.globalAlpha = 1;
    g.globalCompositeOperation = "source-over";
    g.restore();
    polaris(cx, cy, R);
    const fade = mobile
      ? g.createLinearGradient(0, 0, 0, h)
      : g.createLinearGradient(0, 0, w, 0);
    fade.addColorStop(0, "#080b12");
    fade.addColorStop(mobile ? 0.25 : 0.2, "#080b12ed");
    fade.addColorStop(mobile ? 0.48 : 0.45, "#080b1200");
    g.fillStyle = fade;
    g.fillRect(0, 0, w, h);
  }

  let tx = 0,
    ty = 0;
  const move = (e: PointerEvent) => {
    const rect = c.getBoundingClientRect();
    tx = ((e.clientX - rect.left) / rect.width) * 2 - 1;
    ty = ((e.clientY - rect.top) / rect.height) * 2 - 1;
  };
  const reset = () => {
    tx = ty = 0;
  };
  c.addEventListener("pointermove", move);
  c.addEventListener("pointerleave", reset);
  return {
    draw(dt: number) {
      if (c.clientWidth !== w || c.clientHeight !== h) {
        w = c.clientWidth;
        h = c.clientHeight;
        d = Math.min(2, devicePixelRatio || 1);
        c.width = w * d;
        c.height = h * d;
      }
      t += dt;
      x += (tx - x) * 0.08;
      y += (ty - y) * 0.08;
      draw();
    },
    dispose() {
      c.removeEventListener("pointermove", move);
      c.removeEventListener("pointerleave", reset);
    },
  };
}
