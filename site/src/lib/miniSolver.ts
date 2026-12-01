/**
 * TypeScript port of the traced solver of tools/site_cases.py (must-repair rules, bound, enumeration of column sets,
 * buy-back, dynamic programme over partitions) with the same step objects and tie-breaking, plus an exhaustive search and
 * the two baselines of model/triad/baselines.py. Pure functions, no DOM. Compared with the Python solvers at every build
 * (site/scripts/check_solver.mjs).
 */
export const WORDS = 8;
const BIG = 1 << 20;

/** Faults of the 8 x 8 memory: element w is the bit mask of the faulty bits of word w. */
export type Faults = number[];
export interface SetRow { cols: number[]; conflict: number[]; single: number[]; feasible: boolean; bought?: number[]; ecc?: number }
export type Step = { kind: string; [k: string]: unknown };
export interface Result { repairable: boolean; ecc?: number | undefined; words?: number[]; cols?: number[] | number[][]; ecc_words?: number[] }
export interface Trace { steps: Step[]; result: Result }

const pop = (m: number) => { let n = 0; for (; m; m &= m - 1) n++; return n; };
const bitsOf = (m: number) => { const o: number[] = []; for (let b = 0; m >> b; b++) if (m >> b & 1) o.push(b); return o; };
const mask = (bs: number[]) => bs.reduce((a, b) => a | 1 << b, 0);
const sortNum = (a: number[]) => [...a].sort((x, y) => x - y);

function combinations<T>(a: T[], n: number): T[][] {
  const out: T[][] = [];
  const rec = (start: number, cur: T[]) => {
    if (cur.length === n) { out.push([...cur]); return; }
    for (let i = start; i < a.length; i++) { cur.push(a[i]!); rec(i + 1, cur); cur.pop(); }
  };
  rec(0, []);
  return out;
}

type Live = Map<number, number>;
const liveOf = (faults: Faults, keep: (w: number) => boolean = () => true): Live => {
  const m: Live = new Map();
  faults.forEach((x, w) => { if (x && keep(w)) m.set(w, x); });
  return m;
};
const keys = (m: Live) => sortNum([...m.keys()]);

export function enumerateSets(live: Live, rows: number, cols: number): SetRow[] {
  let union = 0;
  live.forEach((m) => { union |= m; });
  const out: SetRow[] = [];
  for (let n = 0; n <= cols; n++) {
    for (const ys of combinations(bitsOf(union), n)) {
      const keep = ~mask(ys);
      const conflict: number[] = [], single: number[] = [];
      for (const w of keys(live)) {
        const k = live.get(w)! & keep;
        if (k & (k - 1)) conflict.push(w);
        else if (k) single.push(w);
      }
      const row: SetRow = { cols: ys, conflict, single, feasible: conflict.length <= rows };
      if (row.feasible) {
        const free = rows - conflict.length;
        row.bought = single.slice(0, free);
        row.ecc = Math.max(0, single.length - free);
      }
      out.push(row);
    }
  }
  return out;
}

export function bestOf(sets: SetRow[]): SetRow | null {
  let best: SetRow | null = null, bk: [number, number] = [0, 0];
  for (const s of sets) {
    if (!s.feasible) continue;
    const k: [number, number] = [s.ecc!, s.conflict.length + s.bought!.length + s.cols.length];
    if (best === null || k[0] < bk[0] || (k[0] === bk[0] && k[1] < bk[1])) { best = s; bk = k; }
  }
  return best;
}

export function tracePlain(faults: Faults, R: number, S: number, K: number): Trace {
  const steps: Step[] = [];
  let live = liveOf(faults);
  const X: number[] = [], Y: number[] = [];
  const eps = K > 0 ? 1 : 0;
  let changed = true;
  while (changed) {
    changed = false;
    const sLeft = S - Y.length;
    for (const w of keys(live)) {
      const deg = pop(live.get(w)!);
      if (deg > sLeft + eps) {
        steps.push({ kind: "must_word", word: w, deg, limit: sLeft + eps });
        X.push(w); live.delete(w); changed = true;
      }
    }
    const rLeft = R - X.length;
    if (rLeft < 0) {
      steps.push({ kind: "reject", why: "words", need: X.length, have: R });
      return { steps, result: { repairable: false } };
    }
    const count = new Map<number, number>();
    live.forEach((m) => { for (const b of bitsOf(m)) count.set(b, (count.get(b) ?? 0) + 1); });
    const forced = sortNum([...count.keys()].filter((b) => count.get(b)! > rLeft + K));
    for (const b of forced) {
      steps.push({ kind: "must_col", col: b, count: count.get(b), limit: rLeft + K });
      Y.push(b);
    }
    if (forced.length) {
      const fm = mask(forced);
      const nl: Live = new Map();
      live.forEach((m, w) => { if (m & ~fm) nl.set(w, m & ~fm); });
      live = nl; changed = true;
    }
    if (Y.length > S) {
      steps.push({ kind: "reject", why: "cols", need: Y.length, have: S });
      return { steps, result: { repairable: false } };
    }
  }
  const rLeft = R - X.length, sLeft = S - Y.length;
  const bound = rLeft + sLeft * (rLeft + K) + K;
  steps.push({ kind: "kernel", words: keys(live), r_left: rLeft, s_left: sLeft, bound });
  if (live.size > bound) {
    steps.push({ kind: "reject", why: "bound", need: live.size, have: bound });
    return { steps, result: { repairable: false } };
  }
  const sets = enumerateSets(live, rLeft, sLeft);
  const best = bestOf(sets);
  steps.push({ kind: "enum", sets, best: best ? sets.indexOf(best) : null });
  if (!best) {
    steps.push({ kind: "reject", why: "conflict", need: Math.min(...sets.map((s) => s.conflict.length)), have: rLeft });
    return { steps, result: { repairable: false } };
  }
  const ok = best.ecc! <= K;
  steps.push({ kind: "budget", ecc: best.ecc, K, ok });
  return { steps, result: {
    repairable: ok, ecc: best.ecc,
    words: sortNum([...X, ...best.conflict, ...best.bought!]), cols: sortNum([...Y, ...best.cols]),
    ecc_words: best.single.slice(best.bought!.length),
  } };
}

export function traceParts(faults: Faults, R: number, S: number, K: number, P: number): Trace {
  const size = WORDS / P;
  const steps: Step[] = [];
  const tables: { e: number[]; pick: (SetRow | null)[] }[] = [];
  for (let p = 0; p < P; p++) {
    const live = liveOf(faults, (w) => Math.floor(w / size) === p);
    const e: number[] = [], pick: (SetRow | null)[] = [];
    for (let q = 0; q <= R; q++) {
      const b = bestOf(enumerateSets(live, q, S));
      e.push(b === null ? BIG : b.ecc!);
      pick.push(b);
    }
    tables.push({ e, pick });
    steps.push({ kind: "part", part: p, words: [p * size, p * size + size - 1], e: e.map((v) => (v >= BIG ? null : v)) });
  }
  let best: number[] = new Array(R + 1).fill(0);
  const choice: number[][] = [];
  for (const t of tables) {
    const nw: number[] = [], arg: number[] = [];
    for (let r = 0; r <= R; r++) {
      let bv = Infinity, ba = 0;
      for (let q = 0; q <= r; q++) {
        const v = Math.min(BIG, best[r - q]! + t.e[q]!);
        if (v < bv) { bv = v; ba = q; }   // Python: min over (value, q) tuples, i.e. the smallest q among equal values
      }
      nw.push(bv); arg.push(ba);
    }
    best = nw;
    choice.push(arg);
    steps.push({ kind: "dp", after: choice.length - 1, best: best.map((v) => (v >= BIG ? null : v)) });
  }
  const total = best[R]!;
  const ok = total <= K;
  steps.push({ kind: "budget", ecc: total >= BIG ? null : total, K, ok });
  if (!ok) return { steps, result: { repairable: false } };
  let r = R;
  const words: number[] = [], cols: number[][] = new Array(P).fill(null).map(() => []), eccw: number[] = [];
  for (let p = P - 1; p >= 0; p--) {
    const q = choice[p]![r]!;
    r -= q;
    const b = tables[p]!.pick[q]!;
    words.push(...b.conflict, ...b.bought!);
    cols[p] = b.cols;
    eccw.push(...b.single.slice(b.bought!.length));
    steps.push({ kind: "alloc", part: p, q, cols: b.cols, words: [...b.conflict, ...b.bought!] });
  }
  return { steps, result: { repairable: true, ecc: total, words: sortNum(words), cols, ecc_words: sortNum(eccw) } };
}

export const trace = (f: Faults, R: number, S: number, K: number, P: number): Trace =>
  P === 1 ? tracePlain(f, R, S, K) : traceParts(f, R, S, K, P);

// ---- exhaustive search (reference) ----
const comb = (n: number, k: number) => { let r = 1; for (let i = 1; i <= k; i++) r = r * (n - k + i) / i; return Math.round(r); };

/** Number of candidate repairs checked: word subsets of size <= R times per-partition column subsets of size <= S. */
export function candidates(faults: Faults, R: number, S: number, P: number): number {
  const size = WORDS / P;
  const words = faults.map((m, w) => (m ? w : -1)).filter((w) => w >= 0);
  let cols = 1;
  for (let p = 0; p < P; p++) {
    let u = 0;
    for (const w of words) if (Math.floor(w / size) === p) u |= faults[w]!;
    const k = pop(u);
    let s = 0;
    for (let i = 0; i <= Math.min(S, k); i++) s += comb(k, i);
    cols *= s;
  }
  let ws = 0;
  for (let i = 0; i <= Math.min(R, words.length); i++) ws += comb(words.length, i);
  return ws * cols;
}

function evaluate(faults: Faults, rows: Set<number>, colsOf: (w: number) => number): number | null {
  let ecc = 0;
  for (let w = 0; w < WORDS; w++) {
    if (!faults[w] || rows.has(w)) continue;
    const m = faults[w]! & ~colsOf(w);
    if (!m) continue;
    if (m & (m - 1)) return null;
    ecc++;
  }
  return ecc;
}

export interface Brute { repairable: boolean; ecc: number | null; candidates: number }

export function bruteForce(faults: Faults, R: number, S: number, K: number, P: number): Brute {
  const size = WORDS / P;
  const words = faults.map((m, w) => (m ? w : -1)).filter((w) => w >= 0);
  const choices: number[][] = [];
  for (let p = 0; p < P; p++) {
    let u = 0;
    for (const w of words) if (Math.floor(w / size) === p) u |= faults[w]!;
    const cs = bitsOf(u), opts: number[] = [];
    for (let n = 0; n <= Math.min(S, cs.length); n++) for (const ys of combinations(cs, n)) opts.push(mask(ys));
    choices.push(opts);
  }
  let best: [number, number] | null = null;
  for (let nr = 0; nr <= Math.min(R, words.length); nr++) {
    for (const xs of combinations(words, nr)) {
      const rows = new Set(xs);
      const idx = new Array(P).fill(0);
      for (;;) {
        const cm = idx.map((i, p) => choices[p]![i]!);
        const ecc = evaluate(faults, rows, (w) => cm[Math.floor(w / size)]!);
        if (ecc !== null && ecc <= K) {
          const spares = nr + cm.reduce((a, m) => a + pop(m), 0);
          if (best === null || ecc < best[0] || (ecc === best[0] && spares < best[1])) best = [ecc, spares];
        }
        let p = P - 1;
        while (p >= 0 && ++idx[p] === choices[p]!.length) { idx[p] = 0; p--; }
        if (p < 0) break;
      }
    }
  }
  return { repairable: best !== null, ecc: best ? best[0] : null, candidates: candidates(faults, R, S, P) };
}

// ---- baselines (P = 1): ECC words, or null when the baseline fails ----
function kernelize(faults: Faults, R: number, S: number, K: number) {
  const eps = K > 0 ? 1 : 0;
  const mustRows = new Set<number>();
  let mustMask = 0;
  let live = liveOf(faults);
  let changed = true;
  while (changed) {
    changed = false;
    const colsLeft = S - pop(mustMask);
    if (colsLeft < 0) return null;
    for (const w of keys(live)) {
      if (pop(live.get(w)!) > colsLeft + eps) { mustRows.add(w); live.delete(w); changed = true; }
    }
    const rowsLeft = R - mustRows.size;
    if (rowsLeft < 0) return null;
    const count = new Map<number, number>();
    live.forEach((m) => { for (const b of bitsOf(m)) count.set(b, (count.get(b) ?? 0) + 1); });
    let nm = 0;
    count.forEach((n, b) => { if (n > rowsLeft + K) nm |= 1 << b; });
    if (nm) {
      mustMask |= nm;
      const nl: Live = new Map();
      live.forEach((m, w) => { if (m & ~nm) nl.set(w, m & ~nm); });
      live = nl; changed = true;
    }
  }
  const rowsLeft = R - mustRows.size, colsLeft = S - pop(mustMask);
  if (rowsLeft < 0 || colsLeft < 0) return null;
  if (live.size > rowsLeft + colsLeft * (rowsLeft + K) + K) return null;
  return { mustRows, mustMask, live, rowsLeft, colsLeft };
}

/** Buy-back at a conflict-free node (solver.complete): new rows, column mask and ECC words, or null. */
function complete(live: Live, rows: Set<number>, ymask: number, rowsLeft: number, colsLeft: number, budget: number,
                  spareSaving = false): { rows: Set<number>; mask: number; ecc: number } | null {
  const byCol = new Map<number, number[]>();
  let total = 0;
  for (const w of keys(live)) {
    if (rows.has(w)) continue;
    const m = live.get(w)! & ~ymask;
    if (m) {
      const c = 31 - Math.clz32(m);
      byCol.set(c, [...(byCol.get(c) ?? []), w]);
      total++;
    }
  }
  const target = spareSaving ? Math.max(0, total - budget) : total;
  const order = [...byCol.keys()].sort((a, b) => byCol.get(b)!.length - byCol.get(a)!.length || a - b).slice(0, colsLeft);
  let covered = 0, addRows = 0, i = 0;
  const addCols: number[] = [];
  while (covered < target) {
    const gain = i < order.length ? byCol.get(order[i]!)!.length : 0;
    if (gain > 1 || (gain === 1 && addRows >= rowsLeft)) { addCols.push(order[i]!); covered += gain; i++; }
    else if (addRows < rowsLeft) { addRows++; covered++; }
    else break;
  }
  const ecc = total - Math.min(covered, total);
  if (ecc > budget) return null;
  const chosen = new Set(addCols);
  const uncovered = sortNum([...byCol.entries()].filter(([c]) => !chosen.has(c)).flatMap(([, ws]) => ws));
  const nr = new Set(rows);
  uncovered.slice(0, addRows).forEach((w) => nr.add(w));
  return { rows: nr, mask: addCols.reduce((a, c) => a | 1 << c, ymask), ecc };
}

export function greedy(faults: Faults, R: number, S: number, K: number): number | null {
  const kn = kernelize(faults, R, S, K);
  if (!kn) return null;
  const rows = new Set<number>();
  let ymask = 0, rowsLeft = kn.rowsLeft, colsLeft = kn.colsLeft;
  for (;;) {
    const perCol = new Map<number, number>();
    let worstWord = -1, worstN = 0;
    for (const w of keys(kn.live)) {
      if (rows.has(w)) continue;
      let m = kn.live.get(w)! & ~ymask;
      if (!(m & (m - 1))) continue;
      if (pop(m) > worstN) { worstWord = w; worstN = pop(m); }
      while (m) { const low = m & -m; perCol.set(low, (perCol.get(low) ?? 0) + 1); m ^= low; }
    }
    if (worstN === 0) break;
    let colBit = 0, colN = -1;
    // Python: max(per_col.items(), key=lambda kv: (kv[1], -kv[0])): largest count, then smallest bit value
    perCol.forEach((n, bit) => { if (n > colN || (n === colN && bit < colBit)) { colBit = bit; colN = n; } });
    if (colsLeft && (rowsLeft === 0 || colN >= worstN)) { ymask |= colBit; colsLeft--; }
    else if (rowsLeft) { rows.add(worstWord); rowsLeft--; }
    else return null;
  }
  const done = complete(kn.live, rows, ymask, rowsLeft, colsLeft, K);
  return done === null ? null : done.ecc;
}

/** solver.solve with Policy.SPARE_SAVING and K = 0: the branching search, first leaf with the smallest (spares, ecc) wins. */
function solveSpareSaving(faults: Faults, R: number, S: number): { mask: number } | null {
  const kn = kernelize(faults, R, S, 0);
  if (!kn) return null;
  const words = keys(kn.live);
  const baseSpares = kn.mustRows.size + pop(kn.mustMask);
  const found: { key: [number, number]; mask: number }[] = [];
  const seen = new Set<string>();
  const visit = (rows: Set<number>, ymask: number, rowsLeft: number, colsLeft: number): void => {
    const id = `${sortNum([...rows]).join(",")}|${ymask}`;
    if (seen.has(id)) return;
    seen.add(id);
    for (const w of words) {
      if (rows.has(w)) continue;
      const m = kn.live.get(w)! & ~ymask;
      if (m & (m - 1)) {
        if (rowsLeft) visit(new Set([...rows, w]), ymask, rowsLeft - 1, colsLeft);
        if (colsLeft) {
          const b1 = m & -m, rest = m ^ b1, b2 = rest & -rest;
          visit(rows, ymask | b1, rowsLeft, colsLeft - 1);
          visit(rows, ymask | b2, rowsLeft, colsLeft - 1);
        }
        return;
      }
    }
    const done = complete(kn.live, rows, ymask, rowsLeft, colsLeft, 0, true);
    if (!done) return;
    const spares = baseSpares + done.rows.size + pop(done.mask);
    const key: [number, number] = [spares, done.ecc];
    const cur = found[0];
    if (cur === undefined || key[0] < cur.key[0] || (key[0] === cur.key[0] && key[1] < cur.key[1])) found[0] = { key, mask: done.mask };
  };
  visit(new Set(), 0, kn.rowsLeft, kn.colsLeft);
  return found[0] === undefined ? null : { mask: kn.mustMask | found[0].mask };
}

/** ECC first: the words with several faults are repaired exactly with the fewest spares (no ECC word allowed); the single-fault words are left to the ECC. */
export function eccFirst(faults: Faults, R: number, S: number, K: number): number | null {
  const multi = faults.map((m) => (m & (m - 1) ? m : 0));
  const sol = solveSpareSaving(multi, R, S);
  if (!sol) return null;
  let ecc = 0;
  faults.forEach((m) => { if (m && !(m & (m - 1)) && (m & ~sol.mask)) ecc++; });
  return ecc > K ? null : ecc;
}
