// Simple solid shapes, and time as pure functions, so that every movement can be scrubbed.
import * as T from "../../lib/three/three.module.js";
import { RoundedBoxGeometry } from "../../lib/three/RoundedBoxGeometry.js";
export { T };

export const clamp = (x, a = 0, b = 1) => Math.min(b, Math.max(a, x));
export const seg = (t, a, b) => clamp((t - a) / (b - a));
export const ease = (x) => (x < 0.5 ? 4 * x * x * x : 1 - (-2 * x + 2) ** 3 / 2);
export const settle = (x) => (x <= 0 ? 0 : x >= 1 ? 1 : 1 + 2.2 * (x - 1) ** 3 + 1.2 * (x - 1) ** 2);
export const mix = (a, b, x) => a + (b - a) * x;
export const noise = (n) => {
  const x = Math.sin(n * 127.1 + 311.7) * 43758.5453;
  return x - Math.floor(x);
};
export const box = (w, h, d, r = 0.03, n = 3) =>
  new RoundedBoxGeometry(w, h, d, n, Math.min(r, w / 2 - 1e-4, h / 2 - 1e-4, d / 2 - 1e-4));
export const rod = (r, l, n = 28, r2 = r) => new T.CylinderGeometry(r2, r, l, n);
export function mesh(geo, mat, at = [0, 0, 0], turn = [0, 0, 0], shade = true) {
  const m = new T.Mesh(geo, mat);
  m.position.set(...at);
  m.rotation.set(...turn);
  m.castShadow = m.receiveShadow = shade && !mat.transparent;
  return m;
}
export const group = (...kids) => {
  const g = new T.Group();
  const all = kids.flat(9).filter(Boolean);
  if (all.length) g.add(...all);
  return g;
};
export function round(w, h, r) {
  const s = new T.Shape(),
    x = -w / 2,
    y = -h / 2;
  r = Math.min(r, w / 2, h / 2);
  s.moveTo(x + r, y);
  s.lineTo(x + w - r, y);
  s.absarc(x + w - r, y + r, r, -Math.PI / 2, 0);
  s.lineTo(x + w, y + h - r);
  s.absarc(x + w - r, y + h - r, r, 0, Math.PI / 2);
  s.lineTo(x + r, y + h);
  s.absarc(x + r, y + h - r, r, Math.PI / 2, Math.PI);
  s.lineTo(x, y + r);
  s.absarc(x + r, y + r, r, Math.PI, Math.PI * 1.5);
  return s;
}
// A plate with round corners and a small bevel, its faces cut like a cake from the middle, so that no triangle is a sliver.
export function slab(w, h, d, r = 0.06, bevel = 0.012) {
  bevel = Math.min(bevel, d / 2.2);
  const ring = (o) => round(w - o * 2, h - o * 2, Math.max(0.002, r - o * 0.5)).getPoints(8),
    A = ring(bevel),
    B = ring(0),
    n = Math.min(A.length, B.length),
    pos = [],
    nor = [],
    uv = [],
    v = (p, z, m) => {
      pos.push(p.x, p.y, z);
      nor.push(...m);
      uv.push(p.x / w + 0.5, p.y / h + 0.5);
    },
    o = { x: 0, y: 0 },
    F = [0, 0, 1],
    K = [0, 0, -1];
  for (let i = 0; i < n; i++) {
    const j = (i + 1) % n,
      a = A[i],
      b = A[j],
      c = B[i],
      e = B[j];
    if (a.distanceToSquared(b) < 1e-12 && c.distanceToSquared(e) < 1e-12) continue;
    const l = Math.hypot(e.y - c.y, e.x - c.x) || 1,
      N = [(e.y - c.y) / l, (c.x - e.x) / l, 0],
      q = [N[0] * 0.7, N[1] * 0.7, 0.7],
      k = [N[0] * 0.7, N[1] * 0.7, -0.7],
      z = d / 2,
      y = z - bevel;
    v(o, z, F);
    v(a, z, F);
    v(b, z, F);
    v(o, -z, K);
    v(b, -z, K);
    v(a, -z, K);
    v(a, z, F);
    v(c, y, q);
    v(e, y, q);
    v(a, z, F);
    v(e, y, q);
    v(b, z, F);
    v(c, y, q);
    v(c, -y, k);
    v(e, -y, k);
    v(c, y, q);
    v(e, -y, k);
    v(e, y, q);
    v(c, -y, k);
    v(a, -z, K);
    v(b, -z, K);
    v(c, -y, k);
    v(b, -z, K);
    v(e, -y, k);
  }
  const g = new T.BufferGeometry();
  g.setAttribute("position", new T.Float32BufferAttribute(pos, 3));
  g.setAttribute("normal", new T.Float32BufferAttribute(nor, 3));
  g.setAttribute("uv", new T.Float32BufferAttribute(uv, 2));
  return g;
}
