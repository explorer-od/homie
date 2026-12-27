// The one renderer, its light and its camera. Each level has a scene of its own; the camera is the same everywhere.
import { T, clamp, ease, mix } from "./shapes.js";
const FOV = 17,
  TAN = Math.tan((FOV * Math.PI) / 360);
export class Stage {
  constructor(canvas, { context } = {}) {
    const r = (this.r = new T.WebGLRenderer({
      canvas,
      context,
      antialias: true,
      alpha: false,
      powerPreference: "high-performance",
    }));
    r.shadowMap.enabled = true;
    r.shadowMap.type = T.PCFShadowMap;
    r.toneMapping = T.NoToneMapping;
    r.setClearColor(0xf7f8fa);
    r.info.autoReset = true;
    this.cam = new T.PerspectiveCamera(FOV, 2, 0.5, 400);
    this.levels = {};
    this.size(960, 360);
  }
  // A scene with the studio's light. span: how much of it can be lit with shadows.
  scene() {
    const s = new T.Scene();
    s.background = new T.Color(0xf7f8fa);
    s.add(new T.HemisphereLight(0xffffff, 0xe2e6ee, 1.9));
    const front = new T.DirectionalLight(0xffffff, 1.0);
    front.position.set(1, 3, 10);
    s.add(front, front.target);
    const sun = new T.DirectionalLight(0xffffff, 1.25);
    sun.castShadow = true;
    sun.shadow.mapSize.set(2048, 2048);
    Object.assign(sun.shadow.camera, { near: 1, far: 120 });
    sun.shadow.radius = 4;
    sun.shadow.bias = -0.0008;
    sun.shadow.normalBias = 0.03;
    s.add(sun, sun.target);
    const floor = new T.Mesh(new T.PlaneGeometry(600, 300), new T.ShadowMaterial({ opacity: 0.09, color: 0x24304a }));
    floor.rotation.x = -Math.PI / 2;
    floor.receiveShadow = true;
    s.add(floor);
    s.sun = sun;
    s.floor = floor;
    return s;
  }
  light(s, x, z, span) {
    const c = s.sun.shadow.camera;
    s.sun.position.set(x - span * 0.42, span * 1.15 + 3, z + span * 0.75);
    s.sun.target.position.set(x, 0, z);
    if (c.right !== span) {
      Object.assign(c, { left: -span, right: span, top: span, bottom: -span });
      c.updateProjectionMatrix();
    }
  }
  size(W, H, device = 1) {
    this.W = W;
    this.H = H;
    this.r.setPixelRatio(Math.min(2, device));
    this.r.setSize(W, H, false);
    this.small = W < 640;
    this.cam.aspect = W / H;
    this.cam.updateProjectionMatrix();
  }
  // Looks at a point from `tilt` above the horizon and `turn` to the side, so that a box of w by h just fits.
  look(x, y, z, { w, h, tilt = 0.1, turn = 0 }) {
    const d = Math.max(h / 2 / TAN, w / 2 / (TAN * this.cam.aspect));
    this.cam.position.set(
      x + Math.sin(turn) * Math.cos(tilt) * d,
      y + Math.sin(tilt) * d,
      z + Math.cos(turn) * Math.cos(tilt) * d,
    );
    this.cam.lookAt(x, y, z);
    this.cam.updateMatrixWorld();
    return d;
  }
  // Where a point is on the screen, in pixels, and whether it can be seen there.
  at(x, y, z) {
    const v = new T.Vector3(x, y, z).project(this.cam);
    return [((v.x + 1) / 2) * this.W, ((1 - v.y) / 2) * this.H, v.z < 1 && Math.abs(v.x) < 1.05 && Math.abs(v.y) < 1.1];
  }
  // How many pixels one step of the scene has at this point.
  scale(point) {
    return this.H / (2 * TAN * this.cam.position.distanceTo(point));
  }
  render(s) {
    this.r.render(s, this.cam);
  }
  free() {
    this.r.dispose();
    this.r.forceContextLoss?.();
  }
}
export { T, clamp, ease, mix };
