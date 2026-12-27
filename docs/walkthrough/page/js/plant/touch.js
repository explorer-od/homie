// Every way in and out of homie, side by side on one shelf.
import { T, clamp, ease, mix } from "./stage.js";
import { group, mesh, box, rod } from "./shapes.js";
import { device } from "./home.js";
import { sign, M, tint } from "./machines.js";
import { tween } from "./paper.js";
export const TOUCH = ["bathroom", "kitchen", "fridge", "nightstand", "phone", "computer", "web", "tools"],
  STEP = 2.55;
const block = (kind, ic) => {
  const g = group(mesh(box(1.15, 0.95, 0.8, 0.1), tint(kind), [0, 0.1, 0])),
    s = sign(ic, kind, 0.34);
  s.position.set(0, 0.12, 0.41);
  g.add(s);
  return g;
};
export class Touch {
  constructor(stage) {
    this.stage = stage;
    const s = (this.scene = stage.scene());
    this.items = {};
    TOUCH.forEach((id, i) => {
      const g = group(
          mesh(rod(0.85, 0.5, 56), M.shell, [0, 0.25, 0]),
          mesh(rod(0.87, 0.04, 56), M.shade, [0, 0.02, 0]),
        ),
        x = (i - 3.5) * STEP;
      let o;
      if (["bathroom", "kitchen", "fridge", "nightstand"].includes(id)) {
        o = device(id);
        if (id === "bathroom")
          ((o.children[0].rotation.x = 1.35),
            (o.children[1].rotation.x = -0.22),
            o.children[1].position.set(0, 0.03, 0.14));
        if (id === "fridge") for (const c of o.children) c.position.z += 0.5;
        o.scale.setScalar({ bathroom: 1.35, kitchen: 0.95, fridge: 1, nightstand: 1.25 }[id]);
      } else if (id === "phone") {
        o = group(
          mesh(box(0.62, 1.15, 0.09, 0.06), tint("people")),
          mesh(
            new T.PlaneGeometry(0.52, 0.98),
            new T.MeshBasicMaterial({ color: 0xffffff }),
            [0, 0, 0.047],
            [0, 0, 0],
            false,
          ),
        );
        o.rotation.x = -0.15;
      } else
        o = block(...{ computer: ["station", "computer"], web: ["port", "link"], tools: ["outside", "tools"] }[id]);
      o.position.y = { bathroom: 1.12, kitchen: 0.72, fridge: 1.08, nightstand: 0.72, phone: 1.12 }[id] ?? 0.92;
      g.add(o);
      g.position.x = x;
      g.o = o;
      s.add(g);
      this.items[id] = g;
    });
  }
  frame(id, t, { dive = 0 } = {}) {
    for (const [k, g] of Object.entries(this.items)) {
      const a = k === id ? tween(t, 0, 0.4) : 0;
      g.scale.setScalar(1 + a * 0.12);
      g.o.rotation.y = -0.25 + a * 0.5;
    }
    const st = this.stage,
      small = st.small,
      X = this.items[id]?.position.x ?? 0,
      D = ease(clamp(dive)),
      w = small ? 5.6 : STEP * 8 + 1;
    st.look(mix(small ? X : 0, X, D), mix(0.95, 1.1, D), 0, {
      w: mix(w, 2.4, D),
      h: mix(small ? 2.6 : 2.9, 1.7, D),
      tilt: 0.26,
    });
    st.light(this.scene, 0, 0, 12);
    st.render(this.scene);
  }
}
