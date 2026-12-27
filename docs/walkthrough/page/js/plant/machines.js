// The machines of the line. Every one has the same body and stands behind the belt; what sits on it shows its job, and one part moves with the work.
import { T, box, rod, slab, mesh, group, mix } from "./shapes.js";
import { TOP, FRONT, stroke, tween } from "./paper.js";
import { KIND } from "./icons.js";
const std = (color, more = {}) => new T.MeshStandardMaterial({ color, roughness: 0.62, ...more });
export const M = {
    shell: std(0xffffff),
    shade: std(0xe6eaf1),
    rail: std(0xaeb8c8, { roughness: 0.4 }),
    dark: std(0x2b3447, { roughness: 0.5 }),
    belt: std(0x3a4558, { roughness: 0.85 }),
    blue: std(0x1f4fd8),
    beam: new T.MeshBasicMaterial({ color: 0x1f4fd8, transparent: true, opacity: 0.32, depthWrite: false }),
    plan: new T.MeshStandardMaterial({ color: 0xf6f7fa, roughness: 0.9 }),
  },
  kindMat = {};
export const tint = (kind) => (kindMat[kind] ??= std(new T.Color(KIND[kind][0])));
// A round sign with the icon on it.
const signs = new Map();
export function sign(id, kind, r = 0.34, plan = false) {
  const key = `${id}${kind}${plan}`;
  if (!signs.has(key)) {
    const c = document.createElement("canvas");
    c.width = c.height = 256;
    const g = c.getContext("2d"),
      col = plan ? "#6b7688" : KIND[kind][0];
    g.beginPath();
    g.arc(128, 128, 120, 0, 7);
    g.fillStyle = plan ? "#fff" : col;
    g.fill();
    if (plan) {
      g.setLineDash([26, 18]);
      g.lineWidth = 9;
      g.strokeStyle = col;
      g.stroke();
      g.setLineDash([]);
    }
    stroke(g, id, 54, 54, 148, plan ? col : "#fff", 1.9);
    const t = new T.CanvasTexture(c);
    t.colorSpace = T.SRGBColorSpace;
    t.anisotropy = 8;
    signs.set(key, new T.MeshBasicMaterial({ map: t, transparent: true, alphaTest: 0.05 }));
  }
  const o = group(
    mesh(new T.CircleGeometry(r, 48), signs.get(key), [0, 0, 0.041], [0, 0, 0], false),
    mesh(rod(r, 0.07, 48), M.shell, [0, 0, 0], [Math.PI / 2, 0, 0]),
  );
  return o;
}
const H = 1.42; // how high the body stands above the belt
function body(icon, kind, { w = 2.5, h = H, plan = false } = {}) {
  const g = group(
      mesh(box(w, TOP + h, 0.5, 0.09), plan ? M.plan : M.shell, [0, (TOP + h) / 2, -0.02]),
      mesh(box(w - 0.24, 0.07, 0.02, 0.01), tint(kind), [0, TOP + h - 0.17, 0.235]),
    ),
    s = sign(icon, kind, 0.33, plan);
  s.position.set(0, TOP + h + 0.12, 0.27);
  g.add(s);
  g.h = TOP + h;
  return g;
}
const at = (m, x, y, z) => {
    m.position.set(x, y, z);
    return m;
  },
  V = (x, y, z) => new T.Vector3(x, y, z);
// A bar between two points, for arms that bend.
const bar = (r, mat) => {
  const m = mesh(new T.CylinderGeometry(r, r, 1, 20), mat);
  return {
    m,
    set(a, b) {
      m.position.copy(a).add(b).multiplyScalar(0.5);
      m.scale.y = a.distanceTo(b);
      m.quaternion.setFromUnitVectors(V(0, 1, 0), b.clone().sub(a).normalize());
    },
  };
};
const top = TOP + H; // where things hang from
// Each: (g) builds on the body and gives back what moves. t: the work, 0 to 1; hand: where the work is, in the space of the station.
const BUILD = {
  say(g) {
    const r = mesh(
        new T.TorusGeometry(0.42, 0.035, 14, 60),
        new T.MeshBasicMaterial({ color: 0xc4ccd8 }),
        [0, 1.98, 0.26],
      ),
      dots = [];
    for (let i = 0; i < 19; i++) {
      const a = i ? ((i - 1) % 6) * 1.0472 + (i > 6 ? 0.5236 * (i > 12 ? 1 : 0) : 0) : 0,
        q = i ? (i < 7 ? 0.1 : i < 13 ? 0.2 : 0.18) : 0;
      dots.push(
        mesh(
          new T.CircleGeometry(0.018, 14),
          M.dark,
          [Math.cos(a) * q, 1.98 + Math.sin(a) * q, 0.262],
          [0, 0, 0],
          false,
        ),
      );
    }
    const b = mesh(rod(0.12, 0.1, 32), tint("device"), [0.86, 1.98, 0.26], [Math.PI / 2, 0, 0]);
    g.add(r, ...dots, b);
    return (t) => {
      b.position.z = 0.28 - (t > 0.02 && t < 0.5 ? 0.05 : 0);
      r.material.color.set(t > 0.02 && t < 0.95 ? 0x1f4fd8 : 0xc4ccd8);
    };
  },
  receive(g) {
    const L = mesh(box(0.62, 0.62, 0.05, 0.02), M.shade, [-0.33, 2.0, 0.27]),
      R = L.clone(),
      frame = group(
        mesh(box(1.5, 0.09, 0.14, 0.03), M.dark, [0, 2.36, 0.3]),
        mesh(box(1.5, 0.09, 0.14, 0.03), M.dark, [0, 1.64, 0.3]),
        mesh(box(0.09, 0.8, 0.14, 0.03), M.dark, [-0.75, 2, 0.3]),
        mesh(box(0.09, 0.8, 0.14, 0.03), M.dark, [0.75, 2, 0.3]),
        mesh(box(1.4, 0.66, 0.02, 0.01), tint("station"), [0, 2, 0.245]),
      );
    g.add(frame, L, R);
    return (t) => {
      const o = tween(t, 0.05, 0.3) * (1 - tween(t, 0.85, 1));
      L.position.x = -0.33 - o * 0.42;
      R.position.set(0.33 + o * 0.42, 2, 0.27);
      L.scale.x = R.scale.x = 1 - o * 0.62;
    };
  },
  door(g) {
    const head = group(mesh(box(0.5, 0.2, 0.5, 0.05), M.dark), mesh(box(0.34, 0.03, 0.3, 0.01), M.blue, [0, -0.11, 0])),
      beam = mesh(new T.PlaneGeometry(0.34, 1), M.beam, [0, 0, 0], [0, 0, 0], false),
      rail = mesh(box(2.3, 0.07, 0.07, 0.02), M.rail, [0, 2.12, 0.42]);
    g.add(rail, head, beam);
    return (t, hand) => {
      const x = hand[0];
      head.position.set(x, 2.02, FRONT - 0.12);
      const on = t > 0.05 && t < 0.72;
      beam.visible = on;
      beam.scale.y = 0.55;
      beam.position.set(x, 1.63, FRONT + 0.05);
    };
  },
  check(g) {
    const jaw = (s) =>
        group(
          mesh(box(0.1, 0.66, 0.3, 0.03), M.dark, [0, -0.3, 0]),
          mesh(box(0.42, 0.1, 0.3, 0.03), M.dark, [s * 0.18, 0.02, 0]),
        ),
      L = jaw(-1),
      R = jaw(1),
      rule = mesh(box(2.3, 0.18, 0.06, 0.02), M.shade, [0, 2.1, 0.28]);
    for (let i = 0; i < 23; i++)
      g.add(
        mesh(
          box(0.012, i % 5 ? 0.06 : 0.11, 0.01, 0.002, 1),
          M.dark,
          [-1.1 + i * 0.1, 2.16 - (i % 5 ? 0.03 : 0.055), 0.315],
          [0, 0, 0],
          false,
        ),
      );
    g.add(rule, L, R);
    return (t, hand) => {
      const c = 0.5 + 0.12 * Math.cos(t * 19) * (t > 0 && t < 0.8 ? 1 : 0);
      at(L, hand[0] - c, 1.92, FRONT - 0.2);
      at(R, hand[0] + c, 1.92, FRONT - 0.2);
    };
  },
  dispatch(g) {
    const levers = [-0.6, 0, 0.6].map((x) => {
        const l = group(
          mesh(rod(0.028, 0.42, 16), M.rail, [0, 0.2, 0]),
          mesh(new T.SphereGeometry(0.085, 24, 18), tint("station"), [0, 0.44, 0]),
        );
        l.position.set(x, 1.82, 0.5);
        g.add(mesh(box(0.2, 0.06, 0.34, 0.02), M.dark, [x, 1.82, 0.5]), l);
        return l;
      }),
      desk = mesh(box(2.1, 0.1, 0.5, 0.03), M.shade, [0, 1.77, 0.45], [0.18, 0, 0]);
    g.add(desk);
    return (t) =>
      levers.forEach((l, i) => {
        l.rotation.x = mix(-0.35, 0.45, tween(t, 0.1 + i * 0.22, 0.32 + i * 0.22));
      });
  },
  shelf(g) {
    const cells = [];
    for (let r = 0; r < 2; r++)
      for (let c = 0; c < 6; c++)
        cells.push(
          mesh(box(0.25, 0.3, 0.3, 0.03), (r * 6 + c) % 5 === 2 ? tint("station") : M.shade, [
            -0.94 + c * 0.375,
            1.78 + r * 0.38,
            0.26,
          ]),
        );
    g.add(
      mesh(box(2.3, 0.04, 0.42, 0.01), M.dark, [0, 1.61, 0.3]),
      mesh(box(2.3, 0.04, 0.42, 0.01), M.dark, [0, 1.99, 0.3]),
      ...cells,
    );
    const pick = cells[2];
    return (t) => {
      pick.position.z = 0.26 + 0.42 * tween(t, 0.1, 0.4) * (1 - tween(t, 0.85, 1));
    };
  },
  words(g) {
    const plates = [-0.74, 0, 0.74].map((x, i) => {
        const p = group(
          mesh(box(0.56, 0.34, 0.04, 0.03), i === 1 ? tint("station") : M.shade),
          ...[0, 1, 2].map((k) =>
            mesh(
              box(0.34 - k * 0.07, 0.025, 0.01, 0.003, 1),
              i === 1 ? M.shell : M.rail,
              [-0.03, 0.08 - k * 0.08, 0.026],
              [0, 0, 0],
              false,
            ),
          ),
        );
        p.position.set(x, 2.08, 0.4);
        g.add(p);
        return p;
      }),
      rail = mesh(box(2.3, 0.06, 0.06, 0.02), M.dark, [0, 2.3, 0.36]);
    g.add(rail);
    return (t) =>
      plates.forEach((p, i) => {
        const a = [0.05, 0.4, 0.22][i],
          d = Math.sin(3.14 * Math.min(1, Math.max(0, (t - a) / 0.2)));
        p.position.y = 2.08 - d * 0.2;
        p.position.z = 0.4 + d * 0.16;
      });
  },
  gate(g) {
    const frame = [-0.98, 0.98].map((x) => mesh(rod(0.05, 1.42, 20), M.rail, [x, 1.72, 0.56])),
      beam = mesh(box(2.16, 0.18, 0.36, 0.05), M.dark, [0, 2.36, 0.56]),
      lamps = [0, 1, 2].map((i) =>
        mesh(
          new T.CircleGeometry(0.055, 24),
          new T.MeshBasicMaterial({ color: 0xd5dbe5 }),
          [-0.2 + i * 0.2, 2.36, 0.745],
          [0, 0, 0],
          false,
        ),
      );
    g.add(...frame, beam, ...lamps);
    return (t, _, st) =>
      lamps.forEach((l, i) =>
        l.material.color.set(
          t > 0.6 && { yes: 0, ask: 1, no: 2 }[st?.op.b] === i ? [0x35c281, 0xf0a53a, 0xe5675b][i] : 0xd5dbe5,
        ),
      );
  },
  note(g) {
    const reel = group(
        mesh(rod(0.36, 0.2, 40), M.shade, [0, 0, 0], [Math.PI / 2, 0, 0]),
        mesh(rod(0.12, 0.24, 28), tint("station"), [0, 0, 0], [Math.PI / 2, 0, 0]),
        ...[0, 1, 2].map((i) =>
          mesh(
            box(0.05, 0.2, 0.02, 0.01),
            M.dark,
            [Math.cos(i * 2.094) * 0.24, Math.sin(i * 2.094) * 0.24, 0.11],
            [0, 0, i * 2.094 + 1.57],
          ),
        ),
      ),
      tape = mesh(box(0.92, 0.3, 0.015, 0.004), M.shell, [0.72, 1.9, 0.4]);
    reel.position.set(-0.3, 1.98, 0.4);
    g.add(reel, tape);
    return (t) => {
      reel.rotation.z = -t * 5;
      tape.scale.x = 0.3 + 0.7 * tween(t, 0, 0.7);
      tape.position.x = 0.2 + 0.5 * tape.scale.x;
    };
  },
  do(g) {
    const a = bar(0.075, tint("station")),
      b = bar(0.06, tint("station")),
      foot = mesh(rod(0.2, 0.14, 32), M.dark, [-0.72, top - 0.36, 0.45]),
      j = [0.11, 0.1].map((r) => mesh(new T.SphereGeometry(r, 24, 18), M.dark)),
      grip = group(
        mesh(box(0.34, 0.07, 0.16, 0.03), M.dark),
        mesh(box(0.05, 0.18, 0.14, 0.02), M.dark, [-0.15, -0.1, 0]),
        mesh(box(0.05, 0.18, 0.14, 0.02), M.dark, [0.15, -0.1, 0]),
      );
    g.add(a.m, b.m, foot, ...j, grip);
    const S = V(-0.72, top - 0.3, 0.45);
    return (t, hand) => {
      const E = V(hand[0] * 0.9, 1.86 + 0.1 * Math.cos(t * 9) * (t < 0.9 ? 1 : 0), FRONT - 0.14),
        K = S.clone().lerp(E, 0.5);
      K.y = 2.62;
      K.z = 0.5;
      a.set(S, K);
      b.set(K, E);
      j[0].position.copy(S);
      j[1].position.copy(K);
      at(grip, E.x, E.y - 0.06, E.z);
    };
  },
  record(g) {
    const flap = (s) => {
        const f = group(mesh(box(0.62, 0.44, 0.04, 0.02), s < 0 ? tint("station") : M.shade, [s * 0.31, 0, 0]));
        f.position.set(s * 0.64, 1.98, 0.32);
        return f;
      },
      L = flap(1),
      R = flap(-1);
    L.position.x = -0.64;
    R.position.x = 0.64;
    g.add(mesh(box(1.34, 0.52, 0.03, 0.02), M.dark, [0, 1.98, 0.25]), L, R);
    return (t) => {
      const o = 1 - tween(t, 0.45, 0.8) * 1;
      L.rotation.y = -o * 1.9;
      R.rotation.y = o * 1.9;
    };
  },
  store(g) {
    const ring = mesh(new T.TorusGeometry(0.46, 0.05, 16, 56), M.rail, [0, 1.98, 0.25]),
      door = group(
        mesh(rod(0.42, 0.1, 48), tint("storage"), [0.42, 0, 0], [Math.PI / 2, 0, 0]),
        ...[0, 1, 2].map((i) => mesh(box(0.42, 0.045, 0.045, 0.015), M.shell, [0.42, 0, 0.08], [0, 0, i * 1.047])),
      );
    door.position.set(-0.42, 1.98, 0.3);
    g.add(mesh(new T.CircleGeometry(0.44, 48), M.dark, [0, 1.98, 0.236], [0, 0, 0], false), ring, door);
    return (t) => {
      const o = tween(t, 0.05, 0.3) * (1 - tween(t, 0.8, 1));
      door.rotation.y = -o * 1.7;
      door.children.slice(1).forEach((c, i) => {
        c.rotation.z = i * 1.047 + (1 - o) * 1.5;
      });
    };
  },
  sentence(g) {
    const rail = mesh(box(2.2, 0.07, 0.07, 0.02), M.rail, [0, 2.06, 0.42]),
      head = group(
        mesh(box(0.42, 0.32, 0.36, 0.05), tint("station")),
        mesh(rod(0.03, 0.2, 14, 0.012), M.dark, [0, -0.24, 0.1]),
      ),
      sheet = mesh(box(1.7, 0.3, 0.02, 0.01), M.shade, [0, 2.32, 0.26]);
    g.add(rail, head, sheet);
    return (t) => {
      head.position.set(mix(-0.75, 0.75, t < 0.9 ? tween(t, 0.05, 0.7) : 1 - tween(t, 0.9, 1)), 1.98, 0.56);
    };
  },
  fit(g) {
    const blade = (s) =>
        group(
          mesh(box(0.06, 0.62, 0.4, 0.015), M.rail, [0, -0.2, 0]),
          mesh(box(0.2, 0.16, 0.44, 0.04), tint("station"), [0, 0.16, 0]),
        ),
      L = blade(),
      R = blade();
    g.add(mesh(box(2.3, 0.07, 0.07, 0.02), M.dark, [0, 2.16, 0.42]), L, R);
    return (t) => {
      const c = mix(1.05, 0.82, Math.sin(3.14 * Math.min(1, Math.max(0, (t - 0.35) / 0.5))));
      at(L, -c, 2.06, 0.56);
      at(R, c, 2.06, 0.56);
    };
  },
  send(g) {
    const arrows = [-0.56, 0, 0.56].map((x) => {
      const a = group(
        mesh(box(0.34, 0.09, 0.05, 0.02), tint("station"), [0, 0.1, 0], [0, 0, -0.7]),
        mesh(box(0.34, 0.09, 0.05, 0.02), tint("station"), [0, -0.1, 0], [0, 0, 0.7]),
      );
      a.position.set(x, 1.98, 0.28);
      g.add(a);
      return a;
    });
    return (t) =>
      arrows.forEach((a, i) => {
        const k = t > 0.02 && t < 0.95 ? 0.5 + 0.5 * Math.sin(t * 22 - i * 1.6) : 0;
        a.position.z = 0.28 + k * 0.1;
      });
  },
};
export const SIGN = {
  say: ["bathroom", "device"],
  receive: ["link", "port"],
  door: ["key", "station"],
  check: ["gauge", "station"],
  dispatch: ["control", "station"],
  shelf: ["shelf", "station"],
  words: ["scan", "station"],
  gate: ["stamp", "station"],
  note: ["note", "station"],
  do: ["arm", "station"],
  record: ["envelope", "station"],
  store: ["vault", "storage"],
  sentence: ["pen", "station"],
  fit: ["fit", "station"],
  send: ["send", "port"],
};
// at(t, hand, step): sets the machine for a moment of its work.
export function machine(id) {
  const [i, k] = SIGN[id],
    g = body(i, k, { plan: id === "say" }),
    move = BUILD[id](g),
    rest = [0, TOP + 0.2, 0];
  g.at = (t, hand = rest, st = null) => move(t, hand, st);
  g.at(0);
  return g;
}
// The belt: a dark band on a light frame. Its rollers show at the sides.
export function belt(len, w = 0.98) {
  const g = group(
      mesh(box(len, 0.1, w, 0.045), M.belt, [0, TOP - 0.055, 0]),
      mesh(box(len, 0.2, w + 0.12, 0.05), M.shell, [0, TOP - 0.2, 0]),
    ),
    n = Math.max(2, Math.round(len / 2.7));
  for (let i = 0; i < n; i++)
    g.add(mesh(box(0.1, TOP - 0.28, w * 0.7, 0.03), M.shade, [(i + 0.5) * (len / n) - len / 2, (TOP - 0.28) / 2, 0]));
  return g;
}
