// 第2段階 P1-06 の確認：基本式の移行（統合処理と固有結果）。
// - 基準7ケースで、属性集計・並び順・核・第2位・強化・競合と解決類型・
//   解決文・悩みの選定・年齢文脈が基準成果物と一致すること
// - 固有結果（IntegrationResult）と根拠（InterpretationEvidence）が契約検証を通過し、
//   結果から元の三命術の計算結果まで参照を辿れること
// - 不成立（方式A）・自己参照・部分集合の負例
// 本文（鑑定書の文章全文）の一致は P1-09・P1-12 の範囲であり、ここでは照合しない。
import { readFileSync, readdirSync } from "node:fs";
import path from "node:path";
import { fileURLToPath } from "node:url";
import { validateIntegrationResult, validateInterpretationEvidence } from "../src/contracts/index.mjs";
import { computeCalculationResults } from "../src/calc/index.mjs";
import { computeMonpuBasic } from "../src/monpu/basic.mjs";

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
function eq(a, b) {
  return JSON.stringify(a) === JSON.stringify(b);
}

function birthInputFor(fx) {
  return {
    schema_version: "1.0",
    birth_date: { year: fx.birth.year, month: fx.birth.month, day: fx.birth.day },
    birth_time: null,
    birth_place: null,
    calendar: "gregorian",
    timezone: "Asia/Tokyo",
    reference_datetime: fx.reference.now_supplied,
    requested_system_id: "monpu",
    mode: "basic",
    calculation_mode: "compat",
    selected_systems: ["numerology", "western", "four_pillars"],
    rule_set_id: "monpu.basic.v1",
  };
}

const fixtureFiles = readdirSync(fixturesDir).filter((f) => f.endsWith(".json")).sort();
for (const f of fixtureFiles) {
  const fx = JSON.parse(readFileSync(path.join(fixturesDir, f), "utf8"));
  const exp = JSON.parse(readFileSync(path.join(expectedDir, `${fx.case_id}.result.json`), "utf8"));
  const tag = fx.case_id;
  const out = computeMonpuBasic(birthInputFor(fx));

  check(`${tag}: 基本式が成立する`, out.ok === true && out.established === true);
  if (!out.ok || !out.established) continue;
  const ir = out.integration_result;

  check(`${tag}: IntegrationResult が契約検証を通過`, validateIntegrationResult(ir).ok);
  check(
    `${tag}: 状態契約（completed／conditional）`,
    ir.completion_status === "completed" && ir.basis_certainty === "conditional",
  );
  check(
    `${tag}: 帰属と規則参照`,
    ir.result_system_id === "monpu" &&
      ir.integration_rule_ref.rule_set_id === "monpu.basic.v1" &&
      ir.independent_basis_count === null,
  );

  // 属性集計（件数と出現元）
  const tallyMap = Object.fromEntries(
    ir.attribute_tallies.map((t) => [t.attribute_id, { count: t.count, sources: t.source_feature_ids }]),
  );
  check(
    `${tag}: 属性集計が基準と一致`,
    eq(Object.keys(tallyMap).sort(), Object.keys(exp.attribute_counts).sort()) &&
      Object.entries(exp.attribute_counts).every(
        ([code, v]) => tallyMap[code] && tallyMap[code].count === v.count && eq(tallyMap[code].sources, v.sources),
      ),
  );
  check(
    `${tag}: 属性の並び順が基準と一致`,
    eq(
      ir.attribute_tallies.map((t) => t.attribute_id),
      exp.sorted_attributes,
    ) && eq(out.detail.sorted_attributes, exp.sorted_attributes),
  );
  check(`${tag}: 核が基準と一致`, ir.core_attribute_id === exp.core);
  check(`${tag}: 第2位が基準と一致`, out.detail.second_attribute_id === exp.second);
  check(`${tag}: 強化属性が基準と一致`, eq(ir.reinforced_attribute_ids, exp.reinforced));

  // 競合と解決類型・解決文
  check(
    `${tag}: 競合が基準と一致`,
    ir.conflicts.length === exp.conflicts.length &&
      ir.conflicts.every((c, i) => {
        const e = exp.conflicts[i];
        return (
          c.axis_code === e.axis_code &&
          eq(c.attribute_ids, [e.a, e.b]) &&
          c.resolution_type === e.resolution_type &&
          (c.resolution_type === "G_undefined") === (c.applied_rule_id === null)
        );
      }),
  );
  check(
    `${tag}: 解決文が基準と一致`,
    out.detail.conflicts.every((c, i) => {
      const e = exp.conflicts[i];
      return (
        c.resolution_sentence === e.resolution_text &&
        c.attempted_in_chapter1 === e.attempted_in_chapter1 &&
        c.included_in_chapter1 === e.included_in_chapter1
      );
    }),
  );

  // 悩みの選定
  check(
    `${tag}: 悩みの選定が基準と一致`,
    out.detail.concern.code === exp.concern.code &&
      out.detail.concern.mode === exp.concern.mode &&
      out.detail.concern.is_conflict_driven === exp.concern.is_conflict_driven,
  );

  // 年齢文脈
  check(
    `${tag}: 年齢文脈が基準と一致`,
    ir.derived_context.age_years === exp.age && ir.derived_context.age_stage_id === exp.age_stage.id,
  );

  // 根拠の追跡：集計された全属性に採用根拠があり、各根拠が計算結果へ辿れること。
  check(
    `${tag}: 根拠が契約検証を通過`,
    out.evidences.every((ev) => validateInterpretationEvidence(ev).ok),
  );
  check(
    `${tag}: 採用根拠 ID が根拠一覧と一致`,
    eq(ir.adopted_evidence_ids, out.evidences.map((e) => e.evidence_id)),
  );
  const calcKeys = new Set(out.calculation_results.map((cr) => `${cr.source_system_id}:${cr.source_feature_id}`));
  check(
    `${tag}: 根拠から計算結果へ辿れる`,
    out.evidences.every((ev) => ev.dependency_ids.every((d) => calcKeys.has(d.id))),
  );
  check(
    `${tag}: 集計の全属性に根拠がある`,
    ir.attribute_tallies.every((t) =>
      out.evidences.some((ev) => ev.semantic_attribute_id === t.attribute_id),
    ),
  );
  check(`${tag}: 除外は空（基本式では除外しない）`, eq(ir.excluded, []));
}

/* ===== 負例 ===== */

const fx1 = JSON.parse(readFileSync(path.join(fixturesDir, "G1.json"), "utf8"));
const base = birthInputFor(fx1);
const baseResults = computeCalculationResults(base.birth_date);

// (1) 一軸の計算結果が値なし → 不成立（方式A）。部分的な基本式は生成されない。
{
  const broken = baseResults.map((cr) =>
    cr.source_feature_id === "sun_sign"
      ? { ...cr, value: null, value_kind: "NONE", calculation_status: "INDETERMINATE" }
      : cr,
  );
  const out = computeMonpuBasic(base, { calculationResults: broken });
  check("負例(計算不可): 不成立になる", out.ok === true && out.established === false);
  check(
    "負例(計算不可): 状態契約は not_established／null",
    out.integration_result.completion_status === "not_established" &&
      out.integration_result.basis_certainty === null &&
      validateIntegrationResult(out.integration_result).ok,
  );
  check(
    "負例(計算不可): 部分的な基本式を生成しない",
    out.integration_result.attribute_tallies.length === 0 &&
      out.integration_result.core_attribute_id === null &&
      out.integration_result.adopted_evidence_ids.length === 0 &&
      out.detail === null,
  );
  check(
    "負例(計算不可): 不成立理由と個別結果が保持される",
    out.not_established_reasons.some((r) => r.feature_id === "sun_sign" && r.reason_code === "calculation_unavailable") &&
      out.calculation_results.length === 7,
  );
}

// (2) 一軸が欠落した計算結果の集合 → 不成立（二軸で成立することはない）。
{
  const partial = baseResults.filter((cr) => cr.source_feature_id !== "twelve_stage");
  const out = computeMonpuBasic(base, { calculationResults: partial });
  check(
    "負例(二軸のみ): 不成立になる",
    out.ok === true && out.established === false &&
      out.not_established_reasons.some((r) => r.feature_id === "twelve_stage"),
  );
}

// (3) 一軸の許可が欠ける → 不成立（許可の迂回防止の接口確認）。
{
  const out = computeMonpuBasic(base, {
    featurePermissions: { life_path: true, sun_sign: true, twelve_stage: false },
  });
  check(
    "負例(許可欠落): 不成立になる",
    out.ok === true && out.established === false &&
      out.not_established_reasons.some(
        (r) => r.feature_id === "twelve_stage" && r.reason_code === "permission_denied",
      ),
  );
}

// (4) 紋譜命術自身を構成命術に含む入力 → 拒否（自己参照）。
{
  const input = structuredClone(base);
  input.selected_systems = ["numerology", "western", "four_pillars", "monpu"];
  const out = computeMonpuBasic(input);
  check(
    "負例(自己参照の入力): 拒否される",
    out.ok === false && out.errors.some((e) => e.code === "self_reference"),
  );
}

// (5) 紋譜命術自身の計算結果が材料に混入 → 拒否（循環防止の二重防御）。
{
  const forged = [
    ...baseResults,
    {
      schema_version: "1.0",
      source_system_id: "monpu",
      source_feature_id: "monpu_basic",
      role: "axis",
      value: "x",
      calculation_status: "CONFIRMED",
      value_kind: "EXACT",
      method_ref: { method_id: "forged", engine_version: "0" },
      dependency_ids: [],
      trace: null,
    },
  ];
  const out = computeMonpuBasic(base, { calculationResults: forged });
  check(
    "負例(自己の計算結果の混入): 拒否される",
    out.ok === false && out.errors.some((e) => e.code === "self_reference"),
  );
}

// (6) 構成命術の部分集合・厳密モード → Phase 1 の入力として拒否。
{
  const partial = structuredClone(base);
  partial.selected_systems = ["numerology", "western"];
  check(
    "負例(部分集合): 拒否される",
    computeMonpuBasic(partial).errors?.some((e) => e.code === "phase1_scope") === true,
  );
  const strict = structuredClone(base);
  strict.calculation_mode = "strict";
  check(
    "負例(厳密モード): 拒否される",
    computeMonpuBasic(strict).errors?.some((e) => e.code === "phase1_scope") === true,
  );
}

if (failures.length > 0) {
  console.error(`stage2_monpu: ${failures.length} 件の失敗`);
  for (const f of failures) console.error(` - ${f}`);
  process.exit(1);
}
console.log(`stage2_monpu: ${passed} 件すべて合格`);
