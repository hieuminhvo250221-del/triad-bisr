// Cross-check of the TypeScript solver of the playground (src/lib/miniSolver.ts) against the vectors computed by the
// Python solvers and by exhaustive search (tools/site_playground_vectors.py). Exits non-zero on the first difference.
// The .ts file is loaded with Node's built-in type stripping (Node >= 22.18 / 24); SOLVER=<path> checks another copy.
import { readFileSync } from "node:fs";
import { pathToFileURL, fileURLToPath } from "node:url";
import { resolve } from "node:path";

const here = fileURLToPath(new URL(".", import.meta.url));
const solverPath = process.env.SOLVER ? resolve(process.env.SOLVER) : resolve(here, "../src/lib/miniSolver.ts");
const vecPath = resolve(here, "../src/data/generated/playground_vectors.json");
const S = await import(pathToFileURL(solverPath).href);
const { vectors, count } = JSON.parse(readFileSync(vecPath, "utf-8"));
const t0 = Date.now();

function fail(i, what, got, want, v) {
  console.error(`check_solver: instance ${i} differs in ${what}: got ${JSON.stringify(got)}, expected ${JSON.stringify(want)}`);
  console.error(`  faults (word masks) ${JSON.stringify(v.faults)}  R=${v.R} S=${v.S} K=${v.K} P=${v.P}`);
  process.exit(1);
}
vectors.forEach((v, i) => {
  const r = S.trace(v.faults, v.R, v.S, v.K, v.P).result;
  if (r.repairable !== v.repairable) fail(i, "trace repairable", r.repairable, v.repairable, v);
  if (v.repairable && r.ecc !== v.ecc) fail(i, "trace ecc", r.ecc, v.ecc, v);
  const b = S.bruteForce(v.faults, v.R, v.S, v.K, v.P);
  if (b.repairable !== v.bf_repairable) fail(i, "bruteForce repairable", b.repairable, v.bf_repairable, v);
  if (b.ecc !== v.bf_ecc) fail(i, "bruteForce ecc", b.ecc, v.bf_ecc, v);
  if (b.candidates !== v.candidates) fail(i, "candidate count", b.candidates, v.candidates, v);
  if (v.baselines) {
    const g = S.greedy(v.faults, v.R, v.S, v.K), e = S.eccFirst(v.faults, v.R, v.S, v.K);
    if (g !== v.baselines.greedy) fail(i, "greedy", g, v.baselines.greedy, v);
    if (e !== v.baselines.ecc_first) fail(i, "eccFirst", e, v.baselines.ecc_first, v);
  }
});
console.log(`check_solver: ${vectors.length} of ${count} instances agree (trace, exhaustive search, greedy, ECC first) in ${((Date.now() - t0) / 1000).toFixed(1)} s`);
