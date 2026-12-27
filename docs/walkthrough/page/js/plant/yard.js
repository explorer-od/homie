// The whole plant from above: twelve areas, one for each department, with their machines on them, and the ways that work takes between them.
import { T, clamp, ease, mix } from "./stage.js";
import { group, mesh, box, rod } from "./shapes.js";
import { sign, M, tint } from "./machines.js";
const CW = 7.2,
  CH = 5.1; // one area
export const YARD = {
  household: [0, 0],
  front: [1, 0],
  understanding: [2, 0],
  library: [3, 0],
  announcements: [0, 1],
  administration: [1, 1],
  permissions: [2, 1],
  operations: [3, 1],
  papers: [0, 2],
  inspectors: [1, 2],
  records: [2, 2],
  outside: [3, 2],
};
const at = (d) => {
  const [c, r] = YARD[d];
  return [(c - 1.5) * CW, (r - 1) * CH];
};
const EDGE = { household: 0x6a45d1, papers: 0x8a94a6, inspectors: 0x8a94a6, records: 0x7a5230, outside: 0xa92c83 };
export class Yard {
  constructor(stage, plant) {
    this.stage = stage;
    const s = (this.scene = stage.scene());
    this.spot = new Map();
    this.slab = {};
    this.box = {};
    this.plant = plant;
    plant.depts.forEach((d) => {
      const [x, z] = at(d.id),
        m = new T.MeshStandardMaterial({ color: 0xffffff, roughness: 0.8 }),
        g = group(
          mesh(box(CW - 0.7, 0.1, CH - 0.7, 0.05), m, [0, 0.05, 0]),
          mesh(box(CW - 0.7, 0.13, 0.12, 0.03), new T.MeshStandardMaterial({ color: EDGE[d.id] ?? 0x1f3f77 }), [
            0,
            0.06,
            -(CH - 0.7) / 2 + 0.06,
          ]),
        );
      g.position.set(x, 0, z);
      g.mat = m;
      s.add(g);
      this.slab[d.id] = g;
      const own = plant.machines.filter((q) => q.dept === d.id),
        n = own.length,
        per = n > 3 ? Math.ceil(n / 2) : n;
      this.spot.set(`D:${d.id}`, new T.Vector3(x, 0.15, z - (CH - 0.7) / 2 + 0.55));
      own.forEach((q, k) => {
        const row = Math.floor(k / Math.max(1, per)),
          inRow = row ? n - per : per,
          X = x + ((k % Math.max(1, per)) - (inRow - 1) / 2) * 2.0,
          Z = z + 0.62 + (n > 3 ? (row - 0.5) * 1.75 : 0.15),
          h = q.planned ? 0.85 : 1.05,
          g = group(
            mesh(box(1.05, h, 0.72, 0.08), q.planned ? M.plan : M.shell, [0, h / 2 + 0.1, 0]),
            mesh(box(1.07, 0.07, 0.74, 0.02), q.planned ? M.shade : tint(q.kind), [0, h + 0.02, 0]),
          ),
          sg = sign(q.icon, q.kind === "plan" ? "station" : q.kind, 0.32, q.planned);
        sg.position.set(0, h * 0.55 + 0.12, 0.38);
        g.add(sg);
        g.base = 1.18;
        g.position.set(X, 0, Z);
        s.add(g);
        this.box[q.id] = g;
        this.spot.set(`x:${q.id}`, new T.Vector3(X, h + 0.35, Z));
      });
    });
    {
      const [x, z] = at("papers");
      for (let i = 0; i < 3; i++)
        for (let k = 0; k < 2 + i; k++)
          s.add(
            mesh(
              box(0.9, 0.07, 1.15, 0.015),
              k % 2 ? M.shade : M.shell,
              [x + (i - 1) * 1.7, 0.14 + k * 0.08, z + 0.5],
              [0, 0.06 * (k % 3) - 0.05, 0],
            ),
          );
    }
    this.ways = new Map();
    this.pulse = mesh(new T.SphereGeometry(0.17, 24, 18), M.blue);
    this.pulse.visible = false;
    s.add(this.pulse);
    this.D = 0;
    this.home = [0, 0, 0];
  }
  way(f) {
    if (this.ways.has(f.id)) return this.ways.get(f.id);
    const g = group(),
      mat = new T.MeshBasicMaterial({
        color: {
          request: 0x1f4fd8,
          job: 0x0a7285,
          yes: 0x935200,
          undo: 0x7a5230,
          grow: 0x6a45d1,
          fail: 0xbd2b1f,
          start: 0x566176,
        }[f.id],
        transparent: true,
        opacity: 0.2,
        depthWrite: false,
      }),
      hot = mat.clone(),
      C = [];
    hot.opacity = 1;
    const tubes = [];
    f.edges.forEach(([a, b]) => {
      const A = this.box[a]?.position,
        B = this.box[b]?.position;
      if (!A || !B) {
        tubes.push(null);
        return C.push(null);
      }
      const c = this.curve(A, B, a === b);
      C.push(c);
      const t = mesh(new T.TubeGeometry(c, 26, 0.045, 6), mat, [0, 0, 0], [0, 0, 0], false);
      tubes.push(t);
      g.add(t);
    });
    g.curves = C;
    g.hot = (k) => tubes.forEach((t, i) => t && (t.material = i === k ? hot : mat));
    this.scene.add(g);
    this.ways.set(f.id, g);
    return g;
  }
  curve(A, B, self) {
    const a = new T.Vector3(A.x, 1.3, A.z),
      b = new T.Vector3(B.x + (self ? 0.01 : 0), 1.3, B.z),
      d = self ? 0.5 : a.distanceTo(b),
      m = a.clone().lerp(b, 0.5);
    m.y += 0.35 + d * 0.13;
    return new T.QuadraticBezierCurve3(a, m, b);
  }
  // on: which ways are drawn; now: the way and the edge where the work is; near: the department we've come close to.
  frame({ on = [], now = null, u = 0, near = null, zoom = 0, lit = null } = {}) {
    for (const [id, g] of this.ways) ((g.visible = on.includes(id)), g.hot(now?.f.id === id ? now.k : -1));
    this.pulse.visible = false;
    if (now) {
      const c = this.way(now.f).curves[now.k];
      if (c) {
        this.pulse.visible = true;
        this.pulse.position.copy(c.getPoint(ease(clamp(u))));
      }
    }
    for (const [d, g] of Object.entries(this.slab)) g.mat.color.set(near === d ? 0xeef3fe : 0xffffff);
    for (const [id, g] of Object.entries(this.box)) {
      const k = !lit || lit.has(id) ? 1 : 0.72;
      g.scale.setScalar(k * g.base);
    }
    const st = this.stage,
      small = st.small,
      D = ease(clamp(zoom)),
      [nx, nz] = near ? at(near) : [0, 0],
      w = small ? 15.5 : 4 * CW + 3.6,
      h = small ? 9.5 : 3 * CH * 0.8 + 3.2,
      wn = 9.4;
    st.look(
      mix(small ? (this.sx ?? 0) : 0, nx, D),
      mix(0.3, 0.7, D),
      mix(small ? (this.sz ?? 0) : -0.75, nz - 0.55, D),
      { w: mix(w, small ? 6.6 : wn, D), h: mix(h, 6.6, D), tilt: mix(0.88, 0.8, D) },
    );
    st.light(this.scene, mix(0, nx, D), mix(0, nz, D), Math.round(mix(17, 8, D)));
    st.render(this.scene);
  }
  free() {
    for (const g of this.ways.values()) g.traverse((o) => o.geometry?.dispose?.());
  }
}
