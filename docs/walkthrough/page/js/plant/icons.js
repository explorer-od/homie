// One family of icons, drawn as lines on a 24 by 24 grid. The same drawing is used in the text, on the machines and in the house.
import { h } from "../dom.js";
export const ICON = {
  home: "M3 11 12 4l9 7M5.5 9.5V20h13V9.5M10 20v-6h4v6",
  person: "M12 4a3.6 3.6 0 1 0 0 7.2A3.6 3.6 0 0 0 12 4M5 20c.5-4 3-6 7-6s6.5 2 7 6",
  phone: "M8 3h8a1.5 1.5 0 0 1 1.5 1.5v15A1.5 1.5 0 0 1 16 21H8a1.5 1.5 0 0 1-1.5-1.5v-15A1.5 1.5 0 0 1 8 3M10.5 18h3",
  computer: "M4 5h16v5H4zM4 14h16v5H4zM7 7.5h.01M7 16.5h.01M11 7.5h6M11 16.5h6",
  bathroom: "M12 3a9 9 0 1 0 0 18 9 9 0 0 0 0-18M12 8a4 4 0 1 0 0 8 4 4 0 0 0 0-8M12 11.9h.01",
  kitchen: "M4 8h16M5.5 8c0 3 2.5 4 6.5 4s6.5-1 6.5-4M12 12v3M5 20l1-5h12l1 5zM10 17.5h4",
  fridge: "M6 3h12v18H6zM6 10h12M9 6v1.5M9 13v3M12.5 13.5h3M12.5 16.5h3",
  nightstand: "M19 14.5A7.5 7.5 0 1 1 10 5a6 6 0 0 0 9 9.5M16 4h3l-3 4h3",
  mic: "M12 3a3 3 0 0 0-3 3v5a3 3 0 0 0 6 0V6a3 3 0 0 0-3-3M6 11a6 6 0 0 0 12 0M12 17v4M9 21h6",
  speaker: "M4 9.5h3.5L12 5.5v13L7.5 14.5H4zM15.5 9a4 4 0 0 1 0 6M18 6.5a7.5 7.5 0 0 1 0 11",
  screen: "M3.5 5h17v11h-17zM9 20h6M12 16v4",
  light: "M8.5 14.5a5.5 5.5 0 1 1 7 0c-.8.7-1 1.3-1 2.5h-5c0-1.2-.2-1.8-1-2.5M10 20.5h4",
  button: "M12 4a8 8 0 1 0 0 16 8 8 0 0 0 0-16M12 8.5a3.5 3.5 0 1 0 0 7 3.5 3.5 0 0 0 0-7",
  buzzer: "M6 17V11a6 6 0 0 1 12 0v6M4 17h16M10 20.5h4",
  scale: "M4 6h16M6 6l1 4h10l1-4M5 20l1.5-10h11L19 20zM9 16a3 3 0 0 1 6 0",
  chip: "M7 7h10v10H7zM10 10h4v4h-4zM9.5 7V3.5M14.5 7V3.5M9.5 20.5V17M14.5 20.5V17M7 9.5H3.5M7 14.5H3.5M20.5 9.5H17M20.5 14.5H17",
  link: "M6 9V4M18 9V4M4 9h16v4a5 5 0 0 1-5 5H9a5 5 0 0 1-5-5zM12 18v3.5",
  key: "M8 8.5a4 4 0 1 0 0 8 4 4 0 0 0 0-8M12 12.5h9M18 12.5v3.5M15 12.5v2.5",
  gauge: "M3.5 8h17v8h-17zM7 8v3.5M10.3 8v5M13.7 8v3.5M17 8v5",
  control: "M6 4v16M12 4v16M18 4v16M4 9h4M10 15h4M16 7h4",
  shelf: "M4 4h16v7H4zM4 13h16v7H4zM8 4v7M13 4v7M9 13v7M15 13v7",
  scan: "M4 8V4h4M16 4h4v4M20 16v4h-4M8 20H4v-4M8 9h8M8 12h5M8 15h7",
  stamp: "M9 14c1-2 0-3.5-.5-5a3.6 3.6 0 1 1 7 0c-.5 1.5-1.5 3-.5 5M5 14h14v3.5H5zM6 21h12",
  note: "M9 9H4V4M4.5 9A8.5 8.5 0 1 1 4 14.5M12 8v4.5l3 2",
  arm: "M4 20h7M7.5 20v-4M7.5 16l3-7 7 2M10.5 9a1.5 1.5 0 1 0 0-3 1.5 1.5 0 0 0 0 3M17.5 11v3M15.5 16v-2h4v2",
  envelope: "M3.5 6h17v12h-17zM3.5 7l8.5 6 8.5-6",
  vault: "M4 4h16v15H4zM12 8a3.5 3.5 0 1 0 0 7 3.5 3.5 0 0 0 0-7M12 8v2M12 13v2M8.5 11.5h2M13.5 11.5h2M7 19v2M17 19v2",
  pen: "M4 20l1-4.5L16 4.5l3.5 3.5L8.5 19zM13.5 7l3.5 3.5",
  fit: "M5 4v16M19 4v16M8 12h8M8 12l2.5-2.5M8 12l2.5 2.5M16 12l-2.5-2.5M16 12l-2.5 2.5",
  send: "M3.5 12 20.5 4.5 15 20l-3.5-6.5zM11.5 13.5l9-9",
  socket: "M12 3.5a8.5 8.5 0 1 0 0 17 8.5 8.5 0 0 0 0-17M9 10v3M15 10v3M10.5 16.5h3",
  plug: "M9 3v5M15 3v5M6.5 8h11v3.5a5.5 5.5 0 0 1-11 0zM12 17v4",
  engine:
    "M12 3l1.8 5.2L19 10l-5.2 1.8L12 17l-1.8-5.2L5 10l5.2-1.8zM18.5 15.5l.8 2.2 2.2.8-2.2.8-.8 2.2-.8-2.2-2.2-.8 2.2-.8z",
  tools: "M4 4.5h16v6H4zM4 13.5h16v6H4zM7.5 7.5h.01M7.5 16.5h.01M12 10.5v3",
  clock: "M12 3.5a8.5 8.5 0 1 0 0 17 8.5 8.5 0 0 0 0-17M12 7.5V12l3 2",
  file: "M6 3h8l4 4v14H6zM14 3v4h4M9 12h6M9 15.5h6",
  database: "M5 6.5c0-4 14-4 14 0s-14 4-14 0v11c0 4 14 4 14 0v-11M5 12c0 4 14 4 14 0",
  message: "M4 5h16v11H11l-4.5 4V16H4z",
  question: "M9 9a3 3 0 1 1 4.5 2.6c-1 .6-1.5 1.2-1.5 2.4M12 17.5h.01M12 3.5a8.5 8.5 0 1 0 0 17 8.5 8.5 0 0 0 0-17",
  money: "M3.5 6h17v12h-17zM12 9a3 3 0 1 0 0 6 3 3 0 0 0 0-6M6.5 9h.01M17.5 15h.01",
  code: "M8.5 7 4 12l4.5 5M15.5 7 20 12l-4.5 5M13.5 5l-3 14",
  wave: "M4 10v4M8 7v10M12 4v16M16 7v10M20 10v4",
  trash: "M5 7h14M10 7V4.5h4V7M7 7l1 13h8l1-13M10.5 10.5v6M13.5 10.5v6",
  wait: "M7 3h10M7 21h10M8 3c0 5 8 5 8 9s-8 4-8 9M16 3c0 5-8 5-8 9s8 4 8 9",
  pack: "M4 8l8-4 8 4v8l-8 4-8-4zM4 8l8 4 8-4M12 12v8",
  board: "M4 4h16v16H4zM8 8h5v5H8zM16 8h.01M16 11h.01M8 16.5h8M16 14h.01",
  gear: "M12 8.5a3.5 3.5 0 1 0 0 7 3.5 3.5 0 0 0 0-7M12 3v3M12 18v3M3 12h3M18 12h3M5.6 5.6l2.1 2.1M16.3 16.3l2.1 2.1M18.4 5.6l-2.1 2.1M7.7 16.3l-2.1 2.1",
};
// What a thing is, by colour. Green, amber and red are kept for how it went, and never used here.
export const KIND = {
  device: ["#6a45d1", "#efeafc", "Device"],
  station: ["#1f3f77", "#e8eef8", "Station of homie's core"],
  port: ["#0a7285", "#e0f3f6", "Port and adapter"],
  outside: ["#a92c83", "#fbe9f5", "Outside service"],
  storage: ["#7a5230", "#f5ece4", "Storage"],
  people: ["#3c4659", "#eceff4", "People and phones"],
};
export const icon = (id, size = 22, colour = "currentColor") =>
  h(
    "svg",
    {
      viewBox: "0 0 24 24",
      width: size,
      height: size,
      fill: "none",
      stroke: colour,
      "stroke-width": 1.8,
      "stroke-linecap": "round",
      "stroke-linejoin": "round",
      "aria-hidden": "true",
    },
    h("path", { d: ICON[id] ?? ICON.gear }),
  );
export const chip = (id, kind, size = 34) => {
  const [c, bg] = KIND[kind];
  const e = h(
    "span.chip",
    { style: `width:${size}px;height:${size}px;background:${bg};color:${c}` },
    icon(id, Math.round(size * 0.64)),
  );
  return e;
};
// The same icon on a canvas, for the machines. x, y: its top left corner; s: its size.
export function stroke(g, id, x, y, s, colour, w = 1.8) {
  g.save();
  g.translate(x, y);
  g.scale(s / 24, s / 24);
  g.strokeStyle = colour;
  g.lineWidth = w;
  g.lineCap = g.lineJoin = "round";
  g.stroke(new Path2D(ICON[id] ?? ICON.gear));
  g.restore();
}
