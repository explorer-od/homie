// The job loop as a real loop: a way in, a round belt with four machines, and a way out. The counter in the middle shows the round.
import { T, clamp, ease, mix } from "./stage.js";
import { group, mesh, box, rod } from "./shapes.js";
import { sign, M, tint, belt } from "./machines.js";
import { TOP } from "./paper.js";
const R = 3.3,
  A = { thinker: -Math.PI / 2, cases: 0, officer: Math.PI / 2, operator: Math.PI }; // where each stands on the ring
export const RING = {
  interpreter: [-14.0, 0],
  accountant: [-10.4, 0],
  librarian: [-6.9, 0],
  thinker: [0, -R],
  cases: [R, 0],
  officer: [0, R],
  operator: [-R, 0],
  settle: [6.9, 0],
  wordsmith: [10.4, 0],
  phone: [6.9, 3.4],
  gone: [6.9, 3.4],
};
const ICONS = {
  interpreter: ["scan", "station"],
  accountant: ["money", "station"],
  librarian: ["shelf", "station"],
  thinker: ["engine", "port"],
  cases: ["gear", "station"],
  officer: ["stamp", "station"],
  operator: ["arm", "station"],
  settle: ["money", "station"],
  wordsmith: ["pen", "station"],
  phone: ["phone", "people"],
};
const OUTER = 1.35;
export class Ring {
  constructor(stage) {
    this.stage = stage;
    const s = (this.scene = stage.scene());
    this.m = {};
    const top = mesh(new T.TorusGeometry(R, 0.42, 4, 96), M.belt, [0, TOP - 0.05, 0], [Math.PI / 2, 0, 0]);
    top.scale.z = 0.16;
    const rim = mesh(new T.TorusGeometry(R, 0.52, 4, 96), M.shell, [0, TOP - 0.2, 0], [Math.PI / 2, 0, 0]);
    rim.scale.z = 0.3;
    s.add(top, rim);
    for (let i = 0; i < 10; i++) {
      const a = (i / 10) * 6.283;
      s.add(
        mesh(box(0.14, TOP - 0.3, 0.5, 0.03), M.shade, [Math.cos(a) * R, (TOP - 0.3) / 2, Math.sin(a) * R], [0, -a, 0]),
      );
    }
    const inB = belt(12.2, 0.8),
      outB = belt(9.2, 0.8),
      side = belt(3.4, 0.8);
    inB.position.set(-9.6, 0, 0);
    outB.position.set(8.2, 0, 0);
    side.rotation.y = Math.PI / 2;
    side.position.set(6.9, -0.01, 1.9);
    s.add(inB, outB, side);
    // the short way for known phrases, straight past the ring
    const by = belt(26.5, 0.55);
    by.position.set(-0.6, -0.02, -7.0);
    const b1 = belt(7, 0.55);
    b1.rotation.y = Math.PI / 2;
    b1.position.set(-14, -0.03, -3.5);
    const b2 = belt(7, 0.55);
    b2.rotation.y = Math.PI / 2;
    b2.position.set(12.4, -0.03, -3.5);
    s.add(by, b1, b2);
    this.by = [by, b1, b2];
    for (const [id, [x, z]] of Object.entries(RING)) {
      if (!ICONS[id]) continue;
      const [ic, k] = ICONS[id],
        ring = id in A,
        a = A[id],
        X = ring ? Math.cos(a) * (R + OUTER) : x,
        Z = ring ? Math.sin(a) * (R + OUTER) : z - (id === "phone" ? -1.2 : 1.0),
        g = group(
          mesh(box(1.7, 1.75, 0.8, 0.09), M.shell, [0, 0.88, 0]),
          mesh(box(1.72, 0.08, 0.82, 0.02), tint(k), [0, 1.72, 0]),
        ),
        sg = sign(ic, k, 0.44);
      sg.position.set(0, 1.12, 0.42);
      g.add(sg);
      g.position.set(X, 0, Z);
      s.add(g);
      this.m[id] = g;
    }
    this.piece = mesh(box(0.62, 0.42, 0.62, 0.07), M.blue);
    s.add(this.piece);
    this.dots = [0, 1, 2, 3, 4, 5].map((i) => {
      const m = new T.MeshBasicMaterial({ color: 0xd5dbe5 }),
        d = mesh(rod(0.2, 0.06, 28), m, [(i - 2.5) * 0.56, 0.06, 0.95], [0, 0, 0], false);
      d.mat = m;
      s.add(d);
      return d;
    });
    this.hub = new T.Vector3(0, 0.4, 0);
  }
  pos(id) {
    const [x, z] = RING[id === "gone" ? "settle" : id] ?? RING.cases;
    return new T.Vector3(x, TOP + 0.26, id === "phone" ? 3.0 : z);
  }
  spotOf(id) {
    const g = this.m[id];
    return g ? new T.Vector3(g.position.x, 2.15, g.position.z) : null;
  }
  // The way between two stops: round the ring in its own direction, or along the belts.
  between(a, b, u) {
    if (a in A && b in A) {
      let p = A[a],
        q = A[b];
      while (q <= p) q += 6.2832;
      if (a === b) return this.pos(a);
      const k = mix(p, q, u);
      return new T.Vector3(Math.cos(k) * R, TOP + 0.26, Math.sin(k) * R);
    }
    if (b in A && !(a in A)) {
      const P = [this.pos(a), new T.Vector3(-R, TOP + 0.26, 0)];
      if (u < 0.4) return P[0].lerp(P[1], u / 0.4);
      const k = mix(Math.PI, A[b] + (A[b] < Math.PI && A[b] <= Math.PI ? 6.2832 : 0), (u - 0.4) / 0.6);
      return new T.Vector3(Math.cos(k) * R, TOP + 0.26, Math.sin(k) * R);
    }
    if (a in A && !(b in A)) {
      let p = A[a],
        q = 0;
      while (q < p) q += 6.2832;
      const d = q - p;
      if (u < 0.5 && d > 0.01) {
        const k = mix(p, q, u / 0.5);
        return new T.Vector3(Math.cos(k) * R, TOP + 0.26, Math.sin(k) * R);
      }
      const v = d > 0.01 ? (u - 0.5) / 0.5 : u,
        e = new T.Vector3(R, TOP + 0.26, 0),
        t = this.pos(b);
      if (b === "phone") {
        const c = new T.Vector3(6.9, TOP + 0.26, 0);
        return v < 0.5 ? e.lerp(c, v * 2) : c.lerp(t, v * 2 - 1);
      }
      return e.lerp(t, v);
    }
    return this.pos(a).lerp(this.pos(b), u);
  }
  frame({ from, to, go = 1, t = 0, round = 0, max = 6, close = 0 } = {}) {
    const p = this.between(from ?? to, to, ease(clamp(go)));
    this.piece.position.copy(p);
    for (const [id, g] of Object.entries(this.m)) {
      const on = id === to && go >= 1;
      g.scale.setScalar(on ? 1 + 0.07 * Math.min(1, t * 3) : 1);
    }
    this.dots.forEach((d, i) => {
      d.mat.color.set(i < round - 1 ? 0x7d9aec : i === round - 1 ? 0x1f4fd8 : 0xd5dbe5);
      d.visible = i < max;
    });
    const st = this.stage,
      small = st.small,
      D = ease(clamp(close)),
      w = small ? 11 : 31,
      g = this.m[to]?.position ?? p,
      cx = small ? clamp((p.x + 12) / 24) * 22 - 11 : -0.8;
    st.look(mix(cx, g.x, D), mix(0.5, 1, D), mix(small ? 0 : -1.5, g.z, D), {
      w: mix(w, 6, D),
      h: mix(small ? 9.6 : 12.4, 3.4, D),
      tilt: mix(0.74, 0.35, D),
    });
    st.light(this.scene, cx, 0, small ? 10 : 18);
    st.render(this.scene);
  }
}
