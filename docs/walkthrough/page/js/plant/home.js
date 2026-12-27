// The home from above: four rooms, four patches, the people who live there, their phones, and the small computer that homie runs on.
import { T, clamp, ease, mix } from "./stage.js";
import { group, mesh, box, rod, seg } from "./shapes.js";
import { Figure } from "./people.js";
import { sign, M, tint } from "./machines.js";
import { KIND } from "./icons.js";
import { along } from "./line.js";

export const NAMES = { asha: "Asha", ravi: "Ravi", meera: "Meera", guest: "A guest" };
// Where everything is. x to the right, z towards us.
export const PATCH = {
  bathroom: { x: -6.2, y: 1.45, z: -4.55, face: 0, name: "Bathroom patch", say: "a speaker with a light" },
  nightstand: { x: 5.1, y: 0.98, z: -3.9, face: 0, name: "Nightstand patch", say: "a dock with a small screen" },
  kitchen: { x: -4.3, y: 1.28, z: 1.0, face: 0, name: "Kitchen patch", say: "a scale stand with a screen" },
  fridge: { x: -8.05, y: 1.62, z: 1.72, face: 0, name: "Fridge patch", say: "a list on the door" },
};
export const HUB = { x: 3.1, y: 1.05, z: 1.35 },
  PHONES = {
    asha: { x: 7.4, y: 0.82, z: 3.6, name: "Asha's phone" },
    ravi: { x: 6.3, y: 0.82, z: 4.0, name: "Ravi's phone" },
  };
export const SPOT = {
  bathroom: [-5.35, -2.95, 2.72],
  nightstand: [4.0, -2.45, 0.75],
  kitchen: [-3.35, 2.75, -2.75],
  fridge: [-6.95, 3.3, -2.4],
  sofa: [6.6, 2.5, 0.2],
  hall: [0.4, 3.4, 0.4],
  phone: [5.5, 3.2, 0.9],
  sofa2: [8.4, 2.6, -0.3],
  outside: [0.2, 4.3, 0],
};
export const HOMEBASE = { asha: "sofa", ravi: "hall", meera: "sofa2" },
  SHOP = { x: 11.4, y: 1, z: 1.6 };
const WALL = 0.95,
  white = M.shell,
  soft = M.shade,
  wood = new T.MeshStandardMaterial({ color: 0xd9cbb8, roughness: 0.8 }),
  water = new T.MeshStandardMaterial({ color: 0xdfe9f2, roughness: 0.3 });
const put = (w, h, d, x, y, z, mat = white, r = 0.06) => mesh(box(w, h, d, r), mat, [x, y + h / 2, z]);
function furniture() {
  const g = group(),
    wall = (x1, z1, x2, z2) =>
      g.add(
        put(Math.abs(x2 - x1) + 0.16, WALL, Math.abs(z2 - z1) + 0.16, (x1 + x2) / 2, 0.06, (z1 + z2) / 2, soft, 0.04),
      );
  g.add(mesh(box(19, 0.12, 11.6, 0.05), white, [0, 0.0, 0]));
  wall(-9.4, -5.7, 9.4, -5.7);
  wall(-9.4, -5.7, -9.4, 5.7);
  wall(9.4, -5.7, 9.4, 5.7);
  wall(-1.6, -5.7, -1.6, -1.5);
  wall(-9.4, -0.5, -6.6, -0.5);
  wall(-4.4, -0.5, -1.6, -0.5);
  wall(-1.6, 0.9, -1.6, 5.7);
  wall(1.9, -0.5, 3.0, -0.5);
  wall(5.2, -0.5, 9.4, -0.5);
  wall(1.9, -5.7, 1.9, -0.5);
  // bathroom
  g.add(
    put(3.1, 0.85, 1.3, -7.6, 0.06, -2.0),
    put(2.7, 0.06, 0.95, -7.6, 0.86, -2.0, water, 0.03),
    put(2.6, 1.0, 0.85, -5.6, 0.06, -5.05, wood),
    mesh(rod(0.42, 0.08, 40), water, [-4.95, 1.1, -5.0]),
    put(1.1, 0.7, 0.9, -2.6, 0.06, -5.0),
  );
  // kitchen, with the fridge
  g.add(
    put(1.55, 2.35, 1.2, -8.35, 0.06, 0.55),
    mesh(box(1.5, 0.03, 0.02, 0.005), M.rail, [-8.35, 1.05, 1.16]),
    put(4.6, 1.0, 0.95, -4.5, 0.06, 0.45, wood),
    put(4.6, 0.06, 1.0, -4.5, 1.05, 0.45),
    put(2.4, 0.86, 1.3, -5.4, 0.06, 4.4, wood),
  );
  // bedroom
  g.add(
    put(2.6, 0.6, 3.6, 7.2, 0.06, -3.6),
    put(2.4, 0.16, 2.4, 7.2, 0.64, -3.0, water),
    put(1.9, 0.2, 0.7, 7.2, 0.64, -4.9),
    put(0.95, 0.75, 0.85, 5.1, 0.06, -4.2, wood),
  );
  // living room
  g.add(
    put(3.0, 0.95, 0.9, HUB.x, 0.06, 0.45 + 0.4, wood),
    put(3.2, 0.55, 1.2, 7.1, 0.06, 5.0),
    put(3.2, 0.95, 0.35, 7.1, 0.06, 5.5),
    put(2.4, 0.6, 1.0, 6.9, 0.06, 3.7, wood),
  );
  return g;
}
export function device(id) {
  const v = tint("device"),
    g = group(),
    scr = new T.MeshBasicMaterial({ color: 0xffffff }),
    lamp = new T.MeshBasicMaterial({ color: 0xc8cfdb }),
    ring = (r, x, y, z) => mesh(new T.TorusGeometry(r, 0.05, 14, 44), lamp, [x, y, z]);
  if (id === "bathroom")
    (g.add(mesh(rod(0.42, 0.24, 48), v, [0, 0, 0], [Math.PI / 2 - 0.5, 0, 0]), ring(0.3, 0, 0.07, 0.13)),
      (g.children.at(-1).rotation.x = -0.5));
  if (id === "kitchen")
    g.add(
      mesh(box(1.15, 0.16, 0.9, 0.05), v, [0, -0.1, 0]),
      mesh(rod(0.4, 0.07, 40), white, [0.12, 0.03, -0.02]),
      mesh(box(0.95, 0.62, 0.08, 0.04), v, [0, 0.33, -0.5], [-0.3, 0, 0]),
      mesh(new T.PlaneGeometry(0.8, 0.47), scr, [0, 0.35, -0.45], [-0.3, 0, 0], false),
    );
  if (id === "fridge")
    g.add(
      mesh(box(0.95, 1.05, 0.1, 0.05), v, [0, 0, -0.5]),
      mesh(new T.PlaneGeometry(0.78, 0.82), scr, [0, 0.04, -0.44], [0, 0, 0], false),
    );
  if (id === "nightstand")
    g.add(
      mesh(box(0.8, 0.16, 0.6, 0.06), v, [0, -0.06, 0]),
      mesh(box(0.7, 0.5, 0.08, 0.04), v, [0, 0.24, -0.16], [-0.35, 0, 0]),
      mesh(new T.PlaneGeometry(0.56, 0.36), scr, [0, 0.26, -0.11], [-0.35, 0, 0], false),
    );
  g.lamp = lamp;
  g.scr = scr;
  return g;
}
const LAMP = { ok: 0x35c281, ask: 0xf0a53a, error: 0xe5675b };
export class Home {
  constructor(stage) {
    this.stage = stage;
    const s = (this.scene = stage.scene());
    s.add(furniture());
    this.dev = {};
    this.ways = {};
    this.pads = {};
    for (const [id, p] of Object.entries(PATCH)) {
      const d = device(id);
      d.position.set(p.x, p.y, p.z);
      s.add(d);
      this.dev[id] = d;
      this.ways[id] = {
        bathroom: [
          [p.x, p.z + 0.9],
          [p.x, -1.0],
          [-2.6, -1.0],
          [-0.4, -1.0],
          [-0.4, 0.3],
          [HUB.x - 0.9, 0.3],
          [HUB.x - 0.3, HUB.z],
        ],
        nightstand: [
          [p.x, p.z + 0.7],
          [p.x, -1.6],
          [4.1, -1.6],
          [4.1, 0.3],
          [HUB.x + 0.3, HUB.z],
        ],
        kitchen: [
          [p.x + 0.4, 1.3],
          [p.x + 0.4, 1.9],
          [-2.6, 1.9],
          [-2.6, -0.1],
          [-0.4, -0.1],
          [-0.4, 0.3],
          [HUB.x - 0.9, 0.3],
          [HUB.x - 0.3, HUB.z],
        ],
        fridge: [
          [p.x, 1.6],
          [p.x, 2.3],
          [-2.2, 2.3],
          [-2.2, 0.1],
          [-0.1, 0.1],
          [HUB.x - 0.9, 0.6],
          [HUB.x - 0.3, HUB.z],
        ],
      }[id];
    }
    for (const [id, q] of Object.entries(PHONES)) {
      const g = group(
        mesh(box(0.42, 0.06, 0.8, 0.03), tint("people")),
        mesh(
          new T.PlaneGeometry(0.34, 0.66),
          new T.MeshBasicMaterial({ color: 0xffffff }),
          [0, 0.036, 0],
          [-Math.PI / 2, 0, 0],
          false,
        ),
      );
      g.position.set(q.x, q.y - 0.08, q.z);
      g.rotation.y = 0.3;
      s.add(g);
      this.ways[`phone-${id}`] = [
        [q.x, q.z - 0.3],
        [q.x, 2.0],
        [HUB.x + 0.5, HUB.z + 0.3],
      ];
    }
    this.ways.tool = [
      [SHOP.x - 0.8, SHOP.z],
      [HUB.x + 0.9, SHOP.z],
    ];
    const shop = group(mesh(box(1.3, 1.1, 1.0, 0.1), tint("outside"), [0, 0.55, 0])),
      ss = sign("tools", "outside", 0.36);
    ss.position.set(0, 0.62, 0.52);
    shop.add(ss);
    shop.position.set(SHOP.x, 0, SHOP.z - 0.3);
    s.add(shop);
    // homie's computer
    const hub = (this.hub = group(mesh(box(1.15, 0.72, 0.8, 0.1), tint("station"), [0, 0.36, 0])));
    const sg = sign("home", "station", 0.3);
    sg.position.set(0, 0.36, 0.4);
    hub.add(sg);
    hub.position.set(HUB.x, 1.0, HUB.z - 0.35);
    s.add(hub);
    // the lines between them, on the floor
    this.lines = {};
    for (const [id, W] of Object.entries(this.ways)) {
      const m = new T.MeshBasicMaterial({ color: 0xc3ccda }),
        g = group();
      for (let i = 1; i < W.length; i++) {
        const [x1, z1] = W[i - 1],
          [x2, z2] = W[i],
          l = Math.hypot(x2 - x1, z2 - z1),
          b = mesh(
            new T.PlaneGeometry(l + 0.07, id in PATCH ? 0.09 : 0.05),
            m,
            [(x1 + x2) / 2, 0.075, (z1 + z2) / 2],
            [-Math.PI / 2, 0, 0],
            false,
          );
        b.rotation.z = -Math.atan2(z2 - z1, x2 - x1);
        g.add(b);
      }
      g.mat = m;
      s.add(g);
      this.lines[id] = g;
    }
    this.people = {};
    for (const id of Object.keys(NAMES)) {
      this.people[id] = new Figure(id, { scale: 1.02 });
      s.add(this.people[id].group);
    }
    this.bits = [0, 1, 2, 3].map(() => {
      const b = mesh(box(0.42, 0.3, 0.42, 0.07), M.blue);
      b.visible = false;
      s.add(b);
      return b;
    });
    this.grey = new T.MeshStandardMaterial({ color: 0xc9d0dc });
  }
  // One moment of a scene. acts: who holds which patch, and how far each message is (0 to 1); where: who stands where.
  frame(acts, { where = {}, focus = null, dive = 0 } = {}) {
    for (const [id, d] of Object.entries(this.dev)) {
      d.lamp.color.set(0xc8cfdb);
      d.scr.color.set(0xffffff);
      this.lines[id].mat.color.set(0xc3ccda);
      d.scale.setScalar(focus === id ? 1.15 : 1);
    }
    for (const k of Object.keys(this.lines)) if (k.startsWith("phone")) this.lines[k].mat.color.set(0xd9dfe8);
    this.lines.tool.mat.color.set(0xd9dfe8);
    for (const b of this.bits) b.visible = false;
    let busy = 0;
    acts.forEach((a, k) => {
      const t = a.t,
        wayId = a.at === "phone" ? `phone-${a.who ?? "asha"}` : a.at,
        d = this.dev[a.at],
        line = this.lines[wayId],
        b = this.bits[k % 4],
        kind = a.kind ?? "talk";
      if (t <= 0 || t > 1.001) return;
      line.mat.color.set(a.plan ? 0x8a94a6 : 0x1f4fd8);
      b.material = a.plan ? this.grey : M.blue;
      let u = null;
      if (kind === "ask" || kind === "tool") u = t < 0.42 ? 1 - seg(t, 0.06, 0.4) : t > 0.6 ? seg(t, 0.6, 0.94) : null;
      else if (a.late || kind === "push") u = t > 0.08 && t < 0.6 ? 1 - seg(t, 0.08, 0.58) : null;
      else if (a.cut) u = t > 0.2 && t < 0.5 ? seg(t, 0.2, 0.7) * 0.8 : null;
      else
        u =
          t > 0.19 && t < 0.45
            ? seg(t, 0.2, 0.44)
            : t > 0.59 && t < 0.85 && (a.answer || a.shown)
              ? 1 - seg(t, 0.6, 0.84)
              : null;
      if (u !== null) {
        const [x, z] = along(this.ways[wayId], u);
        b.visible = true;
        b.position.set(x, 1.25, z);
      }
      if (kind === "talk" && !a.late && !a.cut && t > 0.44 && t < 0.6)
        busy = Math.max(busy, Math.sin(seg(t, 0.44, 0.6) * 3.14));
      if (kind === "talk" && !a.late && t > 0.03 && t < 0.2) d?.lamp.color.set(0x1f4fd8);
      const end = a.late || kind === "push" ? 0.6 : a.cut ? 0.5 : 0.84;
      if (d && t > end && a.signal && LAMP[a.signal]) d.lamp.color.set(LAMP[a.signal]);
      if (d && t > end && a.screen) d.scr.color.set(0xdfe8fd);
    });
    this.hub.scale.setScalar(1 + busy * 0.12);
    for (const [id, f] of Object.entries(this.people)) {
      const w = where[id];
      f.group.visible = !!w;
      if (!w) continue;
      const A0 = SPOT[w.at] ?? SPOT.hall,
        B0 = SPOT[w.to],
        k = w.k ?? 0,
        [x, z, ry] = B0 ? A0.map((v, i) => mix(v, B0[i], k)) : A0,
        p = w.to ? null : PATCH[w.at],
        a = acts.find((q) => q.at === w.at),
        hold = p && a && a.says && a.t > 0.01 && a.t < 0.2 ? 1 : 0;
      f.pose({
        x,
        y: 0.05,
        z,
        ry,
        idle: 0,
        look: p ? { p: { x: p.x, y: p.y, z: p.z }, w: 1 } : null,
        R: p ? { p: { x: p.x, y: p.y, z: p.z + 0.1 }, w: hold } : null,
      });
    }
    const st = this.stage,
      small = st.small,
      D = ease(clamp(dive)),
      f = focus === "hub" ? HUB : (PATCH[focus] ?? HUB),
      w = small ? 21 : 23.6;
    st.look(mix(1.0, f.x, D), mix(0.2, f.y, D), mix(small ? 0.15 : -0.65, f.z, D), {
      w: mix(w, 2.4, D),
      h: mix(small ? 10 : 11.4, 1.6, D),
      tilt: mix(0.86, 0.5, D),
      turn: mix(0.0, 0, D),
    });
    st.light(this.scene, 0, 0, 13);
    st.render(this.scene);
  }
}
export { KIND };
