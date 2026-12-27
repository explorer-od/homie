// Cards, plates and badges, and the kinds of work a station does with them. Every picture is set by a moment.
import { T, box, rod, slab, mesh, group, clamp, seg, ease, settle, mix } from "./shapes.js";
import { stroke } from "./icons.js";
export const LENGTH = 5.4; // seconds for one step
export const TONE = {
  ink: "#182031",
  soft: "#566176",
  line: "#d5dbe5",
  blue: "#1f4fd8",
  wash: "#e9effd",
  ok: "#12784a",
  okwash: "#e4f4eb",
  ask: "#935200",
  askwash: "#fdf1dc",
  bad: "#bd2b1f",
  badwash: "#fdeae7",
  paper: "#ffffff",
};
const SANS = '"Anek Devanagari", system-ui, sans-serif',
  PX = 190;
export const TOP = 1,
  FRONT = 0.88;
export const tween = (t, a, b) => ease(seg(t, a, b)),
  pop = (t, a, d = 0.35) => settle(seg(t, a, a + d));
const ruler = () => (ruler.g ??= document.createElement("canvas").getContext("2d")),
  wide = (s, size, w = 600) => {
    const g = ruler();
    g.font = `${w} 100px ${SANS}`;
    return (g.measureText(s).width / 100) * size;
  };
function path(g, x, y, w, h, r) {
  g.beginPath();
  g.moveTo(x + r, y);
  g.lineTo(x + w - r, y);
  g.quadraticCurveTo(x + w, y, x + w, y + r);
  g.lineTo(x + w, y + h - r);
  g.quadraticCurveTo(x + w, y + h, x + w - r, y + h);
  g.lineTo(x + r, y + h);
  g.quadraticCurveTo(x, y + h, x, y + h - r);
  g.lineTo(x, y + r);
  g.quadraticCurveTo(x, y, x + r, y);
  g.closePath();
}
// A sheet of paper with something drawn on it, in metres. It stands, faces us and throws a soft shadow.
export function paper(
  w,
  h,
  draw,
  { fill = TONE.paper, edge = TONE.line, line = 0.012, r = 0.07, dash = false, back = 0.03 } = {},
) {
  const c = document.createElement("canvas");
  c.width = Math.ceil(w * PX);
  c.height = Math.ceil(h * PX);
  const g = c.getContext("2d");
  g.scale(PX, PX);
  const o = line / 2 + 0.002;
  path(g, o, o, w - o * 2, h - o * 2, r);
  g.fillStyle = fill;
  g.fill();
  g.lineWidth = line;
  g.strokeStyle = edge;
  if (dash) g.setLineDash([0.06, 0.045]);
  g.stroke();
  g.setLineDash([]);
  draw?.(g);
  const tex = new T.CanvasTexture(c);
  tex.colorSpace = T.SRGBColorSpace;
  tex.anisotropy = 8;
  const m = new T.Mesh(
    new T.PlaneGeometry(w, h),
    new T.MeshBasicMaterial({ map: tex, transparent: true, alphaTest: 0.02 }),
  );
  m.position.z = back / 2 + 0.004;
  const o3 = group(m);
  if (back) {
    const b = mesh(
      slab(w - 0.012, h - 0.012, back, r, 0.006),
      new T.MeshStandardMaterial({ color: 0xffffff, roughness: 0.9 }),
    );
    b.castShadow = true;
    b.receiveShadow = false;
    o3.add(b);
  }
  o3.w = w;
  o3.h = h;
  return o3;
}
export const put = (g, s, x, y, size, { color = TONE.ink, weight = 500, align = "left" } = {}) => {
  g.font = `${weight} ${size}px ${SANS}`;
  g.fillStyle = color;
  g.textAlign = align;
  g.textBaseline = "alphabetic";
  g.fillText(s, x, y);
};
export const see = (o, a) => {
  o.visible = a > 0.01;
  o.traverse((x) => {
    if (x.material) {
      x.userData.o ??= x.material.opacity;
      x.material.transparent = true;
      x.material.opacity = x.userData.o * a;
    }
  });
  return o;
};
export const free = (o) => {
  o.removeFromParent();
  o.traverse((x) => {
    x.geometry?.dispose?.();
    x.material?.map?.dispose();
    x.material?.dispose?.();
  });
};

// ---- the card between two people: a name, up to three rows, one of them the part that matters
const CW = 2.2;
function rowsOf(card) {
  let y = 0.5;
  const out = card.rows.map(([k, v], i) => {
    const s = 0.155,
      kw = wide(k, 0.13, 500),
      v1 = String(v),
      one = kw + 0.14 + wide(v1, s) < CW - 0.4,
      r = { k, v: v1, one, y, h: one ? 0.31 : 0.47, i, s: Math.min(s, (s * (CW - 0.4)) / wide(v1, s)) };
    y += r.h + 0.05;
    return r;
  });
  return { rows: out, h: y + 0.12 };
}
export function cardOf(card, { dash = false } = {}) {
  const { rows, h } = rowsOf(card),
    o = paper(
      CW,
      h,
      (g) => {
        put(
          g,
          card.what[0].toUpperCase() + card.what.slice(1),
          0.2,
          0.34,
          Math.min(0.18, (0.18 * (CW - 0.4)) / wide(card.what, 0.18, 700)),
          { weight: 700 },
        );
        for (const r of rows) {
          const hot = r.i === card.mark;
          path(g, 0.1, r.y, CW - 0.2, r.h, 0.05);
          g.fillStyle = hot ? TONE.wash : "#f5f7fa";
          g.fill();
          put(g, r.k, 0.2, r.y + 0.205, 0.13, { color: TONE.soft });
          if (r.one)
            put(g, r.v, CW - 0.2, r.y + 0.21, 0.155, {
              weight: 600,
              align: "right",
              color: hot ? TONE.blue : TONE.ink,
            });
          else put(g, r.v, 0.2, r.y + 0.385, r.s, { weight: 600, color: hot ? TONE.blue : TONE.ink });
        }
      },
      { dash },
    );
  const m = rows[card.mark] ?? rows[0];
  o.markAt = m ? h / 2 - m.y - m.h / 2 : 0;
  o.position.y = TOP + h / 2;
  o.leg = null;
  return o;
}
// ---- small things
export const plate = (s, { size = 0.165, tone = "ink", h = 0.36, max = 3, ...more } = {}) => {
  size = Math.min(size, (size * (max - 0.24)) / wide(s, size));
  const w = Math.max(0.42, wide(s, size) + 0.26),
    fills = { blue: TONE.wash, ok: TONE.okwash, ask: TONE.askwash, bad: TONE.badwash },
    o = paper(
      w,
      h,
      (g) => put(g, s, w / 2, h / 2 + size * 0.34, size, { weight: 600, align: "center", color: TONE[tone] ?? tone }),
      { fill: fills[tone] ?? TONE.paper, edge: { ink: TONE.line, soft: TONE.line }[tone] ?? TONE[tone], ...more },
    );
  return o;
};
export const word = (s, size = 0.14, color = TONE.soft) => {
  const w = wide(s, size, 500) + 0.14;
  return paper(w, size * 1.5, (g) => put(g, s, w / 2, size * 1.08, size, { align: "center", color }), {
    fill: "rgba(255,255,255,.94)",
    edge: "rgba(255,255,255,0)",
    r: 0.05,
    back: 0,
  });
};
export function badge(k) {
  const d = 0.36,
    c = { ok: TONE.ok, bad: TONE.bad, ask: TONE.ask, none: "#8a94a6" }[k];
  return paper(
    d,
    d,
    (g) => {
      g.beginPath();
      g.arc(d / 2, d / 2, d / 2 - 0.012, 0, 7);
      g.fillStyle = c;
      g.fill();
      g.strokeStyle = "#fff";
      g.lineWidth = 0.045;
      g.lineCap = g.lineJoin = "round";
      g.beginPath();
      if (k === "ok") {
        g.moveTo(0.1, 0.19);
        g.lineTo(0.16, 0.25);
        g.lineTo(0.27, 0.12);
        g.stroke();
      } else if (k === "bad") {
        g.moveTo(0.12, 0.12);
        g.lineTo(0.24, 0.24);
        g.moveTo(0.24, 0.12);
        g.lineTo(0.12, 0.24);
        g.stroke();
      } else if (k === "none") {
        g.moveTo(0.11, 0.18);
        g.lineTo(0.25, 0.18);
        g.stroke();
      } else put(g, "?", d / 2, 0.265, 0.25, { weight: 700, align: "center", color: "#fff" });
    },
    { fill: "rgba(0,0,0,0)", edge: "rgba(0,0,0,0)", back: 0 },
  );
}
const Y = TOP + 0.21; // where a plate stands on the counter

// ---- what the hands do: each kind of work as things that move. t runs from 0 to 1.
export const WORK = {
  compare(op) {
    const g = group(),
      k = op.from ? plate(op.from, { tone: "blue", max: 1.45 }) : null,
      a = plate(op.a, { tone: "blue", max: 1.45 }),
      b = plate(op.b, { tone: op.ok ? "ink" : "bad", max: 1.55 }),
      tool = op.tool ? word(op.tool) : null,
      v = badge(op.ok ? "ok" : "bad"),
      half = (a.w + b.w + 0.1) / 2;
    g.add(a, b, v, ...(tool ? [tool] : []), ...(k ? [k] : []));
    return {
      g,
      a: k ?? a,
      hand: (t) => [mix(-0.6, -half + a.w / 2, tween(t, 0.35, 0.65)), Y, 0],
      at(t) {
        const m = tween(t, 0.45, 0.7),
          xa = -half + a.w / 2,
          xb = half - b.w / 2;
        a.position.set(mix(xa - 0.22, xa, m), Y, 0);
        a.visible = true;
        if (k) {
          const f = tween(t, 0.02, 0.2);
          k.position.copy(a.position);
          k.visible = f < 0.5;
          a.visible = f >= 0.5;
          k.rotation.y = f * 3.14;
          a.rotation.y = (1 - f) * -3.14;
        }
        see(b, tween(t, 0.18, 0.4));
        b.position.set(mix(xb + 0.22, xb, m), mix(Y - 0.25, Y, tween(t, 0.18, 0.4)), 0);
        if (tool) {
          see(tool, tween(t, 0, 0.15));
          tool.position.set(a.position.x, Y + 0.3, 0);
        }
        v.position.set(xa + a.w / 2 + 0.05, Y + 0.33, 0.06);
        v.scale.setScalar(Math.max(0.001, pop(t, 0.72, 0.16)));
      },
    };
  },
  ticks(op) {
    const g = group(),
      P = op.items.map(([s, ok]) => {
        const a = plate(s, { tone: ok === null ? "soft" : "ink", max: 2.8 / op.items.length, dash: ok === null }),
          v = badge(ok === null ? "none" : ok ? "ok" : "bad");
        g.add(a, v);
        return { a, v };
      }),
      W = P.reduce((s, x) => s + x.a.w + 0.16, -0.16);
    let x = -W / 2;
    for (const q of P) {
      q.x = x + q.a.w / 2;
      x += q.a.w + 0.16;
    }
    const step = 0.75 / P.length;
    return {
      g,
      a: P[0].a,
      hand: (t) => {
        const i = Math.min(P.length - 1, Math.floor(t / step));
        return [mix(P[Math.max(0, i - 1)].x, P[i].x, tween((t - i * step) / step, 0, 0.5)), Y, 0];
      },
      at(t) {
        P.forEach((q, i) => {
          const s = seg(t, i * step, i * step + 0.12);
          see(q.a, i ? ease(s) : 1);
          q.a.position.set(q.x, i ? mix(Y - 0.2, Y, ease(s)) : Y, 0);
          q.v.position.set(q.x, Y + 0.33, 0.06);
          q.v.scale.setScalar(Math.max(0.001, pop(t, (i + 0.55) * step, 0.14)));
        });
      },
    };
  },
  pick(op) {
    const g = group(),
      size = Math.min(0.2, 2.7 / wide(op.text, 1)),
      w = wide(op.text, size) + 0.3,
      pw = op.part ? wide(op.part, size) : 0,
      strip = paper(w, 0.42, (c) => {
        if (op.part) {
          path(c, 0.1, 0.06, pw + 0.1, 0.3, 0.05);
          c.fillStyle = TONE.wash;
          c.fill();
        }
        put(c, op.text, 0.15, 0.21 + size * 0.34, size, { weight: 600, color: TONE.ink });
      }),
      part = op.part ? plate(op.part, { tone: "blue", size, max: 1.6 }) : null,
      why = op.ok ? null : plate(op.why ?? "too long", { tone: "bad" }),
      v = badge(op.ok ? "ok" : "bad");
    g.add(strip, v, ...(part ? [part] : []), ...(why ? [why] : []));
    const x0 = -w / 2 + 0.15 + pw / 2;
    return {
      g,
      a: strip,
      hand: (t) => [
        part
          ? mix(-w / 4, mix(x0, 0, tween(t, 0.45, 0.75)), tween(t, 0.1, 0.4))
          : mix(-w / 3, w / 3, tween(t, 0.1, 0.6)),
        Y + 0.1,
        0,
      ],
      at(t) {
        const lift = tween(t, 0.42, 0.72);
        strip.position.set(0, mix(Y, Y + 0.12, lift * (part || why ? 1 : 0)), -0.06 * lift);
        if (part) {
          see(part, seg(t, 0.36, 0.44));
          part.position.set(mix(x0, 0, lift), mix(Y + 0.02, Y, lift) - Math.sin(lift * 3.14) * 0.1, 0.05 + 0.2 * lift);
          strip.position.y = mix(Y, Y + 0.42, lift);
        }
        if (why) {
          see(why, tween(t, 0.72, 0.85));
          why.position.set(part ? 0.9 : 0, Y, 0.24);
          if (!part) strip.position.y = mix(Y, Y + 0.42, tween(t, 0.6, 0.8));
        }
        v.position.set(w / 2 - 0.02, strip.position.y + 0.2, 0.12);
        v.scale.setScalar(Math.max(0.001, pop(t, 0.8, 0.15)));
      },
    };
  },
  stamp(op) {
    const g = group(),
      a = plate(op.a, { tone: "blue" }),
      s = plate({ yes: "yes", ask: "ask first", no: "no" }[op.b], { tone: op.tone, size: 0.22, h: 0.42 }),
      tool = group(
        mesh(rod(0.075, 0.26, 28, 0.055), new T.MeshStandardMaterial({ color: 0x2b3447, roughness: 0.5 }), [0, 0.2, 0]),
        mesh(box(0.46, 0.08, 0.2, 0.03), new T.MeshStandardMaterial({ color: 0x2b3447, roughness: 0.5 })),
      );
    g.add(a, s, tool);
    const gap = 0.12,
      W = a.w + s.w + gap,
      xs = W / 2 - s.w / 2;
    return {
      g,
      a,
      hand: (t) => [xs, mix(Y + 0.95, Y + 0.72, Math.sin(seg(t, 0.4, 0.75) * 3.14)), 0],
      at(t) {
        const hit = Math.sin(seg(t, 0.4, 0.76) * 3.14);
        a.position.set(mix(0, -W / 2 + a.w / 2, tween(t, 0.1, 0.4)), Y, 0);
        see(s, t > 0.56 ? 1 : 0);
        s.position.set(xs, Y, 0);
        see(tool, 1 - tween(t, 0.8, 0.95));
        tool.visible = t > 0.08 && t < 0.95;
        tool.position.set(xs, mix(Y + 0.62, Y + 0.24, hit), 0.02);
      },
    };
  },
  drop(op) {
    const g = group(),
      a = plate(op.a, { tone: "blue", max: 1.9 }),
      tone = op.ok ? "ok" : op.soft ? "ask" : "bad",
      W = Math.max(1.5, wide(op.b, 0.155) + 0.4),
      front = paper(W, 0.34, (c) =>
        put(c, op.b, W / 2, 0.225, 0.155, { weight: 600, align: "center", color: TONE.ink }),
      ),
      wall = new T.MeshStandardMaterial({ color: 0xe3e8f0, roughness: 0.8 }),
      back = mesh(box(W, 0.32, 0.03, 0.01), wall, [0, 0, -0.4]),
      l = mesh(box(0.03, 0.32, 0.4, 0.01), wall, [-W / 2 + 0.015, 0, -0.2]),
      r = mesh(box(0.03, 0.32, 0.4, 0.01), wall, [W / 2 - 0.015, 0, -0.2]),
      tray = group(front, back, l, r),
      v = badge(op.ok ? "ok" : op.soft ? "none" : "bad");
    g.add(a, tray, v);
    void tone;
    return {
      g,
      a,
      start: [0, Y + 0.72, -0.08],
      hand: (t) => [0, Y + 0.75 - (op.ok ? 0.3 * tween(t, 0.35, 0.7) : 0), -0.1],
      at(t) {
        tray.position.set(0, Y - 0.03, 0.12);
        see(front, 1);
        const d = op.ok ? tween(t, 0.35, 0.7) : tween(t, 0.35, 0.55) * 0.35 - tween(t, 0.55, 0.75) * 0.35;
        a.position.set(0, mix(Y + (op.ok ? 0.72 : 0.72 - tween(t, 0.75, 0.9) * 0.32), Y + 0.27, d), -0.08);
        v.position.set(W / 2 - 0.02, Y + 0.25, 0.2);
        v.scale.setScalar(Math.max(0.001, pop(t, 0.78, 0.16)));
      },
    };
  },
  join(op) {
    const g = group(),
      a = plate(op.a, { tone: "blue" }),
      xs = op.b.split(", ").map((s) => plate(s, {})),
      all = [a, ...xs],
      W = all.reduce((s, x) => s + x.w + 0.08, -0.08);
    g.add(...all);
    let x = -W / 2;
    const X = all.map((q) => {
      const c = x + q.w / 2;
      x += q.w + 0.08;
      return c;
    });
    return {
      g,
      a,
      hand: (t) => [mix(0.3, X.at(-1), tween(t, 0.2, 0.7)), Y, 0],
      at(t) {
        a.position.set(mix(0, X[0], tween(t, 0.1, 0.4)), Y, 0);
        xs.forEach((q, i) => {
          const s = tween(t, 0.2 + i * 0.28, 0.46 + i * 0.28);
          see(q, s);
          q.position.set(X[i + 1] + (1 - s) * 0.35, Y, 0);
        });
      },
    };
  },
  fill(op) {
    const g = group(),
      a = plate(op.a, { tone: op.a === "failed" ? "bad" : "blue" }),
      b = plate(op.b, { size: 0.18, h: 0.42 });
    g.add(a, b);
    return {
      g,
      a,
      hand: (t) => [mix(-0.3, 0.2, tween(t, 0.3, 0.7)), Y + 0.2, 0],
      at(t) {
        const m = tween(t, 0.4, 0.7);
        see(b, tween(t, 0.12, 0.35));
        b.position.set(0, mix(Y - 0.2, Y, tween(t, 0.12, 0.35)), 0);
        a.position.set(0, mix(Y + 0.5, Y + 0.05, m), 0.05);
        see(a, 1 - tween(t, 0.62, 0.72));
      },
      start: [0, Y + 0.5, 0.05],
    };
  },
  trim(op) {
    const g = group(),
      P = op.items.map(([s, on]) => {
        const a = plate(s, { tone: on ? "blue" : "soft", max: 2.8 / op.items.length }),
          v = badge(on ? "ok" : "none");
        g.add(a, v);
        return { a, v, on };
      }),
      W = P.reduce((s, x) => s + x.a.w + 0.14, -0.14);
    let x = -W / 2;
    for (const q of P) {
      q.x = x + q.a.w / 2;
      x += q.a.w + 0.14;
    }
    return {
      g,
      a: P[0].a,
      hand: (t) => [mix(P[0].x, P.at(-1).x, tween(t, 0.1, 0.8)), Y, 0],
      at(t) {
        P.forEach((q, i) => {
          const k = tween(t, 0.35 + i * 0.12, 0.6 + i * 0.12),
            s = i ? tween(t, 0, 0.15) : 1;
          see(q.a, (q.on ? 1 : 1 - k * 0.55) * s);
          q.a.position.set(q.x, Y - (q.on ? 0 : k * 0.1), q.on ? 0 : -k * 0.1);
          q.v.position.set(q.x, Y + 0.33, 0.06);
          q.v.scale.setScalar(Math.max(0.001, pop(t, 0.35 + i * 0.14, 0.15)));
        });
      },
    };
  },
  turn(op) {
    const g = group(),
      a = plate(op.a, { tone: "blue", max: 1.7 }),
      b = plate(op.b, { tone: op.bad ? "bad" : "blue", max: 2.6 }),
      tool = op.tool ? word(op.tool) : null;
    g.add(a, b, ...(tool ? [tool] : []));
    return {
      g,
      a,
      hand: () => [0, Y, 0],
      at(t) {
        const m = tween(t, 0.3, 0.7);
        a.rotation.y = m * Math.PI * 0.5;
        b.rotation.y = -(1 - m) * Math.PI * 0.5;
        a.position.set(0, Y, 0);
        b.position.set(0, Y, 0);
        a.visible = m < 0.5;
        b.visible = m >= 0.5;
        a.rotation.y = Math.min(1, m * 2) * 1.57;
        b.rotation.y = -(1 - Math.max(0, m * 2 - 1)) * 1.57;
        if (tool) {
          see(tool, tween(t, 0.08, 0.25));
          tool.position.set(0, Y + 0.3, 0);
        }
      },
    };
  },
  lift(op) {
    const g = group(),
      a = plate(op.a, { tone: "blue" }),
      b = word(op.b);
    g.add(a, b);
    return {
      g,
      a,
      hand: (t) => [mix(0, 0.5, tween(t, 0.4, 0.8)), Y, 0],
      at(t) {
        a.position.set(mix(0, 0.45, tween(t, 0.4, 0.8)), Y, 0);
        see(b, tween(t, 0.35, 0.6));
        b.position.set(a.position.x, Y + 0.3, 0);
      },
    };
  },
  send(op) {
    const g = group(),
      a = plate(op.a, { tone: op.bad ? "bad" : "blue", max: 2.7 }),
      b = word(`to ${op.b}`),
      v = op.bad ? badge("bad") : null;
    g.add(a, b, ...(v ? [v] : []));
    return {
      g,
      a,
      hand: (t) => [mix(0, 0.5, tween(t, 0.35, 0.8)), Y, 0],
      at(t) {
        a.position.set(mix(0, 0.12, tween(t, 0.4, 0.8)), Y, mix(0, 0.12, tween(t, 0.4, 0.8)));
        see(b, tween(t, 0.3, 0.5));
        b.position.set(0, Y + 0.3, 0);
        if (v) {
          v.position.set(a.w / 2, Y + 0.2, 0.2);
          v.scale.setScalar(Math.max(0.001, pop(t, 0.75, 0.16)));
        }
      },
    };
  },
};
export { stroke, clamp };
