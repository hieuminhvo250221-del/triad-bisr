/** Shared repair-rate chart: pure SVG-markup builder, run at build time and again client-side
 *  when the controls change. Output is identical both ways so the default view works without JS. */

export interface Sel {
  mix: string;
  r: number;
  k: number;
}

export interface SeriesSpec {
  algo: string;
  label: string;
  color: string;
  width: number;
  dash?: string;
}

// mixes read from the original papers first, then our own; unverified mixes are not offered
export const MIXES = ["oehler_d1", "oehler_d2", "oehler_d3", "date06_logic", "date06", "mixed"] as const;
export const HEADLINE_MIX = "oehler_d2";
export const RS = [2, 4] as const;
export const KS = [0, 2, 8] as const;
export const S_FIXED = 2;

// colour-blind-safe palette (Okabe-Ito); colour and dash pattern both differ for every series
export const SERIES: SeriesSpec[] = [
  { algo: "triad_p16",   label: "TRIAD-P, 16 partitions",        color: "#0072B2", width: 2.8 },
  { algo: "triad_p4",    label: "TRIAD-P, 4 partitions",         color: "#56B4E9", width: 2.6, dash: "10 4" },
  { algo: "triad_rel",   label: "TRIAD, no partitions (exact)",  color: "#009E73", width: 2.4, dash: "3 3" },
  { algo: "greedy_joint",label: "Greedy joint",                  color: "#D55E00", width: 2.2, dash: "6 3 1.5 3" },
  { algo: "ef_exact_bb", label: "ECC-first + buy-back",          color: "#CC79A7", width: 2.6, dash: "1 4" },
  { algo: "ef_esp",      label: "ECC-first ESP (EBISR-like)",    color: "#B07A00", width: 2.2, dash: "14 3 3 3" },
  { algo: "exact_2d",    label: "2-D exact, no ECC",             color: "#000000", width: 1.8, dash: "22 5" },
];

export const DEFAULT_SEL: Sel = { mix: HEADLINE_MIX, r: 2, k: 8 };

const W = 740;
const H = 400;
const ML = 52; // left margin
const MR = 16; // right margin
const MT = 18;
const MB = 42;
const X0 = 1;
const X1 = 30;

function sx(d: number): number {
  return ML + ((d - X0) / (X1 - X0)) * (W - ML - MR);
}
function sy(p: number): number {
  return MT + (1 - p / 100) * (H - MT - MB);
}

export type ProtocolData = {
  defect_range: number[];
  // rate may be a percent array aligned to defect_range, or a 0..1 dict keyed by defects
  series: Record<string, { trials: number; rate: Record<string, number> | number[] }>;
};

function rateAt(p: ProtocolData, sel: Sel, algo: string, d: number): number | null {
  const s = p.series[`${sel.mix},${sel.r},${S_FIXED},${sel.k},${algo}`];
  if (!s) return null;
  if (Array.isArray(s.rate)) {
    const i = p.defect_range.indexOf(d);
    const v = i >= 0 ? s.rate[i] : undefined;
    return v === undefined ? null : v;
  }
  const v = s.rate[String(d)];
  return v === undefined ? null : v * 100;
}

/** Chart inner SVG (axes, grid, series, end labels) for a given selection. */
export function chartSvg(p: ProtocolData, sel: Sel, strings: { title: string; x: string; y: string; guide: string }): string {
  const out: string[] = [];
  // gridlines at 0/25/50/75/100
  for (const gy of [0, 25, 50, 75, 100]) {
    out.push(
      `<line x1="${ML}" y1="${sy(gy)}" x2="${W - MR}" y2="${sy(gy)}" stroke="#dedbd1" stroke-width="1"/>`,
      `<text x="${ML - 8}" y="${sy(gy) + 4}" text-anchor="end" class="chart-axis">${gy}</text>`,
    );
  }
  for (const gx of [1, 5, 10, 15, 20, 25, 30]) {
    out.push(`<text x="${sx(gx)}" y="${H - MB + 20}" text-anchor="middle" class="chart-axis">${gx}</text>`);
  }
  out.push(
    `<line x1="${ML}" y1="${MT}" x2="${ML}" y2="${H - MB}" stroke="#18181a" stroke-width="1"/>`,
    `<line x1="${ML}" y1="${H - MB}" x2="${W - MR}" y2="${H - MB}" stroke="#18181a" stroke-width="1"/>`,
    `<text x="${(ML + W - MR) / 2}" y="${H - 6}" text-anchor="middle" class="chart-axistitle">${strings.x}</text>`,
    `<text x="14" y="${MT + (H - MT - MB) / 2}" text-anchor="middle" transform="rotate(-90 14 ${MT + (H - MT - MB) / 2})" class="chart-axistitle">${strings.y}</text>`,
  );
  // 90 % guide
  out.push(
    `<line x1="${ML}" y1="${sy(90)}" x2="${W - MR}" y2="${sy(90)}" stroke="#9a5b00" stroke-width="1" stroke-dasharray="6 4"/>`,
    `<text x="${W - MR - 4}" y="${sy(90) - 5}" text-anchor="end" class="chart-axis">${strings.guide}</text>`,
  );
  // series
  for (const s of SERIES) {
    const pts: string[] = [];
    for (const d of p.defect_range) {
      const v = rateAt(p, sel, s.algo, d);
      if (v === null) continue;
      pts.push(`${sx(d).toFixed(1)},${sy(v).toFixed(1)}`);
    }
    if (!pts.length) continue;
    out.push(
      `<polyline points="${pts.join(" ")}" fill="none" stroke="${s.color}" stroke-width="${s.width}"` +
        (s.dash ? ` stroke-dasharray="${s.dash}"` : "") + ` stroke-linejoin="round" stroke-linecap="round"/>`,
    );
  }
  return out.join("\n    ");
}

/** Data table rows (for the <details> fallback): series × defect → rate %. */
export function chartRows(p: ProtocolData, sel: Sel): { algo: string; cells: (number | null)[] }[] {
  return SERIES.map((s) => ({
    algo: s.label,
    cells: p.defect_range.map((d) => rateAt(p, sel, s.algo, d)),
  }));
}
