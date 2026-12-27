// One patch, opened: its parts pulled apart, so that each can be seen doing its share. All four patches are made of the same kinds of parts.
import { T, clamp, ease, mix } from "./stage.js";
import { group, mesh, box, rod, slab, seg } from "./shapes.js";
import { sign, M, tint } from "./machines.js";
import { tween } from "./paper.js";
export const PARTNAME = {
  mic: "Microphone",
  speaker: "Speaker",
  light: "Light",
  screen: "Screen",
  button: "Button",
  buzzer: "Buzzer",
  talk: "Talk control",
  chip: "ESP32-S3",
  shell: "Case",
};
const grey = () => new T.MeshStandardMaterial({ color: 0xe6eaf1, roughness: 0.55 });
const SHAPE = {
  shell: () => {
    const g = group(
      mesh(new T.TorusGeometry(0.92, 0.16, 20, 72), tint("device")),
      mesh(rod(0.84, 0.04, 64), M.shell, [0, 0, -0.08], [Math.PI / 2, 0, 0]),
    );
    return g;
  },
  talk: () =>
    group(
      mesh(rod(0.4, 0.2, 48), tint("device"), [0, 0, 0.04], [Math.PI / 2, 0, 0]),
      mesh(rod(0.52, 0.12, 48), M.shell, [0, 0, -0.08], [Math.PI / 2, 0, 0]),
    ),
  mic: () =>
    group(
      mesh(rod(0.3, 0.18, 40), M.rail, [0, 0, 0], [Math.PI / 2, 0, 0]),
      ...[0, 1, 2, 3, 4, 5, 6].map((i) =>
        mesh(
          new T.CircleGeometry(0.035, 16),
          M.dark,
          i ? [Math.cos(i * 1.047) * 0.14, Math.sin(i * 1.047) * 0.14, 0.092] : [0, 0, 0.092],
          [0, 0, 0],
          false,
        ),
      ),
      mesh(box(0.8, 0.8, 0.05, 0.04), M.shade, [0, 0, -0.1]),
    ),
  chip: (g0) => {
    const g = group(
      mesh(box(1.7, 1.25, 0.07, 0.05), new T.MeshStandardMaterial({ color: 0x2f4a43, roughness: 0.7 })),
      mesh(box(0.86, 0.74, 0.14, 0.03), M.rail, [-0.2, 0, 0.09]),
      mesh(box(0.3, 0.74, 0.05, 0.02), M.dark, [0.42, 0, 0.06]),
    );
    for (let i = 0; i < 9; i++)
      for (const s of [-1, 1])
        g.add(
          mesh(box(0.07, 0.09, 0.02, 0.005, 1), new T.MeshStandardMaterial({ color: 0xc98a62, roughness: 0.4 }), [
            -0.72 + i * 0.18,
            s * 0.55,
            0.04,
          ]),
        );
    void g0;
    return g;
  },
  speaker: () =>
    group(
      mesh(rod(0.62, 0.16, 56), M.rail, [0, 0, -0.05], [Math.PI / 2, 0, 0]),
      mesh(new T.ConeGeometry(0.52, 0.22, 56, 1, true), M.dark, [0, 0, 0.03], [-Math.PI / 2, 0, 0]),
      mesh(new T.SphereGeometry(0.17, 28, 18), M.shade, [0, 0, 0.02]),
    ),
  light: () => {
    const m = new T.MeshStandardMaterial({ color: 0xdfe4ec, roughness: 0.4 }),
      g = group(mesh(new T.TorusGeometry(0.62, 0.09, 18, 72), m));
    g.lamp = m;
    return g;
  },
  screen: () => {
    const m = new T.MeshBasicMaterial({ color: 0xf4f6fa }),
      g = group(
        mesh(box(1.5, 1.0, 0.1, 0.06), M.dark),
        mesh(new T.PlaneGeometry(1.32, 0.82), m, [0, 0, 0.055], [0, 0, 0], false),
      );
    g.scr = m;
    return g;
  },
  button: () =>
    group(
      mesh(box(0.7, 0.7, 0.12, 0.06), M.shell, [0, 0, -0.05]),
      mesh(rod(0.22, 0.14, 36), tint("device"), [0, 0, 0.06], [Math.PI / 2, 0, 0]),
    ),
  buzzer: () =>
    group(
      mesh(rod(0.34, 0.24, 40), M.dark, [0, 0, 0], [Math.PI / 2, 0, 0]),
      mesh(rod(0.06, 0.26, 20), M.rail, [0, 0, 0], [Math.PI / 2, 0, 0]),
    ),
};
// Which parts work at which step, and between which two the thing travels.
export const ACTIVE = {
  press: ["talk", "light"],
  record: ["mic", "chip"],
  pack: ["chip"],
  send: ["chip", "out"],
  wait: ["light"],
  receive: ["out", "chip"],
  show: ["speaker", "light", "screen"],
  forget: ["chip"],
};
export class Device {
  constructor(stage) {
    this.stage = stage;
    this.scene = stage.scene();
    this.bit = mesh(box(0.34, 0.26, 0.34, 0.06), M.blue);
    this.scene.add(this.bit);
    const h = (this.hub = group(mesh(box(1.5, 1.05, 1.0, 0.1), tint("station"), [0, 0, 0]))),
      s = sign("home", "station", 0.36);
    s.position.set(0, 0, 0.51);
    h.add(s);
    this.scene.add(h);
    this.id = "";
  }
  open(id, parts) {
    if (this.id === id) return;
    this.id = id;
    if (this.all) {
      this.all.removeFromParent();
      this.all.traverse((o) => o.geometry?.dispose?.());
    }
    const list = [
      "shell",
      "talk",
      ...(parts.includes("mic") ? ["mic"] : []),
      "chip",
      ...["speaker", "screen", "light", "button", "buzzer"].filter((k) => parts.includes(k)),
    ];
    this.all = group();
    this.at = {};
    const gap = 2.25,
      W = list.length * gap;
    list.forEach((k, i) => {
      const g = SHAPE[k]();
      g.position.set((i + 0.5) * gap - W / 2 - 1.1, 1.35, 0);
      g.rotation.y = -0.32;
      g.add(mesh(rod(0.03, 0.62, 12), M.rail, [0, -0.72, -0.1]));
      this.all.add(g);
      this.at[k] = g;
    });
    this.list = list;
    this.W = W;
    this.hub.position.set(W / 2 + 0.75, 1.25, 0);
    this.all.add(mesh(box(W + 0.4, 0.14, 1.5, 0.05), M.shell, [-1.1, 0.3, 0]));
    this.scene.add(this.all);
  }
  spot(k) {
    return k === "out" ? this.hub.position : this.at[k]?.position;
  }
  frame(step, t, { dive = 0 } = {}) {
    const on = (ACTIVE[step] ?? []).filter((k) => k === "out" || this.at[k]),
      u = clamp(t / 2.2);
    for (const k of this.list) {
      const g = this.at[k],
        a = on.includes(k),
        lift = a ? tween(t, 0, 0.5) : 0;
      g.position.y = 1.35 + lift * 0.18;
      g.scale.setScalar(1 + lift * 0.12);
      g.position.z = lift * 0.35;
      if (g.lamp)
        g.lamp.color.set(
          step === "press" && t > 0.2
            ? 0x1f4fd8
            : step === "wait"
              ? Math.sin(t * 5) > 0 || t > 5
                ? 0x7d9aec
                : 0xdfe4ec
              : step === "show" && t > 0.4
                ? 0x35c281
                : 0xdfe4ec,
        );
      if (g.scr) g.scr.color.set(step === "show" && t > 0.4 ? 0xdfe8fd : 0xf4f6fa);
      if (k === "talk")
        g.children[0].position.z =
          step === "press" || step === "record"
            ? 0.04 - 0.1 * (step === "press" ? tween(t, 0, 0.3) : 1 - tween(t, 1.6, 2))
            : 0.04;
      if (k === "speaker") g.children[2].position.z = 0.02 + (step === "show" && t < 3 ? Math.sin(t * 40) * 0.03 : 0);
    }
    const way = {
        record: ["mic", "chip"],
        pack: ["chip", "chip"],
        send: ["chip", "out"],
        receive: ["out", "chip"],
        show: ["chip", on.includes("speaker") ? "speaker" : "screen"],
        forget: ["chip", "chip"],
      }[step],
      b = this.bit;
    b.visible = !!way;
    if (way) {
      const A = this.spot(way[0]),
        B = this.spot(way[1]),
        k = ease(clamp((t - 0.5) / 1.6));
      b.position.set(
        mix(A.x, B.x, k),
        mix(A.y, B.y, k) + Math.sin(k * 3.14) * 0.75 + (way[0] === way[1] ? 0.95 : 0),
        0.7,
      );
      b.scale.setScalar(
        step === "forget" ? 1 - tween(t, 1, 2.2) || 0.001 : step === "pack" ? 0.6 + 0.6 * tween(t, 0.4, 1.4) : 1,
      );
      b.rotation.y = step === "pack" ? u * 3.14 : 0;
    }
    const st = this.stage,
      small = st.small,
      focus = on[0] ? this.spot(on[0]) : { x: 0 },
      w = small ? 6.4 : this.W + 5.2;
    st.look(small ? focus.x : 0.15, 1.35, 0, {
      w: mix(w, w * 0.6, dive),
      h: mix(small ? 3 : 3.4, 2, dive),
      tilt: 0.16,
    });
    st.light(this.scene, 0, 0, 10);
    st.render(this.scene);
  }
}
