// The people of the house. They are the only figures: everything inside homie is a machine.
import { T, box, clamp, ease, mesh, mix, noise, rod, seg } from "./shapes.js";

const LOOKS = {
  asha: {
    skin: 0xb98463,
    hair: 0x17120f,
    style: "long",
    coat: 0x8f9bb0,
    long: 0.1,
    trousers: 0x4a5468,
    shirt: 0xe6e8ec,
    gear: "",
    tall: 0.97,
  },
  ravi: {
    skin: 0x8a5a3f,
    hair: 0x17120f,
    style: "short",
    coat: 0xb7a892,
    long: 0,
    trousers: 0x5b6270,
    shirt: 0xe6e8ec,
    gear: "",
    tall: 1.03,
  },
  meera: {
    skin: 0xd2a27f,
    hair: 0x8b8883,
    style: "bun",
    coat: 0xa9b0a4,
    long: 0.3,
    trousers: 0x5b6270,
    shirt: 0xe6e8ec,
    gear: "glasses",
    tall: 0.93,
  },
  guest: {
    skin: 0xb98463,
    hair: 0x3a251a,
    style: "short",
    coat: 0xc7b0a0,
    long: 0,
    trousers: 0x6b7384,
    shirt: 0xe6e8ec,
    gear: "",
    tall: 0.86,
  },
};

// A smooth body through a row of rounded cross-sections: [height, half width, half depth, forward].
export function loft(rings, n = 26, sub = 4, pow = 2.35) {
  const R = [],
    cat = (a, b, c, d, t) =>
      0.5 * (2 * b + (c - a) * t + (2 * a - 5 * b + 4 * c - d) * t * t + (3 * b - a - 3 * c + d) * t ** 3),
    at = (i) => rings[clamp(i, 0, rings.length - 1)];
  for (let i = 0; i < rings.length - 1; i++)
    for (let j = 0; j < sub; j++) {
      const t = j / sub;
      R.push(
        [0, 1, 2, 3].map((k) => {
          const v = cat(at(i - 1)[k] ?? 0, at(i)[k] ?? 0, at(i + 1)[k] ?? 0, at(i + 2)[k] ?? 0, t);
          return k === 1 || k === 2 ? Math.max(0.0005, v) : v;
        }),
      );
    }
  R.push(rings.at(-1).map((v) => v ?? 0));
  const pos = [],
    idx = [];
  for (const [y, a, c, z = 0] of R)
    for (let k = 0; k < n; k++) {
      const q = (k / n) * Math.PI * 2,
        s = Math.sin(q),
        o = Math.cos(q);
      pos.push(Math.sign(s) * Math.abs(s) ** (2 / pow) * a, y, Math.sign(o) * Math.abs(o) ** (2 / pow) * c + z);
    }
  for (let i = 0; i < R.length - 1; i++)
    for (let k = 0; k < n; k++) {
      const a = i * n + k,
        b = i * n + ((k + 1) % n),
        c = a + n,
        d = b + n;
      idx.push(a, b, c, b, d, c);
    }
  const cap = (row, up) => {
    const o = pos.length / 3;
    pos.push(0, R[row][0], R[row][3] ?? 0);
    for (let k = 0; k < n; k++) {
      const a = row * n + k,
        b = row * n + ((k + 1) % n);
      idx.push(...(up ? [a, b, o] : [b, a, o]));
    }
  };
  cap(0, false);
  cap(R.length - 1, true);
  const g = new T.BufferGeometry();
  g.setAttribute("position", new T.Float32BufferAttribute(pos, 3));
  g.setIndex(idx);
  g.computeVertexNormals();
  return g;
}
// A piece of cloth that lies on such a body: rows of [height, from x, to x], a little above the surface.
export function drape(rings, rows, lift = 0.004, pow = 2.35, cols = 6) {
  const at = (y, x) => {
    let i = 0;
    while (i < rings.length - 2 && rings[i + 1][0] < y) i++;
    const p = rings[Math.max(0, i - 1)],
      a = rings[i],
      b = rings[i + 1],
      n = rings[Math.min(rings.length - 1, i + 2)],
      t = clamp((y - a[0]) / (b[0] - a[0] || 1)),
      cat = (k) =>
        0.5 *
        (2 * (a[k] ?? 0) +
          ((b[k] ?? 0) - (p[k] ?? 0)) * t +
          (2 * (p[k] ?? 0) - 5 * (a[k] ?? 0) + 4 * (b[k] ?? 0) - (n[k] ?? 0)) * t * t +
          (3 * (a[k] ?? 0) - (p[k] ?? 0) - 3 * (b[k] ?? 0) + (n[k] ?? 0)) * t ** 3),
      w = cat(1),
      d = cat(2);
    return d * Math.max(0, 1 - Math.min(1, Math.abs(x) / w) ** pow) ** (1 / pow) + cat(3);
  };
  const fine = [];
  for (let i = 0; i < rows.length - 1; i++)
    for (let j = 0; j < 5; j++) fine.push([0, 1, 2].map((k) => mix(rows[i][k], rows[i + 1][k], j / 5)));
  fine.push(rows.at(-1));
  const pos = [],
    idx = [],
    N = cols + 1;
  for (const [y, a, b] of fine)
    for (let c = 0; c <= cols; c++) {
      const x = mix(a, b, c / cols);
      pos.push(x, y, at(y, x) + lift);
    }
  for (let i = 0; i < fine.length - 1; i++)
    for (let c = 0; c < cols; c++) {
      const a = i * N + c,
        d = a + N;
      if (fine[i][0] > fine[i + 1][0]) idx.push(a, d, a + 1, a + 1, d, d + 1);
      else idx.push(a, a + 1, d, a + 1, d + 1, d);
    }
  const g = new T.BufferGeometry();
  g.setAttribute("position", new T.Float32BufferAttribute(pos, 3));
  g.setIndex(idx);
  g.computeVertexNormals();
  return g;
}
const GEO = new Map(),
  geo = (k, make) => {
    if (!GEO.has(k)) GEO.set(k, make());
    return GEO.get(k);
  };
const limb = (k, l, a, b, c, d) =>
  geo(k, () =>
    loft(
      [
        [-l - d * 0.98, d * 0.12, d * 0.12],
        [-l - d * 0.72, d * 0.68, d * 0.68],
        [-l - d * 0.3, d * 0.95, d * 0.95],
        [-l, d, d],
        [-l * 0.72, c, c],
        [-l * 0.3, b, b],
        [0, a, a],
        [a * 0.3, a * 0.9, a * 0.93],
        [a * 0.58, a * 0.62, a * 0.7],
        [a * 0.74, a * 0.12, a * 0.16],
      ],
      20,
      3,
      2,
    ),
  );
const U = 0.292,
  F = 0.262,
  TH = 0.44,
  SH = 0.42,
  DOWN = new T.Vector3(0, -1, 0),
  V = () => new T.Vector3();

export class Figure {
  constructor(id, { scale = 1.5 } = {}) {
    const o = LOOKS[id],
      cloth = (c, r = 0.86) =>
        new T.MeshStandardMaterial({ color: c, roughness: r, metalness: 0, envMapIntensity: 0.55 }),
      skin = new T.MeshStandardMaterial({ color: o.skin ?? 0xffffff, roughness: 0.62, envMapIntensity: 0.5 }),
      coat = cloth(o.coat ?? 0xffffff),
      leg = cloth(o.trousers ?? 0xffffff),
      shirt = cloth(o.shirt ?? 0xffffff, 0.75),
      hair = new T.MeshStandardMaterial({ color: o.hair ?? 0xffffff, roughness: 0.55, envMapIntensity: 0.5 }),
      shoe = new T.MeshStandardMaterial({ color: 0x14110f, roughness: 0.35 }),
      accent = cloth(o.tie ?? 0xc98a62, 0.6);
    this.id = id;
    this.group = new T.Group();
    this.scale = scale * (o.tall ?? 1);
    this.group.scale.setScalar(this.scale);
    this.top = new T.Group();
    this.group.add(this.top);
    this.top.position.y = 0.93;
    const top = (...k) => {
      for (const x of k) {
        x.position.y -= 0.93;
        this.top.add(x);
      }
    };
    const L0 = o.long ?? 0,
      hem = 0.875 - L0,
      fl = 1 + L0 * 0.36,
      dp = L0 ? 0.026 + L0 * 0.05 : 0,
      rings = [
        [hem - 0.004, 0.14 * fl, 0.092 * fl + dp],
        [hem, 0.158 * fl, 0.108 * fl + dp],
        ...(L0 > 0.15 ? [[mix(hem, 0.92, 0.5), 0.157 * (1 + L0 * 0.2), 0.112 + dp]] : []),
        [Math.max(hem + 0.03, 0.92), 0.157, 0.114 + dp * 0.5],
        [1.06, 0.131, 0.098],
        [1.19, 0.147, 0.108, 0.005],
        [1.3, 0.166, 0.112, 0.004],
        [1.375, 0.168, 0.094, 0],
        [1.42, 0.142, 0.076, -0.002],
        [1.452, 0.092, 0.062, -0.002],
        [1.476, 0.062, 0.055, 0],
        [1.48, 0.045, 0.045, 0],
      ],
      P = (rows, lift, mat, cols) => mesh(drape(rings, rows, lift, 2.35, cols), mat);
    top(
      mesh(
        geo(`torso${L0}`, () => loft(rings, 32, 6, 2.35)),
        coat,
      ),
    );
    const edge = new T.MeshStandardMaterial({
      color: new T.Color(o.coat ?? 0xffffff).multiplyScalar(0.62),
      roughness: 0.8,
      envMapIntensity: 0.4,
    });
    top(
      P(
        [
          [1.462, -0.05, 0.05],
          [1.4, -0.046, 0.046],
          [1.2, -0.004, 0.004],
        ],
        0.004,
        shirt,
      ),
    );
    if (o.tie)
      top(
        P(
          [
            [1.458, -0.011, 0.011],
            [1.44, -0.009, 0.009],
            [1.26, -0.018, 0.018],
            [1.215, -0.003, 0.003],
          ],
          0.008,
          accent,
          3,
        ),
      );
    for (const s of [-1, 1])
      top(
        P(
          [
            [1.462, s * 0.05, s * 0.078],
            [1.39, s * 0.046, s * 0.09],
            [1.36, s * 0.04, s * 0.074],
            [1.19, s * 0.002, s * 0.01],
          ].map(([y, p, q]) => [y, Math.min(p, q), Math.max(p, q)]),
          0.0085,
          edge,
          4,
        ),
      );
    top(
      P(
        [
          [1.2, -0.003, 0.003],
          [hem + 0.01, -0.003, 0.003],
        ],
        0.003,
        edge,
        1,
      ),
    );
    for (let i = 0; i < 2; i++) {
      const g = P(
        [
          [1.13 - i * 0.09 + 0.008, 0.01, 0.026],
          [1.13 - i * 0.09 - 0.008, 0.01, 0.026],
        ],
        0.006,
        shoe,
        2,
      );
      top(g);
    }
    top(
      mesh(
        geo("collar", () =>
          loft(
            [
              [1.45, 0.062, 0.058],
              [1.488, 0.053, 0.053, 0.004],
              [1.497, 0.047, 0.047, 0.004],
            ],
            18,
            2,
            2,
          ),
        ),
        shirt,
      ),
      mesh(rod(0.043, 0.13, 18, 0.047), skin, [0, 1.515, 0.002]),
    );
    // the head turns on its neck
    const head = (this.head = new T.Group());
    head.position.set(0, 1.575 - 0.93, 0);
    this.top.add(head);
    const H = (g, mat, at = [0, 0, 0], turn) => {
      const x = mesh(g, mat, [at[0], at[1] - 1.575, at[2]], turn);
      head.add(x);
      return x;
    };
    H(
      geo("head", () =>
        loft(
          [
            [1.532, 0.018, 0.02, 0.05],
            [1.54, 0.034, 0.036, 0.046],
            [1.565, 0.054, 0.062, 0.026],
            [1.6, 0.066, 0.08, 0.012],
            [1.645, 0.073, 0.09, 0.003],
            [1.69, 0.075, 0.094, -0.004],
            [1.735, 0.068, 0.086, -0.007],
            [1.765, 0.048, 0.062, -0.009],
            [1.78, 0.015, 0.02, -0.01],
          ],
          28,
          4,
          2.15,
        ),
      ),
      skin,
    );
    H(
      geo("nose", () =>
        loft(
          [
            [-0.022, 0.011, 0.012],
            [-0.012, 0.013, 0.015],
            [0.01, 0.008, 0.009, -0.002],
            [0.034, 0.005, 0.004, -0.008],
          ],
          12,
          3,
          2,
        ),
      ),
      skin,
      [0, 1.642, 0.096],
    );
    for (const s of [-1, 1]) {
      H(new T.SphereGeometry(0.017, 12, 10), skin, [s * 0.075, 1.64, -0.004]).scale.set(0.5, 1.3, 0.9);
      H(new T.SphereGeometry(0.0088, 12, 10), shoe, [s * 0.029, 1.667, 0.0865]).scale.set(1, 1.25, 0.5);
      H(box(0.031, 0.005, 0.008, 0.002, 1), hair, [s * 0.03, 1.691, 0.088], [0, s * 0.28, -s * 0.02]);
    }
    H(
      geo(
        "mouth",
        () =>
          new T.TubeGeometry(
            new T.QuadraticBezierCurve3(
              new T.Vector3(-0.019, 0.0025, -0.004),
              new T.Vector3(0, -0.004, 0.004),
              new T.Vector3(0.019, 0.0025, -0.004),
            ),
            10,
            0.0021,
            6,
          ),
      ),
      new T.MeshStandardMaterial({ color: new T.Color(o.skin ?? 0xffffff).multiplyScalar(0.5), roughness: 0.6 }),
      [0, 1.5945, 0.0885],
    );
    if (o.style !== "bald") {
      const cap = H(
        geo("hair", () => new T.SphereGeometry(1, 30, 18, 0, 6.2832, 0, 1.72)),
        hair,
        [0, 1.697, -0.018],
        [-0.52, 0, 0],
      );
      cap.scale.set(0.0845, 0.092, 0.103);
      if (o.style === "bun") H(new T.SphereGeometry(0.044, 18, 14), hair, [0, 1.735, -0.115]);
      if (o.style === "long")
        H(
          geo("long", () =>
            loft(
              [
                [1.5, 0.05, 0.02, -0.075],
                [1.53, 0.072, 0.034, -0.07],
                [1.62, 0.083, 0.05, -0.05],
                [1.7, 0.082, 0.062, -0.035],
                [1.75, 0.05, 0.05, -0.03],
              ],
              20,
              3,
              2.3,
            ),
          ),
          hair,
        );
    } else
      for (const s of [-1, 1])
        H(new T.SphereGeometry(1, 14, 10), hair, [s * 0.066, 1.655, -0.04]).scale.set(0.014, 0.034, 0.05);
    this.gear(o, { H, dark: shoe });
    // arms and legs hang in the figure itself and are set by hand and foot targets
    const arm = (s) => {
      const up = mesh(limb("up", U, 0.055, 0.05, 0.043, 0.041), coat),
        fore = mesh(limb("fore", F - 0.02, 0.041, 0.04, 0.034, 0.031), coat),
        hand = new T.Group(),
        sk = o.glove ? cloth(o.glove, 0.7) : skin;
      hand.add(
        mesh(
          geo("palm", () =>
            loft(
              [
                [0.012, 0.02, 0.016],
                [0, 0.023, 0.017],
                [-0.035, 0.034, 0.016],
                [-0.075, 0.036, 0.014],
                [-0.085, 0.03, 0.01],
              ],
              14,
              3,
              2.6,
            ),
          ),
          sk,
        ),
      );
      for (let i = 0; i < 4; i++)
        hand.add(
          mesh(
            geo("finger", () =>
              loft(
                [
                  [0.004, 0.006, 0.006],
                  [0, 0.0085, 0.008],
                  [-0.04, 0.008, 0.0075],
                  [-0.068, 0.0065, 0.006],
                  [-0.072, 0.003, 0.003],
                ],
                8,
                2,
                2,
              ),
            ),
            sk,
            [-0.026 + i * 0.0172, -0.08, 0],
            [-0.28 - i * 0.05, 0, (i - 1.5) * 0.035],
          ),
        );
      hand.add(mesh(geo("finger"), sk, [s * -0.03, -0.028, 0.006], [-0.5, 0, s * -0.55]));
      hand.add(mesh(rod(0.036, 0.03, 16), shirt, [0, 0.012, 0]));
      this.group.add(up, fore, hand);
      return { up, fore, hand, s };
    };
    const lg = (s) => {
      const up = mesh(limb("thigh", TH, 0.08, 0.078, 0.06, 0.054), leg),
        fore = mesh(limb("shin", SH - 0.03, 0.054, 0.054, 0.043, 0.046), leg),
        foot = mesh(
          geo("shoe", () => {
            const g = loft(
              [
                [-0.045, 0.034, 0.03],
                [-0.035, 0.041, 0.037],
                [0.05, 0.044, 0.034],
                [0.13, 0.045, 0.025, 0.008],
                [0.165, 0.033, 0.017, 0.014],
                [0.175, 0.016, 0.009, 0.018],
              ],
              16,
              3,
              2.6,
            );
            g.rotateX(Math.PI / 2);
            return g;
          }),
          shoe,
        );
      this.group.add(up, fore, foot);
      return { up, fore, foot, s };
    };
    this.arms = { L: arm(1), R: arm(-1) };
    this.legs = [lg(1), lg(-1)];
    this.group.traverse((x) => {
      if (x.isMesh) x.castShadow = x.receiveShadow = true;
    });
    this.a = V();
    this.b = V();
    this.c = V();
    this.d = V();
    this.q = new T.Quaternion();
    this.e = new T.Euler();
    this.walk = 0;
  }
  gear(o, { H, dark }) {
    if (o.gear !== "glasses") return;
    for (const s of [-1, 1]) {
      H(new T.TorusGeometry(0.0205, 0.0026, 8, 26), dark, [s * 0.029, 1.665, 0.0985]);
      H(box(0.003, 0.003, 0.09, 0.001, 1), dark, [s * 0.066, 1.668, 0.05], [0, s * 0.27, 0]);
    }
    H(box(0.016, 0.003, 0.003, 0.001, 1), dark, [0, 1.668, 0.1]);
  }
  // Two bones from a shoulder or a hip to a target; the joint bends towards `pole`.
  bones(up, low, from, to, A, B, pole) {
    const { a, b, c } = this;
    a.copy(to).sub(from);
    let L = a.length();
    const max = (A + B) * 0.995;
    if (L > max) {
      a.multiplyScalar(max / L);
      L = max;
    }
    a.normalize();
    const x = clamp((A * A - B * B + L * L) / (2 * L), -A, A),
      y = Math.sqrt(Math.max(0, A * A - x * x));
    b.copy(pole).addScaledVector(a, -pole.dot(a));
    if (b.lengthSq() < 1e-6) b.set(0, 0, 1);
    b.normalize();
    c.copy(from).addScaledVector(a, x).addScaledVector(b, y);
    up.position.copy(from);
    up.quaternion.setFromUnitVectors(DOWN, b.copy(c).sub(from).normalize());
    this.d.copy(from).addScaledVector(a, L);
    low.position.copy(c);
    low.quaternion.setFromUnitVectors(DOWN, b.copy(this.d).sub(c).normalize());
    return this.d;
  }
  // at: feet; ry: facing; hands and look in the space the figure stands in, each with a weight; walk: metres walked so far.
  pose({
    x = 0,
    y = 0.17,
    z = 0,
    ry = 0,
    L = null,
    R = null,
    look = null,
    walk = 0,
    going = 0,
    idle = 0,
    bow = 0,
    turn = 0,
  }) {
    const g = this.group,
      s = this.scale,
      n = noise(this.id.length * 7 + this.id.charCodeAt(0)) * 6;
    g.position.set(x, y, z);
    g.rotation.y = ry;
    const local = (v, o) => {
      o.set(v.x - x, v.y - y, v.z - z).multiplyScalar(1 / s);
      const c = Math.cos(-ry),
        q = Math.sin(-ry),
        X = o.x * c + o.z * q;
      o.z = -o.x * q + o.z * c;
      o.x = X;
      return o;
    };
    const bob = going * Math.abs(Math.sin(walk * 4.4)) * 0.018,
      breath = Math.sin(idle * 1.5 + n) * 0.004,
      drop = -bow * 0.05 - bob * 0.6;
    this.top.position.y = 0.93 + drop + bob;
    this.top.rotation.set(
      bow * 0.45 + going * 0.05 + breath * 0.8,
      turn + going * Math.sin(walk * 4.4) * 0.06,
      Math.sin(idle * 0.6 + n) * 0.008,
    );
    this.top.updateMatrix();
    const M = this.top.matrix;
    // the head follows what matters, as far as a neck goes
    this.e.set(0, 0, 0);
    if (look) {
      const v = local(look.p ?? look, V()),
        w = look.w ?? 1;
      v.y -= 1.62 + drop;
      const yaw = clamp(Math.atan2(v.x, v.z), -1.15, 1.15) - this.top.rotation.y,
        tilt = clamp(-Math.atan2(v.y, Math.hypot(v.x, v.z)), -0.6, 0.65) - this.top.rotation.x;
      this.e.set(tilt * 0.85 * w, yaw * 0.85 * w, 0, "YXZ");
    }
    this.head.rotation.order = "YXZ";
    this.head.rotation.set(this.e.x, this.e.y + Math.sin(idle * 0.37 + n) * 0.025, 0);
    for (const [k, t] of [
      ["L", L],
      ["R", R],
    ]) {
      const { up, fore, hand, s: side } = this.arms[k],
        S = V()
          .set(side * 0.157, 1.372 - 0.93, -0.002)
          .applyMatrix4(M),
        rest = V().set(side * (0.215 + breath * 0.5), 0.84 + drop, 0.05 + going * Math.sin(walk * 4.4) * side * -0.17),
        goal = rest.clone();
      let w = 0;
      if (t) {
        w = t.w ?? 1;
        local(t.p ?? t, goal);
        w *= 1 - seg(goal.distanceTo(S), 0.95, 1.5);
        const away = goal.clone().sub(S).normalize();
        goal.addScaledVector(away, -0.085);
        goal.lerpVectors(rest, goal, ease(clamp(w)));
      }
      const end = this.bones(up, fore, S, goal, U, F, new T.Vector3(side * (0.35 + w * 0.25), -0.7, -0.6));
      hand.position.copy(end);
      hand.quaternion.copy(fore.quaternion);
      hand.rotateY(side * (0.9 - w * 0.5));
      if (t?.flat) hand.rotateX(-0.5 * w);
    }
    for (const { up, fore, foot, s: side } of this.legs) {
      const ph = walk * 4.4 + (side > 0 ? 0 : Math.PI),
        sw = Math.sin(ph),
        up1 = Math.max(0, Math.cos(ph)),
        hip = V().set(side * 0.076, 0.918 + drop + bob, 0),
        to = V().set(
          side * (0.086 - going * 0.03),
          0.082 + going * up1 * 0.075,
          going * sw * 0.235 + (1 - going) * side * 0.018,
        );
      this.bones(up, fore, hip, to, TH, SH, new T.Vector3(side * 0.12, 0, 1));
      foot.position.copy(this.d);
      foot.position.y -= 0.03;
      foot.rotation.set(going * (sw < 0 ? -sw * -0.05 + up1 * -0.35 : sw * -0.3), side * 0.12 * (1 - going), 0, "YXZ");
      foot.rotation.x = going * (up1 * 0.25 - Math.max(0, sw) * 0.3 + Math.max(0, -sw) * 0.3);
    }
    return this;
  }
}
