import type cases from "../data/generated/cases.json";

export type CaseData = (typeof cases)["cases"][number];
export type Step = { kind: string; [k: string]: unknown };

/** Strings of the walker (i18n templates with {name} placeholders). */
export type CaseText = Record<string, string>;

export const CELL = 44;     // cell size shared with the spare-column figure
const CS = CELL;
export const ML = 48, MT = 30;     // left margin (row labels), top margin (column labels)
const TAG = 84;             // width of the text tags to the right of the grid
export const CW_W = ML + 8 * CS + TAG;
export const CW_H = MT + 8 * CS + 16;

const fill = (tpl: string, m: Record<string, number | string>) =>
  Object.entries(m).reduce((s, [k, v]) => s.replaceAll(`{${k}}`, String(v)), tpl);
const list = (a: number[], none: string) => (a.length ? a.join(", ") : none);
const esc = (s: string) => s.replace(/&/g, "&amp;").replace(/</g, "&lt;");

/** Number of steps shown for a case: fault map, every trace step, verdict. */
export function stepCount(c: CaseData): number {
  return c.steps.length + 2;
}

interface State {
  forcedW: Set<number>;
  forcedC: Set<number>;
  spareW: Set<number>;
  replC: Set<number>[];
  ecc: Set<number>;
}

const partOf = (c: CaseData, w: number) => (c.P === 2 ? (w < 4 ? 0 : 1) : 0);

function stateAt(c: CaseData, idx: number): State {
  const st: State = {
    forcedW: new Set(), forcedC: new Set(), spareW: new Set(), replC: [new Set(), new Set()], ecc: new Set(),
  };
  const steps = c.steps as unknown as Step[];
  const n = Math.min(idx, steps.length);
  for (let i = 0; i < n; i++) {
    const s = steps[i]!;
    if (s.kind === "must_word") { st.forcedW.add(s.word as number); st.spareW.add(s.word as number); }
    else if (s.kind === "must_col") { st.forcedC.add(s.col as number); st.replC[0]!.add(s.col as number); }
    else if (s.kind === "enum") {
      const sets = s.sets as { cols: number[]; conflict: number[]; bought?: number[] }[];
      const b = sets[s.best as number];
      if (b) {
        b.cols.forEach((x) => st.replC[0]!.add(x));
        b.conflict.forEach((x) => st.spareW.add(x));
        (b.bought ?? []).forEach((x) => st.spareW.add(x));
      }
    } else if (s.kind === "budget") {
      (c.result as { ecc_words?: number[] }).ecc_words?.forEach((x) => st.ecc.add(x));
    } else if (s.kind === "alloc") {
      (s.cols as number[]).forEach((x) => st.replC[s.part as number]!.add(x));
      (s.words as number[]).forEach((x) => st.spareW.add(x));
    }
  }
  if (idx > steps.length && c.result.repairable) {
    const r = c.result as { words: number[]; cols: number[] | number[][]; ecc_words: number[] };
    st.spareW = new Set(r.words);
    st.ecc = new Set(r.ecc_words);
    st.replC = [new Set(), new Set()];
    if (c.P === 2) (r.cols as number[][]).forEach((cs, p) => cs.forEach((x) => st.replC[p]!.add(x)));
    else (r.cols as number[]).forEach((x) => st.replC[0]!.add(x));
  }
  return st;
}

export function caseSVG(c: CaseData, idx: number, T: CaseText): string {
  const st = stateAt(c, idx);
  const o: string[] = [];
  const x0 = ML, y0 = MT;
  for (let b = 0; b < 8; b++) o.push(`<text class="clab" x="${x0 + b * CS + CS / 2}" y="${y0 - 9}" text-anchor="middle">${b}</text>`);
  for (let w = 0; w < 8; w++) {
    const y = y0 + w * CS;
    if (st.spareW.has(w)) o.push(`<rect class="cspare" x="${x0}" y="${y}" width="${8 * CS}" height="${CS}"/>`);
    o.push(`<text class="clab" x="${x0 - 8}" y="${y + CS / 2 + 4}" text-anchor="end">w${w}</text>`);
  }
  for (let w = 0; w < 8; w++) for (let b = 0; b < 8; b++) {
    o.push(`<rect class="ccell" x="${x0 + b * CS + 1}" y="${y0 + w * CS + 1}" width="${CS - 2}" height="${CS - 2}"/>`);
  }
  // replaced columns, drawn over the rows of the partition that owns the spare column
  for (let p = 0; p < (c.P === 2 ? 2 : 1); p++) {
    const r0 = c.P === 2 ? p * 4 : 0, r1 = c.P === 2 ? r0 + 4 : 8;
    for (const b of st.replC[p]!) {
      o.push(`<rect class="ccol" x="${x0 + b * CS + 2}" y="${y0 + r0 * CS + 2}" width="${CS - 4}" height="${(r1 - r0) * CS - 4}"/>`);
    }
  }
  for (const f of c.faults as number[][]) {
    const w = f[0]!, b = f[1]!;
    const gone = st.spareW.has(w) || st.replC[partOf(c, w)]!.has(b);
    o.push(`<circle class="${gone ? "cfault-h" : "cfault"}" cx="${x0 + b * CS + CS / 2}" cy="${y0 + w * CS + CS / 2}" r="7"/>`);
  }
  for (let w = 0; w < 8; w++) {
    const y = y0 + w * CS;
    const tags: string[] = [];
    if (st.forcedW.has(w)) tags.push(T.cwTagForced!);
    if (st.spareW.has(w) && !st.forcedW.has(w)) tags.push(T.cwTagSpare!);
    if (st.spareW.has(w) && st.forcedW.has(w)) tags[0] = `${T.cwTagForced} · ${T.cwTagSpare}`;
    if (st.ecc.has(w)) { o.push(`<rect class="cecc" x="${x0 + 1}" y="${y + 1}" width="${8 * CS - 2}" height="${CS - 2}"/>`); tags.push(T.cwTagEcc!); }
    if (tags.length) o.push(`<text class="ctag" x="${x0 + 8 * CS + 8}" y="${y + CS / 2 + 4}">${esc(tags.join(" "))}</text>`);
  }
  for (const b of st.forcedC) o.push(`<text class="ctag" x="${x0 + b * CS + CS / 2}" y="${y0 + 8 * CS + 11}" text-anchor="middle">${T.cwTagForcedShort}</text>`);
  if (c.P === 2) o.push(`<line class="cpart" x1="${x0 - 4}" x2="${x0 + 8 * CS + 4}" y1="${y0 + 4 * CS}" y2="${y0 + 4 * CS}"/>`);
  return o.join("");
}

function shown(v: number | null, T: CaseText): string {
  return v == null ? T.cwFails! : fill(T.cwEccN!, { e: v });
}

/** The sentence of a step, built from the trace object; every number comes from the data. */
export function caseCaption(c: CaseData, idx: number, T: CaseText, withBaselines = true): { text: string; verdict?: "ok" | "bad" } {
  const steps = c.steps as unknown as Step[];
  const none = T.cwNone!;
  if (idx === 0) {
    const w = new Set((c.faults as number[][]).map((f) => f[0]));
    return { text: fill(T.cwStart!, { n: c.faults.length, w: w.size, R: c.R, S: c.S, K: c.K, P: c.P === 2 ? T.cwTwoParts! : "" }) };
  }
  if (idx > steps.length) {
    const r = c.result as { repairable: boolean; ecc?: number; words?: number[]; cols?: number[] | number[][] };
    let text: string;
    if (r.repairable) {
      const cols = c.P === 2 ? (r.cols as number[][]).map((x) => `[${x.join(", ")}]`).join(" ") || none : list(r.cols as number[], none);
      text = fill(T.cwVerdictOk!, { words: list(r.words!, none), cols, e: r.ecc!, K: c.K });
    } else text = T.cwVerdictBad!;
    const b = c.baselines as { greedy?: number | null; ecc_first?: number | null };
    const differs = (v: number | null | undefined) => v !== undefined && (r.repairable ? v !== r.ecc : v !== null);
    if (withBaselines && (differs(b.greedy) || differs(b.ecc_first))) {
      text += " " + fill(T.cwBaselines!, { g: shown(b.greedy ?? null, T), f: shown(b.ecc_first ?? null, T) });
    }
    text += " " + fill(T.cwExhaustive!, { n: c.exhaustive });
    return { text, verdict: r.repairable ? "ok" : "bad" };
  }
  const s = steps[idx - 1]!;
  const g = (k: string) => s[k] as number;
  switch (s.kind) {
    case "must_word": return { text: fill(T.cwMustWord!, { word: g("word"), deg: g("deg"), limit: g("limit") }) };
    case "must_col": return { text: fill(T.cwMustCol!, { col: g("col"), count: g("count"), limit: g("limit") }) };
    case "kernel": {
      const ws = s.words as number[];
      return { text: ws.length === 0 ? fill(T.cwKernel0!, { r: g("r_left"), s: g("s_left") })
        : fill(T.cwKernel!, { n: ws.length, words: ws.join(", "), r: g("r_left"), s: g("s_left"), bound: g("bound") }) };
    }
    case "enum": {
      const sets = s.sets as { cols: number[]; conflict: number[]; feasible: boolean; bought?: number[]; ecc?: number }[];
      const b = sets[g("best")]!;
      return { text: fill(T.cwEnum!, {
        n: sets.length, sets: sets.length === 1 ? T.cwSet1! : T.cwSetN!, f: sets.filter((x) => x.feasible).length, cols: list(b.cols, none),
        c: b.conflict.length, b: (b.bought ?? []).length, e: b.ecc ?? 0 }) };
    }
    case "budget":
      return { text: fill(s.ok ? T.cwBudgetOk! : T.cwBudgetBad!, { e: g("ecc"), K: g("K") }) };
    case "reject": {
      const why = s.why as string;
      return { text: fill(T[`cwReject_${why}`]!, { need: g("need"), have: g("have") }), verdict: "bad" };
    }
    case "part": {
      const w = s.words as number[];
      return { text: fill(T.cwPart!, { part: g("part"), a: w[0]!, b: w[1]!, e: (s.e as number[]).join(", ") }) };
    }
    case "dp": return { text: fill(T.cwDp!, { after: g("after"), best: (s.best as number[]).join(", ") }) };
    case "alloc":
      return { text: fill(T.cwAlloc!, { part: g("part"), cols: list(s.cols as number[], none), words: list(s.words as number[], none) }) };
    default: return { text: "" };
  }
}

/** The table of column sets of an enum step, chosen row marked (empty string for other steps). */
export function enumTable(c: CaseData, idx: number, T: CaseText): string {
  const steps = c.steps as unknown as Step[];
  const s = steps[idx - 1];
  if (!s || s.kind !== "enum") return "";
  const sets = s.sets as { cols: number[]; conflict: number[]; single: number[]; feasible: boolean; bought?: number[]; ecc?: number }[];
  const best = s.best as number;
  const none = "–";
  const rows = sets.map((r, i) => {
    const mark = i === best ? ` aria-current="true" class="cw-best"` : "";
    const cols = r.cols.length ? r.cols.join(", ") : T.cwNone!;
    const tail = r.feasible
      ? `<td class="numcol">${(r.bought ?? []).length}</td><td class="numcol">${r.ecc ?? 0}</td>`
      : `<td colspan="2">${esc(T.cwInfeasible!)}</td>`;
    return `<tr${mark}><td translate="no">${esc(cols)}</td><td class="numcol">${r.conflict.length ? r.conflict.join(", ") : none}</td>`
      + `<td class="numcol">${r.single.length ? r.single.join(", ") : none}</td>${tail}<td>${i === best ? esc(T.cwChosen!) : ""}</td></tr>`;
  });
  return `<table class="cw-enum"><caption>${esc(T.cwEnumCaption!)}</caption><thead><tr><th scope="col">${esc(T.cwColSet!)}</th>`
    + `<th scope="col">${esc(T.cwConflict!)}</th><th scope="col">${esc(T.cwSingle!)}</th><th scope="col">${esc(T.cwBought!)}</th>`
    + `<th scope="col">E</th><th scope="col"><span class="sr-only">${esc(T.cwChosen!)}</span></th></tr></thead><tbody>${rows.join("")}</tbody></table>`;
}
