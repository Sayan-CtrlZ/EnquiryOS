"use client";

// Adapted and restyled for QuoteKnit from Peak Chart (shadcn/Tailwind/TypeScript).

import * as React from "react";

/* Card geometry, in card units (540 units wide, 650 tall). */
const CW = 540;
const CH = 650;
const CR = 36;
const HN = CH / CW;
const RN = CR / CW;
const BX = 0.28 * CW;
const BY = 0.14 * CW;

export type PeakChartPalette = "obsidian" | "graphite" | "iris" | "amber";

interface ShadeSpec {
  shape: [number, number, number, number, number];
  color: string;
  opacity: number;
}

interface RimSpec {
  shape: [number, number, number];
  color: string;
  opacity: number;
}

interface PaletteConfig {
  fieldFill: string;
  shades: ShadeSpec[];
  rims: RimSpec[];
  halo: { cx: number; cy: number; sx: number; sy: number; opacity: number; color: string };
  lineColor: string;
  gridColor: string;
  gridAlpha: number;
  dotTop: string;
  dotMid: string;
  dotBottom: string;
  dotGlow: string;
  pulseColor: string;
  guideColor: string;
  surfaceBg: string;
  surfaceBorder: string;
  pillBg: string;
  pillText: string;
  accentText: string;
  accentDot: string;
  badgeBg: string;
  badgeBorder: string;
  badgeText: string;
  mutedText: string;
  subtleBorder: string;
}

const PALETTES: Record<PeakChartPalette, PaletteConfig> = {
  obsidian: {
    fieldFill: "#1a1a1f",
    shades: [
      { shape: [0.46, 0.15, 0.92, 0.34, 0.08], color: "#050507", opacity: 0.98 },
      { shape: [0.68, 0.22, 0.72, 0.32, -0.22], color: "#07070a", opacity: 0.9 },
      { shape: [0.48, 0.62, 0.56, 0.28, -0.25], color: "#52525b", opacity: 0.34 },
      { shape: [0.82, 0.78, 0.42, 0.25, 0.35], color: "#71717a", opacity: 0.18 },
      { shape: [0.5, 1.32, 1.05, 0.44, 0.0], color: "#040406", opacity: 0.92 },
      { shape: [0.05, 0.62, 0.22, 0.92, 0.0], color: "#030304", opacity: 0.45 },
    ],
    rims: [
      { shape: [0.11, -0.032, 0.048], color: "#3f3f46", opacity: 0.55 },
      { shape: [0.058, -0.014, 0.018], color: "#a1a1aa", opacity: 0.45 },
      { shape: [0.032, -0.011, 0.014], color: "#f4f4f5", opacity: 0.34 },
    ],
    halo: { cx: 0.5, cy: 0.6, sx: 0.26, sy: 0.24, opacity: 0.28, color: "#52525b" },
    lineColor: "#f4f4f5",
    gridColor: "#d4d4d8",
    gridAlpha: 0.1,
    dotTop: "#a1a1aa",
    dotMid: "#e4e4e7",
    dotBottom: "#ffffff",
    dotGlow: "#d4d4d8",
    pulseColor: "#e4e4e7",
    guideColor: "rgba(255,255,255,0.2)",
    surfaceBg: "rgba(12,12,15,0.88)",
    surfaceBorder: "rgba(255,255,255,0.16)",
    pillBg: "rgba(255,255,255,0.06)",
    pillText: "#e4e4e7",
    accentText: "#f4f4f5",
    accentDot: "#e4e4e7",
    badgeBg: "rgba(255,255,255,0.08)",
    badgeBorder: "rgba(255,255,255,0.2)",
    badgeText: "#f4f4f5",
    mutedText: "#a1a1aa",
    subtleBorder: "rgba(255,255,255,0.1)",
  },
  graphite: {
    fieldFill: "#151518",
    shades: [
      { shape: [0.46, 0.15, 0.92, 0.34, 0.08], color: "#040405", opacity: 0.98 },
      { shape: [0.68, 0.22, 0.72, 0.32, -0.22], color: "#060608", opacity: 0.9 },
      { shape: [0.48, 0.62, 0.56, 0.28, -0.25], color: "#3f3f46", opacity: 0.36 },
      { shape: [0.82, 0.78, 0.42, 0.25, 0.35], color: "#71717a", opacity: 0.15 },
      { shape: [0.5, 1.32, 1.05, 0.44, 0.0], color: "#030304", opacity: 0.94 },
      { shape: [0.05, 0.62, 0.22, 0.92, 0.0], color: "#020203", opacity: 0.48 },
    ],
    rims: [
      { shape: [0.11, -0.032, 0.048], color: "#323238", opacity: 0.5 },
      { shape: [0.058, -0.014, 0.018], color: "#8a8a93", opacity: 0.38 },
      { shape: [0.032, -0.011, 0.014], color: "#e4e4e7", opacity: 0.28 },
    ],
    halo: { cx: 0.5, cy: 0.6, sx: 0.26, sy: 0.24, opacity: 0.22, color: "#3f3f46" },
    lineColor: "#d4d4d8",
    gridColor: "#a1a1aa",
    gridAlpha: 0.09,
    dotTop: "#71717a",
    dotMid: "#d4d4d8",
    dotBottom: "#f4f4f5",
    dotGlow: "#a1a1aa",
    pulseColor: "#d4d4d8",
    guideColor: "rgba(255,255,255,0.18)",
    surfaceBg: "rgba(10,10,13,0.9)",
    surfaceBorder: "rgba(255,255,255,0.14)",
    pillBg: "rgba(255,255,255,0.05)",
    pillText: "#d4d4d8",
    accentText: "#e4e4e7",
    accentDot: "#a1a1aa",
    badgeBg: "rgba(255,255,255,0.06)",
    badgeBorder: "rgba(255,255,255,0.16)",
    badgeText: "#e4e4e7",
    mutedText: "#9ca3af",
    subtleBorder: "rgba(255,255,255,0.09)",
  },
  iris: {
    fieldFill: "#3a2e8c",
    shades: [
      { shape: [0.46, 0.15, 0.92, 0.34, 0.08], color: "#06060b", opacity: 0.98 },
      { shape: [0.68, 0.22, 0.72, 0.32, -0.22], color: "#080710", opacity: 0.9 },
      { shape: [0.48, 0.62, 0.56, 0.28, -0.25], color: "#705cf2", opacity: 0.56 },
      { shape: [0.82, 0.78, 0.42, 0.25, 0.35], color: "#9280ff", opacity: 0.32 },
      { shape: [0.5, 1.48, 1.05, 0.44, 0.0], color: "#080612", opacity: 0.92 },
      { shape: [0.05, 0.62, 0.22, 0.92, 0.0], color: "#040308", opacity: 0.42 },
    ],
    rims: [
      { shape: [0.115, -0.035, 0.048], color: "#5d4ae0", opacity: 0.88 },
      { shape: [0.062, -0.015, 0.018], color: "#9282ff", opacity: 0.8 },
      { shape: [0.034, -0.012, 0.015], color: "#e3ddff", opacity: 0.62 },
    ],
    halo: { cx: 0.5, cy: 0.62, sx: 0.26, sy: 0.26, opacity: 0.52, color: "#4e3cc7" },
    lineColor: "#beb6ff",
    gridColor: "#9789f5",
    gridAlpha: 0.17,
    dotTop: "#7c6af7",
    dotMid: "#bfb8ff",
    dotBottom: "#f3f0ff",
    dotGlow: "#7d6cf5",
    pulseColor: "#bcb3ff",
    guideColor: "rgba(190,182,255,0.28)",
    surfaceBg: "rgba(16,13,34,0.82)",
    surfaceBorder: "rgba(190,182,255,0.2)",
    pillBg: "rgba(255,255,255,0.09)",
    pillText: "#ded9ff",
    accentText: "#c7beff",
    accentDot: "#a596ff",
    badgeBg: "rgba(124,106,247,0.18)",
    badgeBorder: "rgba(182,171,255,0.34)",
    badgeText: "#e6e2ff",
    mutedText: "#b8b4cc",
    subtleBorder: "rgba(255,255,255,0.11)",
  },
  amber: {
    fieldFill: "#8a4b15",
    shades: [
      { shape: [0.46, 0.15, 0.92, 0.34, 0.08], color: "#090705", opacity: 0.98 },
      { shape: [0.68, 0.22, 0.72, 0.32, -0.22], color: "#0c0805", opacity: 0.9 },
      { shape: [0.48, 0.62, 0.56, 0.28, -0.25], color: "#dd852d", opacity: 0.54 },
      { shape: [0.82, 0.78, 0.42, 0.25, 0.35], color: "#f2aa52", opacity: 0.3 },
      { shape: [0.5, 1.48, 1.05, 0.44, 0.0], color: "#120903", opacity: 0.92 },
      { shape: [0.05, 0.62, 0.22, 0.92, 0.0], color: "#060402", opacity: 0.42 },
    ],
    rims: [
      { shape: [0.115, -0.035, 0.048], color: "#c97422", opacity: 0.88 },
      { shape: [0.062, -0.015, 0.018], color: "#efa24d", opacity: 0.8 },
      { shape: [0.034, -0.012, 0.015], color: "#ffebd1", opacity: 0.62 },
    ],
    halo: { cx: 0.5, cy: 0.62, sx: 0.26, sy: 0.26, opacity: 0.48, color: "#bd661a" },
    lineColor: "#f7c78d",
    gridColor: "#e8a156",
    gridAlpha: 0.17,
    dotTop: "#de862b",
    dotMid: "#f7cb92",
    dotBottom: "#fff4e4",
    dotGlow: "#e38c30",
    pulseColor: "#f7ca90",
    guideColor: "rgba(247,199,141,0.28)",
    surfaceBg: "rgba(31,19,10,0.82)",
    surfaceBorder: "rgba(247,199,141,0.22)",
    pillBg: "rgba(255,255,255,0.09)",
    pillText: "#ffebd2",
    accentText: "#f6c993",
    accentDot: "#f0a54c",
    badgeBg: "rgba(222,134,43,0.18)",
    badgeBorder: "rgba(247,199,141,0.34)",
    badgeText: "#ffefd9",
    mutedText: "#cfc0b0",
    subtleBorder: "rgba(255,255,255,0.11)",
  },
};

const BREATH_GAIN = 0.36;
const GRAIN = 1.6;
const BACKDROP = "#060608";

/* Plot frame and marks. */
const PLOT_X0 = 36;
const PLOT_X1 = 504;
const PLOT_TOP = 148;
const PLOT_BOTTOM = 358;
const LINE_W = 6.2;
const LINE_FALLOFF = 128;
const LINE_POWER = 1.4;
const LINE_CENTER = 10;
const DOT_R = 11.5;
const DOT_DX = 4;
const DOT_DY = 1.5;
const GRID_DX = 42;
const GRID_DY = 38;
const GRID_Y0 = 178;

/* Timeline (seconds). */
const T_GRID = 0.5;
const T_DRAW0 = 0.05;
const T_DRAW = 1.05;
const T_NUM0 = 0.1;
const T_NUM = 0.9;
const T_ARROW = 0.95;
const T_REST = 1.45;
const T_BREATH = 4.6;
const T_MORPH = 0.75;

const MONTH_DATA = [
  60, 75, 91, 110, 120, 122, 116, 106, 96, 89, 88, 95, 112, 150, 339,
  384, 400, 388, 318, 240, 182, 146, 126, 117, 115, 117, 121, 127, 134, 143,
];
const SERIES: Record<string, { data: number[]; labels: string[] }> = {
  Weekly: {
    data: [128, 152, 141, 226, 384, 262, 214],
    labels: ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"],
  },
  Monthly: {
    data: MONTH_DATA,
    labels: MONTH_DATA.map((_, i) => `Day ${i + 1}`),
  },
  Yearly: {
    data: [92, 108, 104, 146, 171, 158, 214, 246, 231, 397, 322, 288],
    labels: ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"],
  },
};

export interface PeakChartStat {
  label: string;
  value: string;
}

export interface PeakChartProps {
  data?: number[];
  labels?: string[];
  value?: number;
  valueSuffix?: string;
  decimals?: number;
  title?: string;
  description?: string;
  caption?: string;
  badgeText?: string;
  stats?: PeakChartStat[];
  updatedText?: string;
  showPeakAxisLabel?: boolean;
  trend?: "up" | "down" | "none";
  periods?: string[];
  period?: string;
  defaultPeriod?: string;
  onPeriodChange?: (period: string) => void;
  palette?: PeakChartPalette;
  width?: number;
  loop?: number;
  backdrop?: boolean;
  formatValue?: (value: number) => string;
  font?: string;
  className?: string;
  style?: React.CSSProperties;
}

const clamp01 = (x: number) => (x < 0 ? 0 : x > 1 ? 1 : x);
const smooth = (x: number) => {
  const t = clamp01(x);
  return t * t * (3 - 2 * t);
};
const easeInOut = (x: number) => {
  const t = clamp01(x);
  return t < 0.5 ? 4 * t * t * t : 1 - Math.pow(-2 * t + 2, 3) / 2;
};
const easeOut = (x: number) => 1 - Math.pow(1 - clamp01(x), 3);
const backOut = (x: number) => {
  const t = clamp01(x);
  const c = 1.9;
  return 1 + (c + 1) * Math.pow(t - 1, 3) + c * Math.pow(t - 1, 2);
};
function erf(x: number) {
  const s = x < 0 ? -1 : 1;
  const a = Math.abs(x);
  const t = 1 / (1 + 0.3275911 * a);
  const y =
    1 -
    ((((1.061405429 * t - 1.453152027) * t + 1.421413741) * t - 0.284496736) * t +
      0.254829592) *
      t *
      Math.exp(-a * a);
  return s * y;
}
const phi = (x: number) => 0.5 * (1 + erf(x / Math.SQRT2));

function sdf(u: number, v: number) {
  const qx = Math.abs(u - 0.5) - (0.5 - RN);
  const qy = Math.abs(v - HN / 2) - (HN / 2 - RN);
  const ox = Math.max(qx, 0);
  const oy = Math.max(qy, 0);
  return Math.sqrt(ox * ox + oy * oy) + Math.min(Math.max(qx, qy), 0) - RN;
}

function rng(seed: number) {
  let s = seed >>> 0;
  return () => {
    s = (s + 0x6d2b79f5) >>> 0;
    let t = s;
    t = Math.imul(t ^ (t >>> 15), t | 1);
    t ^= t + Math.imul(t ^ (t >>> 7), t | 61);
    return ((t ^ (t >>> 14)) >>> 0) / 4294967296;
  };
}

function rgbOf(color: string): [number, number, number] {
  const c = color.trim();
  const hex = /^#([0-9a-f]{6}|[0-9a-f]{3})(?![0-9a-f])/i.exec(c);
  if (hex) {
    const h = hex[1].length === 3 ? hex[1].split("").map((d) => d + d).join("") : hex[1];
    return [parseInt(h.slice(0, 2), 16), parseInt(h.slice(2, 4), 16), parseInt(h.slice(4, 6), 16)];
  }
  const m = /^rgba?\(\s*([\d.]+)[\s,]+([\d.]+)[\s,]+([\d.]+)/i.exec(c);
  return m ? [+m[1], +m[2], +m[3]] : [0, 0, 0];
}

const rgba = (color: string, a: number) => `rgba(${rgbOf(color).join(",")},${a.toFixed(4)})`;

function makeCanvas(w: number, h: number) {
  const c = document.createElement("canvas");
  c.width = Math.max(1, Math.round(w));
  c.height = Math.max(1, Math.round(h));
  return c;
}

function buildField(px: number, seed: number, theme: PaletteConfig) {
  const w = Math.round(px);
  const h = Math.round(px * HN);
  const rest = makeCanvas(w, h);
  const lift = makeCanvas(w, h);
  const c1 = rest.getContext("2d")!;
  const c2 = lift.getContext("2d")!;
  const i1 = c1.createImageData(w, h);
  const i2 = c2.createImageData(w, h);
  const d1 = i1.data;
  const d2 = i2.data;
  const rand = rng(seed);
  const fill = rgbOf(theme.fieldFill);
  const shades = theme.shades.map(({ shape: [cx, cy, sx, sy, th], color, opacity }) => ({
    cx,
    cy,
    isx: 1 / Math.abs(sx),
    isy: 1 / Math.abs(sy),
    c: Math.cos(th),
    s: Math.sin(th),
    rgb: rgbOf(color),
    a: opacity,
  }));
  const rims = theme.rims.map(({ shape: [off, sp, sg], color, opacity }) => ({
    off,
    sp,
    sg,
    rgb: rgbOf(color),
    a: opacity,
  }));
  const k2 = 1 + BREATH_GAIN;
  for (let j = 0; j < h; j++) {
    const v = (j + 0.5) / w;
    for (let i = 0; i < w; i++) {
      const u = (i + 0.5) / w;
      let r = fill[0];
      let g = fill[1];
      let b = fill[2];
      for (const o of shades) {
        const du = u - o.cx;
        const dv = v - o.cy;
        const x = (o.c * du + o.s * dv) * o.isx;
        const y = (-o.s * du + o.c * dv) * o.isy;
        const m = o.a * Math.exp(-0.5 * (x * x + y * y));
        r += m * (o.rgb[0] - r);
        g += m * (o.rgb[1] - g);
        b += m * (o.rgb[2] - b);
      }
      let r2 = r;
      let g2 = g;
      let b2 = b;
      for (const o of rims) {
        const vs = v + o.off;
        const dx = Math.min(u, 1 - u);
        const dy = Math.min(vs, HN - vs);
        const ratio = Math.min(
          1,
          phi((-sdf(u, vs) - o.sp) / o.sg) / Math.max(1e-9, phi((Math.min(dx, dy) - o.sp) / o.sg)),
        );
        const k = 1 - phi((dx - o.sp) / o.sg) * phi((dy - o.sp) / o.sg) * ratio;
        const m = o.a * k;
        r += m * (o.rgb[0] - r);
        g += m * (o.rgb[1] - g);
        b += m * (o.rgb[2] - b);
        const m2 = Math.min(1, m * k2);
        r2 += m2 * (o.rgb[0] - r2);
        g2 += m2 * (o.rgb[1] - g2);
        b2 += m2 * (o.rgb[2] - b2);
      }
      const n = (rand() + rand() + rand() - 1.5) * 2 * GRAIN;
      const p = (j * w + i) * 4;
      d1[p] = r + n;
      d1[p + 1] = g + n;
      d1[p + 2] = b + n;
      d1[p + 3] = 255;
      d2[p] = r2 + n;
      d2[p + 1] = g2 + n;
      d2[p + 2] = b2 + n;
      d2[p + 3] = 255;
    }
  }
  c1.putImageData(i1, 0, 0);
  c2.putImageData(i2, 0, 0);
  return { rest, lift };
}

function buildHalo(px: number, theme: PaletteConfig) {
  const s = 0.25;
  const w = Math.max(8, Math.round(((CW + 2 * BX) * px * s) / CW));
  const h = Math.max(8, Math.round(((CH + 2 * BY) * px * s) / CW));
  const c = makeCanvas(w, h);
  const ctx = c.getContext("2d")!;
  const img = ctx.createImageData(w, h);
  const [hr, hg, hb] = rgbOf(theme.halo.color);
  for (let j = 0; j < h; j++) {
    const v = (((j + 0.5) / h) * (CH + 2 * BY) - BY) / CW;
    for (let i = 0; i < w; i++) {
      const u = (((i + 0.5) / w) * (CW + 2 * BX) - BX) / CW;
      const a = (u - theme.halo.cx) / theme.halo.sx;
      const e = (v - theme.halo.cy) / theme.halo.sy;
      const k = Math.exp(-0.5 * (a * a + e * e)) * theme.halo.opacity;
      const p = (j * w + i) * 4;
      img.data[p] = hr;
      img.data[p + 1] = hg;
      img.data[p + 2] = hb;
      img.data[p + 3] = Math.min(255, k * 255);
    }
  }
  ctx.putImageData(img, 0, 0);
  return c;
}

function buildGrid(px: number, theme: PaletteConfig) {
  const w = Math.round(px);
  const h = Math.round(px * HN);
  const c = makeCanvas(w, h);
  const ctx = c.getContext("2d")!;
  const s = px / CW;
  ctx.scale(s, s);
  ctx.strokeStyle = theme.gridColor;
  ctx.lineWidth = 1;
  ctx.beginPath();
  for (let k = -5; k <= 5; k++) {
    const x = CW / 2 + GRID_DX * k;
    ctx.moveTo(x, 128);
    ctx.lineTo(x, 386);
  }
  for (let k = 0; k <= 5; k++) {
    const y = GRID_Y0 + GRID_DY * k;
    if (y > 372) continue;
    ctx.moveTo(PLOT_X0, y);
    ctx.lineTo(PLOT_X1, y);
  }
  ctx.stroke();
  const mw = 64;
  const mh = Math.round(64 * HN);
  const m = makeCanvas(mw, mh);
  const mc = m.getContext("2d")!;
  const img = mc.createImageData(mw, mh);
  for (let j = 0; j < mh; j++) {
    const y = ((j + 0.5) / mh) * CH;
    const my = smooth((y - 120) / 80) * (1 - smooth((y - 340) / 56));
    for (let i = 0; i < mw; i++) {
      const x = ((i + 0.5) / mw) * CW;
      const mx = Math.exp(-0.5 * Math.pow((x - CW / 2) / 145, 2));
      img.data[(j * mw + i) * 4 + 3] = Math.round(255 * theme.gridAlpha * mx * my);
    }
  }
  mc.putImageData(img, 0, 0);
  ctx.setTransform(1, 0, 0, 1, 0, 0);
  ctx.globalCompositeOperation = "destination-in";
  ctx.imageSmoothingEnabled = true;
  ctx.drawImage(m, 0, 0, w, h);
  return c;
}

function grainTile() {
  const base = rgbOf(BACKDROP);
  const n = 160;
  const c = makeCanvas(n, n);
  const ctx = c.getContext("2d")!;
  const img = ctx.createImageData(n, n);
  const rand = rng(7);
  for (let p = 0; p < n * n * 4; p += 4) {
    const k = (rand() + rand() + rand() - 1.5) * 2 * GRAIN;
    img.data[p] = base[0] + k;
    img.data[p + 1] = base[1] + k;
    img.data[p + 2] = base[2] + k;
    img.data[p + 3] = 255;
  }
  ctx.putImageData(img, 0, 0);
  return c.toDataURL();
}

type Curve = { ys: Float32Array; peakX: number; peakIdx: number; lo: number; hi: number; n: number };

function buildCurve(data: number[]): Curve {
  const vals = data.length >= 2 ? data : data.length === 1 ? [data[0], data[0]] : [0, 0];
  const n = vals.length;
  let lo = Infinity;
  let hi = -Infinity;
  let pk = 0;
  for (let i = 0; i < n; i++) {
    if (vals[i] < lo) lo = vals[i];
    if (vals[i] > hi) {
      hi = vals[i];
      pk = i;
    }
  }
  const span = hi - lo || 1;
  const yv = vals.map((v) =>
    hi === lo ? (PLOT_TOP + PLOT_BOTTOM) / 2 : PLOT_TOP + (1 - (v - lo) / span) * (PLOT_BOTTOM - PLOT_TOP),
  );
  const h = (PLOT_X1 - PLOT_X0) / (n - 1);
  const sl: number[] = [];
  for (let i = 0; i < n - 1; i++) sl.push((yv[i + 1] - yv[i]) / h);
  const m: number[] = [sl[0]];
  for (let i = 1; i < n - 1; i++) {
    const a = sl[i - 1];
    const b = sl[i];
    m.push((Math.sign(a) + Math.sign(b)) * Math.min(Math.abs(a), Math.abs(b), 0.25 * Math.abs(a + b)));
  }
  m.push(sl[n - 2]);
  const ys = new Float32Array(CW + 1);
  for (let x = 0; x <= CW; x++) {
    let y: number;
    if (x <= PLOT_X0) y = yv[0] + (x - PLOT_X0) * m[0];
    else if (x >= PLOT_X1) y = yv[n - 1] + (x - PLOT_X1) * m[n - 1];
    else {
      const t = (x - PLOT_X0) / h;
      const i = Math.min(n - 2, Math.floor(t));
      const f = t - i;
      const f2 = f * f;
      const f3 = f2 * f;
      y =
        (2 * f3 - 3 * f2 + 1) * yv[i] +
        (f3 - 2 * f2 + f) * h * m[i] +
        (-2 * f3 + 3 * f2) * yv[i + 1] +
        (f3 - f2) * h * m[i + 1];
    }
    ys[x] = y;
  }
  return { ys, peakX: PLOT_X0 + pk * h, peakIdx: pk, lo, hi, n };
}

function curveY(ys: Float32Array, x: number) {
  const xc = Math.max(0, Math.min(CW, x));
  const i = Math.min(CW - 1, Math.floor(xc));
  const f = xc - i;
  return ys[i] * (1 - f) + ys[i + 1] * f;
}

const lineAlpha = (d: number) => Math.exp(-Math.pow(Math.abs(d) / LINE_FALLOFF, LINE_POWER));

type Frame = {
  grid: number;
  draw: number;
  erase: number;
  dotS: number;
  dotA: number;
  num: number;
  numA: number;
  numY: number;
  arrow: number;
  arrowA: number;
  breath: number;
};

function inverseEase(target: number) {
  let lo = 0;
  let hi = 1;
  for (let i = 0; i < 24; i++) {
    const m = (lo + hi) / 2;
    if (easeInOut(m) < target) lo = m;
    else hi = m;
  }
  return (lo + hi) / 2;
}

function frameAt(t: number, loop: number): Frame {
  const f: Frame = {
    grid: smooth(t / T_GRID),
    draw: easeInOut((t - T_DRAW0) / T_DRAW),
    erase: 0,
    dotS: backOut((t - T_DRAW0) / 0.4),
    dotA: smooth((t - T_DRAW0) / 0.2),
    num: easeOut((t - T_NUM0) / T_NUM),
    numA: smooth((t - T_NUM0) / 0.45),
    numY: 1 - easeOut((t - T_NUM0) / 0.7),
    arrow: backOut((t - T_ARROW) / 0.45),
    arrowA: smooth((t - T_ARROW) / 0.18),
    breath: 0,
  };
  if (loop > 0) {
    const L = loop;
    const out = (a: number, d: number) => 1 - smooth((t - (L - a)) / d);
    f.erase = easeInOut((t - (L - 1.4)) / 1.15);
    const dk = out(1.05, 0.45);
    f.dotA *= dk;
    f.dotS *= 0.6 + 0.4 * dk;
    const nk = out(1.3, 0.55);
    f.numA *= nk;
    f.arrowA *= nk;
    f.numY -= (1 - nk) * 0.7;
    f.grid *= out(1.1, 0.85);
    const s = (((t - (L - 2.2)) % L) + L) % L;
    f.breath = s < T_BREATH ? Math.pow(Math.sin((Math.PI * s) / T_BREATH), 2) : 0;
  } else if (t > T_REST) {
    f.breath = 0.55 * Math.pow(Math.sin((Math.PI * (t - T_REST)) / 7), 2);
  }
  return f;
}

export function PeakChart({
  data,
  labels,
  value = 400,
  valueSuffix = "%",
  decimals = 0,
  title = "Sample Enquiry Volume",
  description,
  caption,
  badgeText,
  stats,
  updatedText = "Sample data",
  showPeakAxisLabel = false,
  trend = "up",
  periods = ["Weekly", "Monthly", "Yearly"],
  period,
  defaultPeriod = "Monthly",
  onPeriodChange,
  palette = "obsidian",
  width = 392,
  loop = 0,
  backdrop = false,
  formatValue,
  font = "var(--font-sans)",
  className,
  style,
}: PeakChartProps) {
  const theme = PALETTES[palette];
  const [innerPeriod, setInnerPeriod] = React.useState(defaultPeriod);
  const current = period ?? innerPeriod;
  const [open, setOpen] = React.useState(false);
  const [grain, setGrain] = React.useState<string | null>(null);
  const u = width / CW;
  const series = data ?? SERIES[current]?.data ?? MONTH_DATA;
  const builtIn = SERIES[current];
  const pointLabels =
    labels ?? (builtIn && builtIn.data.length === series.length ? builtIn.labels : undefined);

  const initialCurve = React.useMemo(() => buildCurve(series), [series]);
  const startLabel = pointLabels?.[0] ?? "";
  const endLabel = pointLabels?.[pointLabels.length - 1] ?? "";
  const peakLabel = pointLabels?.[initialCurve.peakIdx] ?? "";

  const rootRef = React.useRef<HTMLDivElement>(null);
  const cardRef = React.useRef<HTMLDivElement>(null);
  const canvasRef = React.useRef<HTMLCanvasElement>(null);
  const digitsRef = React.useRef<HTMLSpanElement>(null);
  const numRef = React.useRef<HTMLDivElement>(null);
  const arrowRef = React.useRef<SVGSVGElement>(null);
  const readRef = React.useRef<HTMLDivElement>(null);
  const readValRef = React.useRef<HTMLSpanElement>(null);
  const readLabRef = React.useRef<HTMLSpanElement>(null);
  const pillRef = React.useRef<HTMLButtonElement>(null);
  const menuRef = React.useRef<HTMLDivElement>(null);

  const live = React.useRef({
    curve: initialCurve,
    from: null as Curve | null,
    morph: 1,
    labels: pointLabels,
    value,
    shownValue: 0,
    valueFrom: 0,
    valueT: 1,
    hover: null as number | null,
    hoverX: 0,
    hoverMix: 0,
    fmt: formatValue,
    suffix: valueSuffix,
    decimals,
    loop,
    kick: () => {},
  });

  React.useEffect(() => {
    live.current.labels = pointLabels;
    live.current.fmt = formatValue;
    live.current.suffix = valueSuffix;
    live.current.decimals = decimals;
    live.current.loop = loop;
  }, [pointLabels, formatValue, valueSuffix, decimals, loop]);

  const key = series.join(",");
  const firstData = React.useRef(true);
  React.useEffect(() => {
    if (firstData.current) {
      firstData.current = false;
      return;
    }
    const L = live.current;
    const next = buildCurve(series);
    const t = easeInOut(L.morph);
    if (L.from && L.morph < 1) {
      const ys = new Float32Array(CW + 1);
      for (let x = 0; x <= CW; x++) ys[x] = L.from.ys[x] + (L.curve.ys[x] - L.from.ys[x]) * t;
      L.from = { ...L.curve, ys, peakX: L.from.peakX + (L.curve.peakX - L.from.peakX) * t };
    } else L.from = L.curve;
    L.curve = next;
    L.morph = 0;
    L.kick();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [key]);

  React.useEffect(() => {
    const L = live.current;
    if (L.value === value) return;
    L.valueFrom = L.shownValue;
    L.value = value;
    L.valueT = 0;
    L.kick();
  }, [value]);

  React.useEffect(() => {
    if (backdrop && !grain) setGrain(grainTile());
  }, [backdrop, grain]);

  React.useEffect(() => {
    const canvas = canvasRef.current;
    const card = cardRef.current;
    if (!canvas || !card) return;
    const ctx = canvas.getContext("2d");
    if (!ctx) return;
    const L = live.current;
    const reduce = typeof matchMedia !== "undefined" && matchMedia("(prefers-reduced-motion: reduce)").matches;
    const dpr = Math.min(2, Math.max(1, window.devicePixelRatio || 1));
    const bxc = Math.ceil(BX * u);
    const byc = Math.ceil(BY * u);
    const bx = bxc * dpr;
    const by = byc * dpr;
    canvas.width = Math.ceil(CW * u * dpr + 2 * bx);
    canvas.height = Math.ceil(CH * u * dpr + 2 * by);
    canvas.style.left = `${-bxc}px`;
    canvas.style.top = `${-byc}px`;
    canvas.style.width = `${canvas.width / dpr}px`;
    canvas.style.height = `${canvas.height / dpr}px`;
    const fieldPx = Math.min(width * dpr, Math.max(width, 640));
    const { rest: field, lift: bright } = buildField(fieldPx, palette === "amber" ? 23 : 11, theme);
    const grid = buildGrid(width * dpr, theme);
    const halo = buildHalo(width, theme);
    const tLand = (frac: number) => T_DRAW0 + T_DRAW * inverseEase(frac);

    let clock = reduce ? T_REST + 0.01 : 0;
    let started = reduce;
    let visible = true;
    let raf = 0;
    let last = performance.now();

    const roundRect = () => {
      ctx.beginPath();
      ctx.moveTo(CR, 0);
      ctx.arcTo(CW, 0, CW, CH, CR);
      ctx.arcTo(CW, CH, 0, CH, CR);
      ctx.arcTo(0, CH, 0, 0, CR);
      ctx.arcTo(0, 0, CW, 0, CR);
      ctx.closePath();
    };

    const draw = (dt: number) => {
      const loopS = L.loop > 0 ? Math.max(6, L.loop) : 0;
      const hovering = L.hover !== null;
      if (started && !reduce) {
        const tl = loopS ? clock % loopS : clock;
        const frozen = hovering && tl >= T_REST && (!loopS || tl < loopS - 2.2);
        if (!frozen) clock += dt;
      }
      const t = loopS ? clock % loopS : clock;
      const F = started ? frameAt(t, loopS) : frameAt(0, 0);
      if (reduce) {
        F.breath = 0;
      }

      if (L.morph < 1) L.morph = reduce ? 1 : Math.min(1, L.morph + dt / T_MORPH);
      const mk = easeInOut(L.morph);
      const C = L.curve;
      const ys = L.from && L.morph < 1 ? new Float32Array(CW + 1) : C.ys;
      if (ys !== C.ys && L.from) {
        for (let x = 0; x <= CW; x++) ys[x] = L.from.ys[x] + (C.ys[x] - L.from.ys[x]) * mk;
      }
      const peakX = L.from && L.morph < 1 ? L.from.peakX + (C.peakX - L.from.peakX) * mk : C.peakX;
      const lo = L.from && L.morph < 1 ? L.from.lo + (C.lo - L.from.lo) * mk : C.lo;
      const hi = L.from && L.morph < 1 ? L.from.hi + (C.hi - L.from.hi) * mk : C.hi;

      const landed = t >= tLand((peakX + DOT_DX) / CW) && F.erase <= 0 && F.dotA > 0.99;
      const wantHover = hovering && (landed || reduce);
      if (L.hover !== null) {
        L.hoverX = reduce ? L.hover : L.hoverX + (L.hover - L.hoverX) * (1 - Math.exp(-dt * 14));
      }
      L.hoverMix = reduce
        ? wantHover
          ? 1
          : 0
        : L.hoverMix + ((wantHover ? 1 : 0) - L.hoverMix) * (1 - Math.exp(-dt * 10));

      if (L.valueT < 1) L.valueT = reduce ? 1 : Math.min(1, L.valueT + dt / 0.9);
      const target = L.valueFrom + (L.value - L.valueFrom) * easeOut(L.valueT);
      const shown = target * F.num;
      L.shownValue = shown;
      if (digitsRef.current) {
        const txt = shown.toLocaleString("en-US", {
          minimumFractionDigits: L.decimals,
          maximumFractionDigits: L.decimals,
        });
        if (digitsRef.current.textContent !== txt) digitsRef.current.textContent = txt;
      }
      if (numRef.current) {
        numRef.current.style.opacity = String(F.numA);
        numRef.current.style.transform = `translateY(${(F.numY * 6 * u).toFixed(2)}px)`;
        const blur = Math.abs(F.numY) * 5 * u;
        numRef.current.style.filter = blur > 0.05 ? `blur(${blur.toFixed(2)}px)` : "";
      }
      if (arrowRef.current) {
        arrowRef.current.style.opacity = String(F.arrowA);
        arrowRef.current.style.transform = `scale(${Math.max(0, F.arrow).toFixed(3)})`;
      }

      ctx.setTransform(1, 0, 0, 1, 0, 0);
      ctx.clearRect(0, 0, canvas.width, canvas.height);
      const s = dpr * u;
      ctx.setTransform(s, 0, 0, s, bx, by);
      ctx.imageSmoothingEnabled = true;
      ctx.imageSmoothingQuality = "high";
      ctx.drawImage(halo, -BX, -BY, CW + 2 * BX, CH + 2 * BY);
      ctx.save();
      roundRect();
      ctx.clip();
      ctx.drawImage(field, 0, 0, CW, CH);
      if (F.breath > 0.001) {
        ctx.globalAlpha = F.breath;
        ctx.drawImage(bright, 0, 0, CW, CH);
      }
      if (F.grid > 0.001) {
        ctx.globalAlpha = F.grid;
        ctx.drawImage(grid, 0, 0, CW, CH);
      }
      ctx.globalAlpha = F.grid * 0.65;
      ctx.strokeStyle = "rgba(255,255,255,0.1)";
      ctx.lineWidth = 1;
      ctx.beginPath();
      ctx.moveTo(PLOT_X0, PLOT_BOTTOM + 18);
      ctx.lineTo(PLOT_X1, PLOT_BOTTOM + 18);
      ctx.stroke();
      ctx.globalAlpha = 1;

      const x0 = F.erase * CW;
      const x1 = F.draw * CW;
      if (x1 - x0 > 0.5) {
        const g = ctx.createLinearGradient(0, 0, CW, 0);
        const head = 0.95 * (1 - smooth((F.draw - 0.8) / 0.2));
        for (let i = 0; i <= 54; i++) {
          const x = (i / 54) * CW;
          let a = lineAlpha(x - peakX - LINE_CENTER);
          if (head > 0.001 && x <= x1 + 10) a = Math.max(a, head * Math.exp(-Math.max(0, x1 - x) / 70));
          if (F.erase > 0) a *= smooth((x - x0) / 60);
          g.addColorStop(i / 54, rgba(theme.lineColor, a));
        }
        ctx.strokeStyle = g;
        ctx.lineWidth = LINE_W;
        ctx.lineCap = "round";
        ctx.lineJoin = "round";
        ctx.beginPath();
        const a = Math.floor(x0);
        ctx.moveTo(x0, curveY(ys, x0));
        for (let x = a + 1; x < x1; x++) ctx.lineTo(x, ys[x]);
        ctx.lineTo(x1, curveY(ys, x1));
        ctx.stroke();
      }

      if (F.dotA > 0.001) {
        const restX = peakX + DOT_DX;
        const baseX = Math.min(x1, restX);
        const dx = baseX + (L.hoverX - baseX) * L.hoverMix;
        const dy = curveY(ys, dx) + DOT_DY * (1 - L.hoverMix) * clamp01(baseX / restX);

        ctx.save();
        ctx.globalAlpha = F.dotA * clamp01(baseX / restX);
        ctx.strokeStyle = theme.guideColor;
        ctx.lineWidth = 1.2;
        ctx.setLineDash([4, 6]);
        ctx.beginPath();
        ctx.moveTo(dx, dy + DOT_R * 0.8);
        ctx.lineTo(dx, PLOT_BOTTOM + 18);
        ctx.stroke();
        ctx.restore();

        const sinceLand = t - tLand(restX / CW);
        const pulse = sinceLand > 0 && sinceLand < 1.1 && !reduce ? sinceLand / 1.1 : -1;
        ctx.globalAlpha = F.dotA;
        ctx.translate(dx, dy);
        ctx.scale(F.dotS, F.dotS);
        const boost = pulse >= 0 ? Math.sin(Math.PI * Math.min(1, pulse * 1.6)) : 0;
        const hg = ctx.createRadialGradient(0, 0, 0, 0, 0, 28);
        const ha = (a: number) => rgba(theme.dotGlow, Math.min(1, a * (1 + 0.85 * boost)));
        hg.addColorStop(0, ha(0.45));
        hg.addColorStop(0.5, ha(0.32));
        hg.addColorStop(0.75, ha(0.12));
        hg.addColorStop(1, ha(0));
        ctx.fillStyle = hg;
        ctx.beginPath();
        ctx.arc(0, 0, 28, 0, Math.PI * 2);
        ctx.fill();
        if (pulse >= 0) {
          const r = DOT_R + 24 * easeOut(pulse);
          ctx.strokeStyle = rgba(theme.pulseColor, 0.55 * (1 - pulse) * (1 - pulse));
          ctx.lineWidth = 2.0 * (1 - pulse) + 0.6;
          ctx.beginPath();
          ctx.arc(0, 0, r, 0, Math.PI * 2);
          ctx.stroke();
        }
        const bg = ctx.createLinearGradient(0, -DOT_R, 0, DOT_R);
        bg.addColorStop(0, theme.dotTop);
        bg.addColorStop(0.48, theme.dotMid);
        bg.addColorStop(1, theme.dotBottom);
        ctx.fillStyle = bg;
        ctx.beginPath();
        ctx.arc(0, 0, DOT_R, 0, Math.PI * 2);
        ctx.fill();
        ctx.setTransform(s, 0, 0, s, bx, by);
        ctx.globalAlpha = 1;

        const rd = readRef.current;
        if (rd) {
          rd.style.opacity = L.hoverMix.toFixed(3);
          rd.style.transform = `translate(${(dx * u).toFixed(1)}px, ${((dy - 24) * u).toFixed(1)}px) translate(-50%, -100%) scale(${(0.92 + 0.08 * L.hoverMix).toFixed(3)})`;
          if (L.hoverMix > 0.01) {
            const v = lo + ((PLOT_BOTTOM - curveY(ys, dx)) / (PLOT_BOTTOM - PLOT_TOP)) * (hi - lo);
            const txt = L.fmt ? L.fmt(v) : `${Math.round(v).toLocaleString("en-US")}${L.suffix}`;
            if (readValRef.current && readValRef.current.textContent !== txt) readValRef.current.textContent = txt;
            const n = C.n;
            const idx = Math.round(
              ((Math.max(PLOT_X0, Math.min(PLOT_X1, dx)) - PLOT_X0) / (PLOT_X1 - PLOT_X0)) * (n - 1),
            );
            const lab = L.labels?.[idx] ?? "";
            if (readLabRef.current && readLabRef.current.textContent !== lab) readLabRef.current.textContent = lab;
            if (readLabRef.current) readLabRef.current.style.display = lab ? "" : "none";
          }
        }
      }
      ctx.restore();
    };

    const busy = () => {
      if (!started) return false;
      if (reduce) return L.morph < 1 || Math.abs(L.hoverMix - (L.hover !== null ? 1 : 0)) > 0.001;
      return true;
    };
    const tick = () => {
      raf = 0;
      const now = performance.now();
      const dt = Math.min(0.1, Math.max(0, (now - last) / 1000));
      last = now;
      draw(dt);
      if (visible && !document.hidden && busy()) raf = requestAnimationFrame(tick);
    };
    const kick = () => {
      if (!raf && visible && !document.hidden) {
        last = performance.now();
        raf = requestAnimationFrame(tick);
      }
    };
    L.kick = kick;
    draw(0);
    const io = new IntersectionObserver(
      ([e]) => {
        visible = e.isIntersecting;
        if (visible) {
          started = true;
          kick();
        } else if (raf) {
          cancelAnimationFrame(raf);
          raf = 0;
        }
      },
      { rootMargin: "140px 0px" },
    );
    io.observe(card);
    const onVis = () => {
      if (!document.hidden) kick();
    };
    document.addEventListener("visibilitychange", onVis);
    return () => {
      io.disconnect();
      document.removeEventListener("visibilitychange", onVis);
      if (raf) cancelAnimationFrame(raf);
      L.kick = () => {};
    };
  }, [width, u, palette, theme]);

  React.useEffect(() => {
    if (!open) return;
    const down = (e: PointerEvent) => {
      const t = e.target as Node;
      if (menuRef.current?.contains(t) || pillRef.current?.contains(t)) return;
      setOpen(false);
    };
    const keyDown = (e: KeyboardEvent) => {
      if (e.key === "Escape") {
        setOpen(false);
        pillRef.current?.focus();
      }
    };
    window.addEventListener("pointerdown", down);
    window.addEventListener("keydown", keyDown);
    return () => {
      window.removeEventListener("pointerdown", down);
      window.removeEventListener("keydown", keyDown);
    };
  }, [open]);

  const choose = (p: string) => {
    setOpen(false);
    if (p === current) return;
    if (period === undefined) setInnerPeriod(p);
    onPeriodChange?.(p);
  };

  const onMove = (e: React.PointerEvent) => {
    const r = cardRef.current!.getBoundingClientRect();
    const x = ((e.clientX - r.left) / r.width) * CW;
    const L = live.current;
    const nx = Math.max(PLOT_X0, Math.min(PLOT_X1, x));
    if (L.hover === null && L.hoverMix < 0.02) L.hoverX = nx;
    L.hover = nx;
    L.kick();
  };
  const onLeave = () => {
    live.current.hover = null;
    live.current.kick();
  };

  const px = (n: number) => `${(n * u).toFixed(3)}px`;
  const scaledMin = (n: number, min: number) => `${Math.max(min, n * u).toFixed(2)}px`;
  const finalDigits = value.toLocaleString("en-US", {
    minimumFractionDigits: decimals,
    maximumFractionDigits: decimals,
  });

  const cardEl = (
    <div
      ref={cardRef}
      data-peak-chart=""
      style={{
        position: "relative",
        width,
        height: Math.round(width * HN),
        borderRadius: px(CR),
        flex: "none",
        fontFamily: font,
        color: "#fff",
        userSelect: "none",
        WebkitUserSelect: "none",
        boxShadow: "inset 0 1px 0 rgba(255,255,255,0.14), inset 0 0 0 1px rgba(255,255,255,0.09)",
      }}
    >
      <canvas
        ref={canvasRef}
        aria-hidden
        style={{ position: "absolute", left: 0, top: 0, pointerEvents: "none" }}
      />

      {/* Top metadata bar */}
      <div
        style={{
          position: "absolute",
          left: px(36),
          right: px(36),
          top: px(30),
          display: "flex",
          alignItems: "center",
          justifyContent: "space-between",
          gap: px(12),
          zIndex: 4,
        }}
      >
        <p
          data-part="updated"
          style={{
            margin: 0,
            whiteSpace: "nowrap",
            fontSize: scaledMin(14.5, 10),
            fontWeight: 500,
            color: theme.mutedText,
          }}
        >
          {updatedText}
        </p>

        <button
          ref={pillRef}
          type="button"
          aria-haspopup="listbox"
          aria-expanded={open}
          onClick={() => setOpen((o) => !o)}
          style={{
            height: Math.max(36, 38 * u),
            borderRadius: 999,
            border: `1px solid ${theme.surfaceBorder}`,
            padding: `0 ${Math.max(12, 16 * u)}px`,
            display: "inline-flex",
            alignItems: "center",
            gap: Math.max(5, 7 * u),
            background: theme.pillBg,
            backdropFilter: "blur(10px)",
            WebkitBackdropFilter: "blur(10px)",
            cursor: "pointer",
            color: theme.pillText,
            fontFamily: font,
            fontSize: scaledMin(16.5, 11.5),
            fontWeight: 450,
            outlineOffset: 2,
          }}
        >
          <span data-part="period">{current}</span>
          <svg
            viewBox="0 0 12 7"
            aria-hidden
            style={{
              flex: "none",
              width: Math.max(8, 10.5 * u),
              height: Math.max(5, 6.2 * u),
              overflow: "visible",
              transition: "transform .2s ease",
              transform: open ? "rotate(180deg)" : "none",
            }}
          >
            <path
              d="M0.8 0.8 L6 6 L11.2 0.8"
              fill="none"
              stroke={theme.pillText}
              strokeWidth={1.35}
              strokeLinecap="round"
              strokeLinejoin="round"
              vectorEffect="non-scaling-stroke"
            />
          </svg>
        </button>
      </div>

      {/* Period dropdown menu */}
      <div
        ref={menuRef}
        role="listbox"
        aria-label="Period"
        style={{
          position: "absolute",
          right: px(36),
          top: `calc(${px(30)} + ${Math.max(36, 38 * u) + 6}px)`,
          minWidth: Math.max(118, 152 * u),
          padding: Math.max(4, 6 * u),
          borderRadius: Math.max(12, 16 * u),
          zIndex: 10,
          background: theme.surfaceBg,
          border: `1px solid ${theme.surfaceBorder}`,
          boxShadow: "0 18px 40px -12px rgba(0,0,0,0.72), inset 0 1px 0 rgba(255,255,255,0.08)",
          backdropFilter: "blur(18px) saturate(140%)",
          WebkitBackdropFilter: "blur(18px) saturate(140%)",
          transformOrigin: "top right",
          transition: "opacity .18s ease, transform .22s cubic-bezier(.2,.9,.3,1.2), visibility .22s",
          opacity: open ? 1 : 0,
          transform: open ? "none" : `translateY(${px(-6)}) scale(0.96)`,
          visibility: open ? "visible" : "hidden",
        }}
      >
        {periods.map((p) => (
          <button
            key={p}
            type="button"
            role="option"
            aria-selected={p === current}
            onClick={() => choose(p)}
            style={{
              display: "flex",
              alignItems: "center",
              justifyContent: "space-between",
              width: "100%",
              height: Math.max(36, 36 * u),
              padding: `0 ${Math.max(10, 12 * u)}px`,
              border: 0,
              borderRadius: Math.max(7, 10 * u),
              background: p === current ? "rgba(255,255,255,0.1)" : "transparent",
              cursor: "pointer",
              color: p === current ? "#ffffff" : theme.mutedText,
              fontFamily: font,
              fontSize: scaledMin(15.5, 11),
              textAlign: "left",
            }}
            onPointerEnter={(e) => {
              if (p !== current) e.currentTarget.style.background = "rgba(255,255,255,0.06)";
            }}
            onPointerLeave={(e) => {
              if (p !== current) e.currentTarget.style.background = "transparent";
            }}
          >
            {p}
            {p === current && (
              <svg viewBox="0 0 12 9" aria-hidden style={{ width: Math.max(9, 11 * u), height: Math.max(7, 9 * u) }}>
                <path
                  d="M1 4.6 L4.4 8 L11 1"
                  fill="none"
                  stroke={theme.accentText}
                  strokeWidth={1.6}
                  strokeLinecap="round"
                  strokeLinejoin="round"
                  vectorEffect="non-scaling-stroke"
                />
              </svg>
            )}
          </button>
        ))}
      </div>

      {/* Interactive plot scrubber area */}
      <div
        onPointerMove={onMove}
        onPointerDown={onMove}
        onPointerLeave={onLeave}
        onPointerCancel={onLeave}
        style={{
          position: "absolute",
          left: 0,
          top: px(112),
          width: "100%",
          height: px(282),
          touchAction: "pan-y",
          cursor: "crosshair",
          zIndex: 2,
        }}
      />

      {/* Hover readout tooltip */}
      <div
        ref={readRef}
        aria-hidden
        style={{
          position: "absolute",
          left: 0,
          top: 0,
          opacity: 0,
          pointerEvents: "none",
          zIndex: 5,
          display: "flex",
          alignItems: "baseline",
          gap: Math.max(5, 7 * u),
          padding: `${Math.max(4, 7 * u)}px ${Math.max(8, 11 * u)}px`,
          borderRadius: Math.max(8, 11 * u),
          background: theme.surfaceBg,
          border: `1px solid ${theme.surfaceBorder}`,
          backdropFilter: "blur(10px)",
          WebkitBackdropFilter: "blur(10px)",
          whiteSpace: "nowrap",
          fontFamily: font,
        }}
      >
        <span ref={readValRef} style={{ fontSize: scaledMin(16.5, 11), fontWeight: 600, color: "#fff" }} />
        <span ref={readLabRef} style={{ fontSize: scaledMin(13, 9.5), color: theme.accentText }} />
      </div>

      {/* Axis range row */}
      {(startLabel || endLabel || (showPeakAxisLabel && peakLabel)) && (
        <div
          aria-hidden
          style={{
            position: "absolute",
            left: px(36),
            right: px(36),
            top: px(386),
            display: "flex",
            alignItems: "center",
            justifyContent: "space-between",
            fontSize: scaledMin(14, 9.5),
            color: theme.mutedText,
            opacity: 0.78,
            whiteSpace: "nowrap",
          }}
        >
          <span>{startLabel}</span>
          {showPeakAxisLabel && peakLabel && (
            <span style={{ color: theme.accentText, fontWeight: 500 }}>
              Peak · {peakLabel}
            </span>
          )}
          <span>{endLabel}</span>
        </div>
      )}

      {/* Editorial metric footer */}
      <div
        style={{
          position: "absolute",
          left: px(36),
          right: px(36),
          top: px(432),
          bottom: px(38),
          display: "flex",
          flexDirection: "column",
          justifyContent: "flex-end",
          gap: Math.max(6, 12 * u),
        }}
      >
        <div>
          <p
            data-part="title"
            style={{
              margin: 0,
              fontSize: scaledMin(23, 12.5),
              fontWeight: 500,
              lineHeight: 1.25,
              letterSpacing: "-0.01em",
              color: "#f4f4f6",
            }}
          >
            {title}
          </p>

          <div
            ref={numRef}
            style={{
              marginTop: Math.max(3, 6 * u),
              display: "flex",
              alignItems: "baseline",
              flexWrap: "wrap",
              gap: Math.max(6, 12 * u),
              opacity: 0,
            }}
          >
            <div
              data-part="value"
              style={{
                position: "relative",
                fontFamily: font,
                fontWeight: 600,
                fontSize: scaledMin(74, 38),
                lineHeight: 1,
                letterSpacing: "-0.03em",
                whiteSpace: "nowrap",
              }}
            >
              <span
                style={{
                  position: "relative",
                  display: "inline-block",
                  fontVariantNumeric: "tabular-nums",
                }}
              >
                <span style={{ visibility: "hidden" }}>{finalDigits}</span>
                <span ref={digitsRef} style={{ position: "absolute", right: 0, top: 0 }}>
                  {finalDigits}
                </span>
              </span>
              {valueSuffix && (
                <span
                  data-part="suffix"
                  style={{
                    display: "inline-block",
                    fontSize: "0.78em",
                    marginLeft: px(3),
                    color: theme.accentText,
                  }}
                >
                  {valueSuffix}
                </span>
              )}
            </div>

            {(badgeText || trend !== "none") && (
              <span
                style={{
                  display: "inline-flex",
                  alignItems: "center",
                  gap: Math.max(3, 5 * u),
                  borderRadius: 999,
                  padding: `${Math.max(2, 5 * u)}px ${Math.max(7, 11 * u)}px`,
                  background: theme.badgeBg,
                  border: `1px solid ${theme.badgeBorder}`,
                  fontSize: scaledMin(14.5, 9.5),
                  fontWeight: 500,
                  lineHeight: 1.2,
                  color: theme.badgeText,
                  whiteSpace: "nowrap",
                }}
              >
                {trend !== "none" && (
                  <svg
                    ref={arrowRef}
                    viewBox="0 0 8 8"
                    aria-hidden
                    style={{
                      width: Math.max(6.5, 8 * u),
                      height: Math.max(6.5, 8 * u),
                      overflow: "visible",
                      transformOrigin: "center",
                      opacity: 0,
                      rotate: trend === "down" ? "90deg" : undefined,
                    }}
                  >
                    <path
                      d="M0.8 7.2 L7.2 0.8 M2.2 0.8 L7.2 0.8 L7.2 5.8"
                      fill="none"
                      stroke={theme.accentText}
                      strokeWidth={1.3}
                      strokeLinecap="round"
                      strokeLinejoin="round"
                      vectorEffect="non-scaling-stroke"
                    />
                  </svg>
                )}
                {badgeText ?? (trend === "down" ? "Lower" : "Higher")}
              </span>
            )}
          </div>

          {(description ?? caption) && (
            <p
              data-part="caption"
              style={{
                margin: `${Math.max(5, 10 * u)}px 0 0`,
                fontSize: scaledMin(18.5, 11),
                lineHeight: 1.4,
                fontWeight: 400,
                color: theme.mutedText,
              }}
            >
              {description ?? caption}
            </p>
          )}
        </div>

        {stats && stats.length > 0 && (
          <div
            style={{
              paddingTop: Math.max(8, 16 * u),
              borderTop: `1px solid ${theme.subtleBorder}`,
              display: "grid",
              gridTemplateColumns: `repeat(${stats.length}, minmax(0, 1fr))`,
              gap: Math.max(8, 16 * u),
            }}
          >
            {stats.map((stat) => (
              <div key={stat.label} style={{ minWidth: 0 }}>
                <div
                  style={{
                    fontSize: scaledMin(14.5, 9.5),
                    color: theme.mutedText,
                    lineHeight: 1.25,
                    whiteSpace: "nowrap",
                    overflow: "hidden",
                    textOverflow: "ellipsis",
                  }}
                >
                  {stat.label}
                </div>
                <div
                  style={{
                    marginTop: Math.max(2, 4 * u),
                    fontSize: scaledMin(18, 11),
                    fontWeight: 500,
                    color: "#f4f4f6",
                    lineHeight: 1.25,
                    fontVariantNumeric: "tabular-nums",
                    whiteSpace: "nowrap",
                    overflow: "hidden",
                    textOverflow: "ellipsis",
                  }}
                >
                  {stat.value}
                </div>
              </div>
            ))}
          </div>
        )}
      </div>
    </div>
  );

  if (!backdrop) {
    return (
      <div ref={rootRef} className={className} style={{ display: "inline-block", ...style }}>
        {cardEl}
      </div>
    );
  }
  return (
    <div
      ref={rootRef}
      className={className}
      style={{
        position: "relative",
        width: "100%",
        height: "100%",
        display: "flex",
        alignItems: "center",
        justifyContent: "center",
        overflow: "hidden",
        backgroundColor: BACKDROP,
        backgroundImage: grain ? `url(${grain})` : undefined,
        backgroundSize: "160px 160px",
        ...style,
      }}
    >
      {cardEl}
    </div>
  );
}

export default PeakChart;
