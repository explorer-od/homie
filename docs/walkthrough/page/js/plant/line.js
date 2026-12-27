// homie's line: fifteen stations on one belt, laid out in three rows. Far away it's the whole plant, close by it's one station at work.
import { T, clamp, ease, mix } from "./stage.js";
import { group, mesh, box, rod, seg } from "./shapes.js";
import { cardOf, WORK, free, see, badge, plate, tween, TOP, FRONT, LENGTH } from "./paper.js";
import { machine, belt, sign, M, tint } from "./machines.js";
export const GAP = 5.4,
  ROW = 7,
  COLS = 5,
  IDS = [
    "say",
    "receive",
    "door",
    "check",
    "dispatch",
    "shelf",
    "words",
    "gate",
    "note",
    "do",
    "record",
    "store",
    "sentence",
    "fit",
    "send",
  ];
export const place = (id) => {
  const k = id === "catch" ? 4 : IDS.indexOf(id);
  return { c: k % COLS, r: Math.floor(k / COLS), x: (k % COLS) * GAP, z: Math.floor(k / COLS) * ROW };
};
const END = (COLS - 0.5) * GAP,
  START = -0.5 * GAP,
  Z = (r) => r * ROW + FRONT,
  BACK = (r) => r * ROW + FRONT + ROW / 2 - 0.3,
  OUT = END + 1.6;
// The way of the belt from one station to another, as corner points.
export function route(a, b) {
  const A = place(a),
    B = place(b),
    P = [[A.x, Z(A.r)]];
  if (B.r > A.r)
    for (let r = A.r; r < B.r; r++) P.push([END, Z(r)], [END, BACK(r)], [START, BACK(r)], [START, Z(r + 1)]);
  else if (B.r < A.r) P.push([A.x, Z(A.r)]);
  P.push([B.x, Z(B.r)]);
  return P;
}
export function along(P, u) {
  const L = P.slice(1).map((p, i) => Math.hypot(p[0] - P[i][0], p[1] - P[i][1])),
    all = L.reduce((x, y) => x + y, 0);
  let d = clamp(u) * all;
  for (let i = 0; i < L.length; i++) {
    if (d <= L[i] || i === L.length - 1) {
      const k = L[i] ? d / L[i] : 1;
      return [mix(P[i][0], P[i + 1][0], k), mix(P[i][1], P[i + 1][1], k)];
    }
    d -= L[i];
  }
  return P.at(-1);
}
// What homie's core plugs into: a port (the socket), the adapter in it (the plug), and the thing outside.
export const PORTS = [
  {
    id: "clock",
    at: "door",
    port: "ClockPort",
    real: "SystemClock",
    spare: "FakeClock",
    thing: ["clock", "outside", "The computer's clock"],
    z: 0.6,
  },
  {
    id: "engine",
    at: "words",
    port: "EnginePort",
    real: "AdkEngine",
    spare: "FakeEngine",
    thing: ["engine", "outside", "AI model"],
    z: ROW - 0.9,
    idle: true,
  },
  {
    id: "tools",
    at: "do",
    port: "ToolPort",
    real: "McpTools",
    spare: "FakeTools",
    thing: ["tools", "outside", "Tool servers"],
    z: ROW + 2.1,
    idle: true,
  },
  {
    id: "store",
    at: "store",
    port: "StorePort",
    real: "SqlCipherStore",
    spare: "FakeStore",
    thing: ["database", "storage", "One locked file for each home"],
    z: ROW * 2 + 0.6,
  },
];
const PADS = { done: 0xd5e0fb, now: 0x1f4fd8, fail: 0xf0a49b, todo: 0xe9edf3, skip: 0xf0f2f5 };
export class Line {
  constructor(stage) {
    this.stage = stage;
    const s = (this.scene = stage.scene());
    this.rows = [0, 1, 2].map((r) => {
      const g = group();
      s.add(g);
      g.position.z = r * ROW;
      const b = belt(COLS * GAP + 0.9);
      b.position.set(((COLS - 1) * GAP) / 2, 0, FRONT);
      g.add(b);
      g.more = belt(COLS * GAP + 5.6);
      g.more.position.copy(b.position);
      g.add(g.more);
      g.b = b;
      return g;
    });
    this.far = group();
    s.add(this.far);
    for (const r of [0, 1]) {
      const across = belt(END - START + 0.9),
        z = BACK(r);
      across.position.set((END + START) / 2, -0.02, z);
      this.far.add(across);
      for (const [x, a, b] of [
        [END, Z(r), z],
        [START, z, Z(r + 1)],
      ]) {
        const v = belt(b - a + 0.1);
        v.rotation.y = Math.PI / 2;
        v.position.set(x, -0.035, (a + b) / 2);
        this.far.add(v);
      }
    }
    this.at = new Map();
    for (const id of IDS) {
      const p = place(id),
        m = machine(id),
        pad = mesh(
          new T.PlaneGeometry(4.5, 3.1),
          new T.MeshBasicMaterial({ color: PADS.todo }),
          [p.x, 0.012, FRONT - 0.1],
          [-Math.PI / 2, 0, 0],
          false,
        );
      m.position.x = p.x;
      this.rows[p.r].add(m, pad);
      this.at.set(id, { id, m, pad, p });
    }
    this.ports = group();
    s.add(this.ports);
    for (const q of PORTS) this.port(q);
    this.piece = group(mesh(box(0.9, 0.62, 0.7, 0.08), M.blue, [0, TOP + 0.33, 0]));
    s.add(this.piece);
    this.marks = new Map();
    this.slots = new Map();
    this.steps = [];
  }
  port(q) {
    const g = group(),
      S = place(q.at),
      z = q.z,
      teal = tint("port"),
      x = OUT + 1.1;
    const socket = group(
        mesh(box(1.15, 1.25, 1.1, 0.09), teal, [0, 0.63, 0]),
        mesh(box(0.06, 0.5, 0.5, 0.02), M.dark, [0.58, 0.72, 0]),
      ),
      plug = group(
        mesh(box(1.3, 0.8, 0.9, 0.12), M.shell, [0, 0.72, 0]),
        ...[-0.16, 0.16].map((k) => mesh(box(0.42, 0.08, 0.1, 0.02), M.rail, [-0.76, 0.72, k])),
        mesh(box(0.1, 0.84, 0.94, 0.03), teal, [-0.35, 0.72, 0]),
      ),
      thing = group(mesh(box(1.35, 1.35, 1.1, 0.1), M.shell, [0, 0.68, 0])),
      sg = sign(q.thing[0], q.thing[1], 0.42);
    sg.position.set(0, 0.74, 0.56);
    thing.add(sg);
    socket.position.set(x, 0, z);
    plug.position.set(x + 1.62, 0, z);
    thing.position.set(x + 3.5, 0, z);
    g.add(mesh(rod(0.06, 0.7, 14), teal, [x + 2.5, 0.72, z], [0, 0, Math.PI / 2]));
    const spare = group(
      mesh(box(0.8, 0.5, 0.6, 0.09), M.shade, [0, 0.27, 0]),
      mesh(box(0.07, 0.52, 0.62, 0.02), teal, [-0.2, 0.27, 0]),
    );
    spare.position.set(x + 1.62, 0, z + 1.35);
    g.add(socket, plug, thing, spare);
    // the pipe on the floor, from the station to the socket
    const Zp = S.z + FRONT + 1.35 + (q.id === "tools" ? 0.35 : 0),
      pipe = (x1, z1, x2, z2) =>
        mesh(box(Math.abs(x2 - x1) + 0.12, 0.06, Math.abs(z2 - z1) + 0.12, 0.02), teal, [
          (x1 + x2) / 2,
          0.04,
          (z1 + z2) / 2,
        ]);
    const xe = x - 0.5;
    g.add(
      pipe(S.x, S.z + FRONT + 0.6, S.x, Zp),
      pipe(S.x, Zp, xe - 0.6, Zp),
      pipe(xe - 0.6, Zp, xe - 0.6, z),
      pipe(xe - 0.6, z, xe, z),
    );
    g.q = q;
    this.ports.add(g);
    q.x = x;
  }
  show(steps) {
    for (const k of this.slots.values()) this.drop(k);
    this.slots.clear();
    this.steps = steps;
  }
  drop(q) {
    for (const c of [q.got, q.gives, q.work.g]) free(c);
  }
  slot(i) {
    if (this.slots.has(i)) return this.slots.get(i);
    const st = this.steps[i];
    if (!st) return null;
    const p = place(st.id),
      g = group();
    g.position.set(p.x, 0, p.z);
    const work = WORK[st.op.k](st.op);
    work.g.position.z = FRONT;
    g.add(work.g);
    const plan = st.state === "planned",
      put = (c, x) => {
        c.position.x = x;
        c.position.z = FRONT;
        g.add(c);
        return c;
      };
    const q = {
      i,
      p,
      g,
      got: put(cardOf(st.got, { dash: plan }), -GAP / 2),
      gives: put(cardOf(st.gives, { dash: plan }), GAP / 2),
      work,
      st,
    };
    this.scene.add(g);
    this.slots.set(i, q);
    return q;
  }
  badge(k, kind) {
    const key = `${k}${kind}`;
    if (!this.marks.has(key)) {
      const b = badge(kind);
      b.scale.setScalar(2);
      this.scene.add(b);
      this.marks.set(key, b);
    }
    return this.marks.get(key);
  }
  // One moment: at step i, t seconds into its work, having come from step `from` as far as `go`. zoom: 0 is one station, 1 the whole route.
  frame(i, t, { from = i, go = 1, zoom = 0, done = false } = {}) {
    const st = this.steps[i],
      P = place(st.id),
      F = place(this.steps[from]?.id ?? st.id),
      g = ease(go),
      small = this.stage.small,
      near = zoom < 0.5,
      state = new Map();
    this.steps.forEach((s, k) => {
      const id = s.id === "catch" ? "dispatch" : s.id,
        was = state.get(id);
      if (k > i && was) return;
      state.set(id, k === i && !done ? "now" : k <= i ? (s.ok && was !== "fail" ? "done" : "fail") : "todo");
    });
    const far = Math.hypot(P.x - F.x, P.z - F.z) > GAP * 1.2 && from !== i ? Math.sin(3.1416 * go) * 0.32 : 0,
      Zo = clamp(Math.max(zoom, far * (1 - zoom))),
      wide = Zo > 0.06;
    for (const [id, q] of this.at) {
      const v = state.get(id) ?? "skip";
      q.pad.material.color.set(near && !wide ? PADS.skip : PADS[v]);
      q.pad.visible = wide;
      q.m.visible = true;
      if (id !== st.id || zoom === 1) q.m.at(done || v === "done" || v === "fail" ? 1 : 0);
    }
    this.rows.forEach((r, k) => {
      r.visible = wide || k === P.r;
      r.more.visible = !wide;
      r.b.visible = wide;
    });
    this.far.visible = this.ports.visible = wide;
    for (const b of this.marks.values()) b.visible = false;
    if (Zo > 0.5)
      for (const [id, v] of state)
        if (v === "done" || v === "fail") {
          const q = this.at.get(id),
            planned = this.steps.some((s) => s.id === id && s.state === "planned"),
            b = this.badge(id, v === "fail" ? "bad" : planned ? "none" : "ok");
          b.visible = true;
          b.position.set(q.p.x + 1.15, q.m.h + 0.35, q.p.z + 0.45);
        }
    for (const [k, q] of this.slots)
      if (k !== i && k !== from) {
        this.drop(q);
        q.g.removeFromParent();
        this.slots.delete(k);
      }
    // the piece itself, as a blue box, when it is seen from far away
    const path =
        from === i
          ? [
              [P.x, P.z + FRONT],
              [P.x, P.z + FRONT],
            ]
          : route(this.steps[from].id, st.id),
      [px, pz] = along(path, g);
    this.piece.visible = Zo > 0.45;
    this.piece.position.set(px, 0, pz);
    for (const k of new Set([from, i])) {
      const q = this.slot(k);
      if (!q) continue;
      q.g.visible = Zo < 0.55;
      if (!q.g.visible) continue;
      this.work(q, k === i ? t : LENGTH, k === i, small, k === i ? go : 1 - go);
    }
    if (zoom === 1) this.at.get(st.id === "catch" ? "dispatch" : st.id).m.at(clamp(t / 1.2), undefined, st);
    // the camera: beside one station, or above them all
    const A = this.stage.cam.aspect,
      tall = !small && A < 2.5,
      need = small ? 3.5 : tall ? 9.6 : mix(8, 12.5, clamp((this.stage.W - 700) / 500)),
      h0 = Math.max(small ? 2.95 : 3.2, need / A),
      x0 = mix(F.x, P.x, g),
      z0 = mix(F.z, P.z, g),
      cy = small
        ? h0 > 4
          ? 1.35 + h0 * 0.06
          : h0 / 2 - 0.05
        : tall
          ? 1.45 + h0 * 0.05
          : 2.98 - h0 / 2 + Math.max(0, h0 - 3.2) * 0.3,
      e = ease(Zo),
      W = small ? 13 : 39.5,
      cx = small ? x0 : 15.0,
      cz = small ? z0 + 1.2 : 6.3;
    this.stage.look(mix(x0, cx, e), mix(cy, 0.2, e), mix(z0 + 0.6, cz, e), {
      w: mix(need, W, e),
      h: mix(h0, small ? 10 : 20.5, e),
      tilt: mix(0.06, 0.82, e),
    });
    this.stage.light(this.scene, mix(x0, 13.5, e), mix(z0, 7, e), Math.round(mix(9, 24, e)));
    this.stage.render(this.scene);
  }
  work(q, T0, me, small, seen) {
    const take = tween(T0, 0.25, 0.75),
      carry = tween(T0, 0.6, 1.25),
      w = seg(T0, 1.25, 4.1),
      made = tween(T0, 4.15, 4.75),
      a = q.work.a,
      begin = q.work.start;
    q.work.g.visible = true;
    q.work.at(w);
    if (T0 < 1.25) {
      const h = begin ? new T.Vector3(...begin) : a.position.clone(),
        s = new T.Vector3(-GAP / 2 + 0.1, q.got.position.y + q.got.markAt, 0.12);
      see(a, seg(T0, 0.45, 0.65));
      a.position.copy(s).lerp(h, carry);
      a.position.y += Math.sin(carry * 3.14) * 0.22;
      for (const c of q.work.g.children) if (c !== a) c.visible = false;
    }
    q.got.visible = !small && seen > 0.02;
    see(q.gives, made);
    if (small) q.gives.visible = false;
    q.gives.position.x = mix(GAP / 2 - 0.9, GAP / 2, made);
    q.got.position.x = -GAP / 2 - (me ? (1 - seen) * 1.2 : 0);
    const m = this.at.get(q.st.id === "catch" ? "dispatch" : q.st.id).m;
    m.at(T0 < 0.9 ? 0 : clamp(w + 0.001), q.work.hand(w), q.st);
    void take;
  }
  span() {
    const need = mix(8, 12.5, clamp((this.stage.W - 700) / 500)),
      h = Math.max(3.2, need / this.stage.cam.aspect);
    return (7.7 / (h * this.stage.cam.aspect)) * this.stage.W;
  }
}
