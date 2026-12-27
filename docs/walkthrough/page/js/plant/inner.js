// Any part, opened: it comes apart into its inner parts, in the order they run or are written. One shape for each kind of part, the same in every machine.
import { T, clamp, ease, mix } from "./stage.js";
import { group, mesh, box, rod } from "./shapes.js";
import { sign, M, tint } from "./machines.js";
const lit = new T.MeshStandardMaterial({ color: 0xdbe6fd, roughness: 0.6 });
const SHAPE = {
  plain: () => group(mesh(box(1.5, 0.7, 0.8, 0.08), M.shell, [0, 0.35, 0])),
  switch: () => {
    const l = mesh(rod(0.05, 0.6, 14), tint("station"), [0.34, 0.86, 0.05], [0, 0, -0.6]);
    return group(
      mesh(box(1.5, 0.5, 0.8, 0.08), M.shell, [0, 0.25, 0]),
      mesh(box(0.7, 0.06, 0.1, 0.02), M.dark, [-0.35, 0.54, 0]),
      mesh(box(0.62, 0.06, 0.1, 0.02), M.rail, [0.28, 0.54, 0.18], [0, -0.45, 0]),
      mesh(box(0.62, 0.06, 0.1, 0.02), M.rail, [0.28, 0.54, -0.18], [0, 0.45, 0]),
      l,
    );
  },
  loop: () => {
    const r = mesh(new T.TorusGeometry(0.5, 0.09, 14, 48), tint("station"), [0, 0.62, 0], [Math.PI / 2 - 0.35, 0, 0]),
      b = mesh(new T.SphereGeometry(0.13, 20, 14), M.blue, [0.5, 0.62, 0]),
      g = group(mesh(box(1.5, 0.36, 0.95, 0.08), M.shell, [0, 0.18, 0]), r, b);
    g.move = (t) => {
      const a = t * 1.6;
      b.position.set(Math.cos(a) * 0.5, 0.62 + Math.sin(a) * 0.17, Math.sin(a) * 0.47);
    };
    return g;
  },
  lock: () =>
    group(
      mesh(box(1.5, 0.3, 0.8, 0.07), M.shell, [0, 0.15, 0]),
      mesh(box(0.14, 0.95, 0.2, 0.04), tint("storage"), [-0.55, 0.62, 0]),
      mesh(box(0.14, 0.95, 0.2, 0.04), tint("storage"), [0.55, 0.62, 0]),
      mesh(box(1.0, 0.1, 0.1, 0.03), M.dark, [0, 0.68, 0]),
    ),
  clock: () => {
    const f = group(
        mesh(rod(0.48, 0.14, 44), M.shell, [0, 0, 0], [Math.PI / 2, 0, 0]),
        mesh(new T.TorusGeometry(0.46, 0.05, 12, 44), tint("port"), [0, 0, 0.05]),
      ),
      hand = mesh(box(0.05, 0.36, 0.03, 0.01), M.dark, [0, 0.16, 0.1]),
      pin = group(hand);
    f.add(pin);
    f.position.set(0, 0.78, 0);
    const g = group(mesh(box(1.5, 0.3, 0.8, 0.07), M.shell, [0, 0.15, 0]), f);
    g.move = (t) => {
      pin.rotation.z = -t * 0.9;
    };
    return g;
  },
  tank: () =>
    group(
      mesh(rod(0.52, 0.78, 40), tint("storage"), [0, 0.4, 0]),
      mesh(rod(0.55, 0.08, 40), M.shell, [0, 0.8, 0]),
      mesh(rod(0.55, 0.08, 40), M.shell, [0, 0.06, 0]),
    ),
  exit: () =>
    group(
      mesh(box(1.0, 0.42, 0.7, 0.07), M.shell, [-0.2, 0.21, 0]),
      mesh(new T.ConeGeometry(0.46, 0.55, 4), tint("station"), [0.52, 0.26, 0], [0, 0, -Math.PI / 2]),
    ),
  stop: () =>
    group(
      mesh(box(1.5, 0.3, 0.8, 0.07), M.shell, [0, 0.15, 0]),
      mesh(rod(0.44, 0.12, 8), new T.MeshStandardMaterial({ color: 0xb9c1ce }), [0, 0.72, 0], [Math.PI / 2, 0.39, 0]),
    ),
  net: () => {
    const g = group(mesh(box(1.5, 0.3, 0.8, 0.07), M.shell, [0, 0.15, 0]));
    for (let i = 0; i < 6; i++)
      g.add(
        mesh(box(0.025, 0.02, 0.8, 0.005, 1), M.rail, [-0.62 + i * 0.25, 0.5 - Math.sin((i / 5) * 3.14) * 0.14, 0]),
      );
    for (let i = 0; i < 4; i++) g.add(mesh(box(1.3, 0.02, 0.025, 0.005, 1), M.rail, [0, 0.44, -0.36 + i * 0.24]));
    return g;
  },
  folder: () =>
    group(
      mesh(box(1.5, 0.75, 0.75, 0.05), M.shell, [0, 0.38, 0]),
      mesh(box(0.6, 0.12, 0.75, 0.03), tint("storage"), [-0.42, 0.8, 0]),
    ),
  sheet: () =>
    group(
      mesh(box(0.95, 1.05, 0.06, 0.02), M.shell, [0, 0.58, 0], [-0.2, 0, 0]),
      ...[0, 1, 2, 3].map((i) =>
        mesh(
          box(0.6 - (i % 2) * 0.16, 0.04, 0.01, 0.003, 1),
          M.rail,
          [-0.08, 0.86 - i * 0.17, 0.09 + (i - 1.5) * -0.0344 + 0.0],
          [-0.2, 0, 0],
          false,
        ),
      ),
    ),
  port: () =>
    group(
      mesh(box(1.3, 0.8, 0.8, 0.08), tint("port"), [0, 0.4, 0]),
      ...[-0.18, 0.18].map((k) => mesh(box(0.1, 0.28, 0.03, 0.01), M.dark, [k, 0.42, 0.41])),
    ),
  plug: () =>
    group(
      mesh(box(1.1, 0.62, 0.7, 0.1), M.shell, [0.12, 0.42, 0]),
      mesh(box(0.1, 0.66, 0.74, 0.02), tint("port"), [-0.3, 0.42, 0]),
      ...[-0.15, 0.15].map((k) => mesh(box(0.4, 0.07, 0.1, 0.02), M.rail, [-0.68, 0.42, k])),
    ),
};
export const shapeOf = (n) =>
  n.kind === "block"
    ? ({
        if: "switch",
        loop: "loop",
        lock: "lock",
        clock: "clock",
        return: "exit",
        raise: "stop",
        next: "exit",
        try: "net",
        catch: "net",
        state: "tank",
        with: "folder",
        else: "folder",
        end: "folder",
        def: "plain",
      }[n.b.k] ?? "plain")
    : n.port
      ? "port"
      : n.fits
        ? "plug"
        : ({
            state: "tank",
            table: "tank",
            folder: "folder",
            dept: "folder",
            module: "sheet",
            testfile: "sheet",
            test: "sheet",
            paper: "sheet",
            rule: "sheet",
            field: "sheet",
            contract: "sheet",
            setting: "clock",
            gap: "stop",
            function: "plain",
            flow: "loop",
            loop: "loop",
          }[n.kind] ?? "plain");
export class Inner {
  constructor(stage) {
    this.stage = stage;
    this.scene = stage.scene();
    this.list = [];
    this.items = [];
    this.links = group();
    this.scene.add(this.links);
    this.spot = new Map();
  }
  // items: [{ id, shape, icon, kind, ran, planned }], order: whether they run one after the other
  open(items, order, cols) {
    for (const g of this.list) {
      g.removeFromParent();
      g.traverse((o) => {
        if (o.geometry) o.geometry.dispose?.();
      });
    }
    this.links.clear();
    this.items = items;
    this.cols = cols;
    const GX = 2.7,
      GZ = 3.5,
      rows = Math.ceil(items.length / cols);
    this.rows = rows;
    this.spot.clear();
    this.list = items.map((q, i) => {
      const r = Math.floor(i / cols),
        inRow = Math.min(cols, items.length - r * cols),
        c = i % cols,
        x = (c - (Math.min(cols, items.length) - 1) / 2) * GX,
        z = (r - (rows - 1) / 2) * GZ,
        g = SHAPE[q.shape]();
      void inRow;
      if (q.ran) g.add(mesh(box(1.9, 0.05, 1.35, 0.04), lit, [0, 0.025, 0]));
      if (["plain", "folder"].includes(q.shape) && q.icon) {
        const sg = sign(q.icon, q.kind, 0.24, q.planned);
        sg.position.set(0, 0.36, 0.43);
        g.add(sg);
      }
      g.to = new T.Vector3(x, 0, z);
      this.scene.add(g);
      this.spot.set(q.id, new T.Vector3(x, 0, z + 0.62));
      return g;
    });
    if (order)
      for (let i = 1; i < items.length; i++) {
        const a = this.list[i - 1].to,
          b = this.list[i].to,
          m = M.rail;
        if (a.z === b.z)
          this.links.add(
            mesh(box(b.x - a.x - 1.75, 0.05, 0.09, 0.01), m, [(a.x + b.x) / 2, 0.06, a.z], [0, 0, 0], false),
            mesh(new T.ConeGeometry(0.11, 0.2, 3), m, [b.x - 0.95, 0.07, a.z], [Math.PI / 2, 0, -Math.PI / 2], false),
          );
        else {
          const zm = (a.z + b.z) / 2 + 0.18,
            x1 = a.x + 1.15,
            x2 = b.x - 1.15;
          for (const [x, z, w, d] of [
            [a.x + 1.0, a.z, 0.36, 0.09],
            [x1, (a.z + zm) / 2, 0.09, zm - a.z + 0.09],
            [(x1 + x2) / 2, zm, x1 - x2 + 0.09, 0.09],
            [x2, (zm + b.z) / 2, 0.09, b.z - zm + 0.09],
            [b.x - 1.0, b.z, 0.3, 0.09],
          ])
            this.links.add(mesh(box(w, 0.05, d, 0.01), m, [x, 0.06, z], [0, 0, 0], false));
        }
      }
    this.w = Math.min(cols, Math.max(items.length, 2)) * GX + 0.5;
    this.d = rows * GZ;
  }
  // out: 0 is closed, all parts in the middle; 1 is apart. now: the part where the work is.
  frame(out, t, { now = -1 } = {}) {
    const e = ease(clamp(out));
    this.links.visible = e > 0.97;
    this.list.forEach((g, i) => {
      g.position.copy(g.to).multiplyScalar(e);
      g.position.y = Math.sin(e * 3.1416) * 0.6 + (i === now ? 0.22 : 0);
      g.scale.setScalar(mix(0.35, i === now ? 1.12 : 1, e));
      g.children[0] && g.move?.(t);
    });
    const st = this.stage;
    st.look(0, 0.25, 0.1, { w: this.w, h: Math.max(4.6, this.d * 0.84 + 2.2), tilt: 0.8 });
    st.light(this.scene, 0, 0, Math.max(6, Math.ceil(Math.max(this.w, this.d) * 0.6)));
    st.render(this.scene);
  }
}
