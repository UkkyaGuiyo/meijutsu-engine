// 第2段階 P1-05 の確認：計算アダプター（三軸）の基準7ケースとの照合。
// - 7要素（主軸3＋内部依存4）の計算値が基準成果物の結果と一致すること
// - 代表値で計算される要素が CONDITIONAL／REPRESENTATIVE として区別されること
// - 欠落した入力では値なし（NONE）として扱われること
import { readFileSync, readdirSync } from "node:fs";
import path from "node:path";
import { fileURLToPath } from "node:url";
import { validateCalculationResult } from "../src/contracts/index.mjs";
import { ALL_FEATURE_IDS, computeCalculationResults } from "../src/calc/index.mjs";

const here = path.dirname(fileURLToPath(import.meta.url));
const repoRoot = path.resolve(here, "..", "..");
const fixturesDir = path.join(repoRoot, "notes", "phase0-baseline", "fixtures");
const expectedDir = path.join(repoRoot, "notes", "phase0-baseline", "expected");

let passed = 0;
const failures = [];
function check(name, cond) {
  if (cond) passed += 1;
  else failures.push(name);
}
function eqArr(a, b) {
  return JSON.stringify(a) === JSON.stringify(b);
}

const EXPECTED_STATUS = {
  life_path: ["CONFIRMED", "EXACT"],
  sun_sign: ["CONDITIONAL", "REPRESENTATIVE"],
  twelve_stage: ["CONDITIONAL", "REPRESENTATIVE"],
  day_pillar: ["CONFIRMED", "EXACT"],
  day_stem: ["CONFIRMED", "EXACT"],
  month_branch: ["CONDITIONAL", "REPRESENTATIVE"],
  sun_longitude: ["CONDITIONAL", "REPRESENTATIVE"],
};

const fixtureFiles = readdirSync(fixturesDir).filter((f) => f.endsWith(".json")).sort();
check("基準フィクスチャは7件", fixtureFiles.length === 7);

for (const f of fixtureFiles) {
  const fx = JSON.parse(readFileSync(path.join(fixturesDir, f), "utf8"));
  const exp = JSON.parse(readFileSync(path.join(expectedDir, `${fx.case_id}.result.json`), "utf8"));
  const results = computeCalculationResults(fx.birth);
  const by = Object.fromEntries(results.map((r) => [r.source_feature_id, r]));
  const tag = fx.case_id;

  check(`${tag}: 7要素すべてが生成される`, results.length === 7 && ALL_FEATURE_IDS.every((id) => by[id]));
  check(
    `${tag}: 全要素が契約検証を通過`,
    results.every((r) => validateCalculationResult(r).ok),
  );
  check(
    `${tag}: 状態と値の由来が区別どおり`,
    ALL_FEATURE_IDS.every(
      (id) => by[id].calculation_status === EXPECTED_STATUS[id][0] && by[id].value_kind === EXPECTED_STATUS[id][1],
    ),
  );

  // 計算値の一致（基準成果物 result.json との照合）
  check(`${tag}: ライフパス`, by.life_path.value === exp.life_path.result);
  check(
    `${tag}: ライフパスの trace`,
    by.life_path.trace.total === exp.life_path.total &&
      eqArr(by.life_path.trace.month_steps, exp.life_path.steps.month) &&
      eqArr(by.life_path.trace.day_steps, exp.life_path.steps.day) &&
      eqArr(by.life_path.trace.year_steps, exp.life_path.steps.year) &&
      eqArr(by.life_path.trace.final_steps, exp.life_path.steps.final),
  );
  check(`${tag}: 太陽黄経（完全一致）`, by.sun_longitude.value === exp.solar_longitude_deg);
  check(`${tag}: 太陽サイン`, by.sun_sign.value === exp.sun_sign.key && by.sun_sign.trace === exp.solar_longitude_deg);
  check(`${tag}: 日柱`, by.day_pillar.value === exp.day_pillar);
  check(`${tag}: 日干`, by.day_stem.value === exp.day_stem);
  check(`${tag}: 月支`, by.month_branch.value === exp.month_branch);
  check(`${tag}: 十二運`, by.twelve_stage.value === exp.twelve_stage.key);
}

// 欠落した入力：推測で補完せず、7要素すべて値なし（NONE）。
for (const [label, birth] of [
  ["月が欠落", { year: 1990, month: null, day: 17 }],
  ["日が欠落", { year: 1990, month: 5, day: undefined }],
  ["全体が欠落", {}],
]) {
  const results = computeCalculationResults(birth);
  check(
    `欠落入力（${label}）: 全要素が NONE`,
    results.length === 7 &&
      results.every(
        (r) => r.value === null && r.value_kind === "NONE" && validateCalculationResult(r).ok,
      ),
  );
}

if (failures.length > 0) {
  console.error(`stage2_calc: ${failures.length} 件の失敗`);
  for (const f of failures) console.error(` - ${f}`);
  process.exit(1);
}
console.log(`stage2_calc: ${passed} 件すべて合格`);
