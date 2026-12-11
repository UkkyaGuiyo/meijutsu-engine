// 第1段階（P1-01〜P1-03）の動作確認。
// - 登録簿の読み込みと紋譜命術エントリの取得
// - データ契約の検証（正常系・異常系）
// 回帰試験（基準7ケースとの照合）は P1-12 の範囲であり、ここには含めない。
import { readFile } from "node:fs/promises";
import path from "node:path";
import { fileURLToPath } from "node:url";
import {
  SCHEMA_VERSIONS,
  validateBirthInput,
  validateBirthInputPhase1,
  validateCalculationResult,
  validateIntegrationResult,
  validateInterpretationEvidence,
  validateLocalizedReport,
  validateNarrativePlan,
} from "../src/contracts/index.mjs";

const here = path.dirname(fileURLToPath(import.meta.url));
const registry = JSON.parse(await readFile(path.join(here, "..", "data", "registry.json"), "utf8"));

let passed = 0;
const failures = [];
function check(name, cond) {
  if (cond) passed += 1;
  else failures.push(name);
}
function expectOk(name, res) {
  check(`${name}（ok）`, res.ok === true);
  if (!res.ok) failures.push(`${name} のエラー内容: ${JSON.stringify(res.errors)}`);
}
function expectNg(name, res, code = null) {
  check(`${name}（拒否）`, res.ok === false);
  if (code) check(`${name}（コード ${code}）`, res.errors.some((e) => e.code === code));
}

// ---- 登録簿 ----
check("登録簿は20命術", registry.systems.length === 20);
check(
  "登録番号は1〜20の連番",
  registry.systems.every((s, i) => s.registration_no === i + 1),
);
const monpu = registry.systems.find((s) => s.system_id === "monpu");
check("紋譜命術エントリが取得できる", monpu !== undefined);
check("紋譜命術は第20命術", monpu.registration_no === 20);
check("紋譜命術の型は SYNTHESIS", monpu.calculation_type === "SYNTHESIS");
check("紋譜命術の起源は ORIGINAL", monpu.origin === "ORIGINAL");
check(
  "紋譜命術の依存要素は現行三要素",
  JSON.stringify(monpu.dependencies.features) === JSON.stringify(["life_path", "sun_sign", "twelve_stage"]),
);
check("紋譜命術は統合材料に使えない", monpu.usable_as_integration_material === false);
check("紋譜命術はカスタム候補集合に含めない", monpu.includable_in_custom_candidate_set === false);
check("基本式の規則セット ID", monpu.rule_sets[0].rule_set_id === "monpu.basic.v1");
check("許可対象の要素は3件のみ", registry.features.length === 3);
check(
  "許可対象3要素は全て INTEGRATION_ALLOWED・統合許可・VERIFIED",
  registry.features.every(
    (f) =>
      f.publication_permission === "INTEGRATION_ALLOWED" &&
      f.integration_permission === "allowed" &&
      f.verification_status === "VERIFIED",
  ),
);
const seihei = registry.systems.find((s) => s.system_id === "seihei");
check("星平会海の型は COMPOSITE（実測確認済み）", seihei.calculation_type === "COMPOSITE");
check(
  "紋譜命術・星平会海以外の型分類は未確定のまま",
  registry.systems.every(
    (s) => s.system_id === "monpu" || s.system_id === "seihei" || s.calculation_type === null,
  ),
);
const taiyi = registry.systems.find((s) => s.system_id === "taiyi");
check("太乙神数は UNIMPLEMENTED・上限 PRIVATE_ONLY（固定）", taiyi.calculation_status === "UNIMPLEMENTED" && taiyi.publication_cap === "PRIVATE_ONLY");
check(
  "現代分類術4種の上限は CALCULATION_ONLY",
  ["rokusei", "doubutsu", "zerogaku", "tensei"].every(
    (id) => registry.systems.find((s) => s.system_id === id).publication_cap === "CALCULATION_ONLY",
  ),
);
check("スキーマ版の記録は6契約分ある", Object.keys(SCHEMA_VERSIONS).length === 6);

// ---- BirthInput ----
const birthInput = {
  schema_version: "1.0",
  birth_date: { year: 1990, month: 5, day: 17 },
  birth_time: null,
  birth_place: null,
  calendar: "gregorian",
  timezone: "Asia/Tokyo",
  reference_datetime: "2026-12-11T12:00:00+09:00",
  requested_system_id: "monpu",
  mode: "basic",
  calculation_mode: "compat",
  selected_systems: ["numerology", "western", "four_pillars"],
  rule_set_id: "monpu.basic.v1",
};
expectOk("BirthInput 正常系", validateBirthInput(birthInput));
expectOk("BirthInput Phase 1 有効入力", validateBirthInputPhase1(birthInput));
const noMonth = structuredClone(birthInput);
delete noMonth.birth_date.month;
expectNg("BirthInput 月の欠落", validateBirthInput(noMonth), "missing");
const customMode = structuredClone(birthInput);
customMode.mode = "custom";
expectOk("BirthInput custom は契約自体は正常", validateBirthInput(customMode));
expectNg("BirthInput custom は Phase 1 では拒否", validateBirthInputPhase1(customMode), "phase1_scope");
const selfRef = structuredClone(birthInput);
selfRef.selected_systems = ["numerology", "western", "four_pillars", "monpu"];
expectNg("BirthInput 紋譜命術自身の混入", validateBirthInputPhase1(selfRef), "self_reference");
const partial = structuredClone(birthInput);
partial.selected_systems = ["numerology", "western"];
expectNg("BirthInput 構成命術の部分集合", validateBirthInputPhase1(partial), "phase1_scope");

// ---- CalculationResult ----
const calcResult = {
  schema_version: "1.0",
  source_system_id: "numerology",
  source_feature_id: "life_path",
  role: "axis",
  value: 5,
  calculation_status: "CONFIRMED",
  value_kind: "EXACT",
  method_ref: { method_id: "life_path.individual_reduction", engine_version: "phase0-baseline" },
  dependency_ids: [],
  trace: { month_steps: [5], day_steps: [1, 7, 8], year_steps: [1, 9, 9, 0, 19, 10, 1], total: 23, final_steps: [23, 5] },
};
expectOk("CalculationResult 正常系", validateCalculationResult(calcResult));
const nullExact = structuredClone(calcResult);
nullExact.value = null;
expectNg("CalculationResult 値 null かつ EXACT", validateCalculationResult(nullExact), "cross");
const noneWithValue = structuredClone(calcResult);
noneWithValue.value_kind = "NONE";
expectNg("CalculationResult NONE かつ値あり", validateCalculationResult(noneWithValue), "cross");
const badLifePath = structuredClone(calcResult);
badLifePath.value = 10;
expectNg("CalculationResult ライフパスの値域外", validateCalculationResult(badLifePath), "value_type");

// ---- InterpretationEvidence ----
const evidence = {
  schema_version: "1.0",
  evidence_id: "numerology:life_path:rule-x:LEAD",
  source_system_id: "numerology",
  source_feature_id: "life_path",
  interpretation_rule_id: "rule-x",
  semantic_attribute_id: "LEAD",
  semantic_domain_id: null,
  applicability_conditions: [],
  dependency_ids: [{ kind: "feature", id: "numerology:life_path" }],
  source_reference: { source_name: "content_data.json（現行データ）", edition: null, locator: null },
};
expectOk("InterpretationEvidence 正常系", validateInterpretationEvidence(evidence));
const ruleDep = structuredClone(evidence);
ruleDep.dependency_ids = [{ kind: "rule", id: "rule-x" }];
expectNg("InterpretationEvidence 依存種別 rule の混入", validateInterpretationEvidence(ruleDep), "enum");

// ---- IntegrationResult ----
const integrationResult = {
  schema_version: "1.0",
  result_system_id: "monpu",
  result_id: "result-1",
  adopted_evidence_ids: ["ev-1"],
  excluded: [],
  conflicts: [],
  attribute_tallies: [{ attribute_id: "LEAD", count: 2, source_feature_ids: ["life_path", "sun_sign"] }],
  core_attribute_id: "LEAD",
  reinforced_attribute_ids: ["LEAD"],
  derived_context: { age_years: 36, age_stage_id: "S4" },
  integration_rule_ref: { rule_set_id: "monpu.basic.v1", version: "1" },
  independent_basis_count: null,
  completion_status: "completed",
  basis_certainty: "conditional",
};
expectOk("IntegrationResult 成立時", validateIntegrationResult(integrationResult));
const notEstablished = structuredClone(integrationResult);
notEstablished.completion_status = "not_established";
notEstablished.basis_certainty = null;
notEstablished.adopted_evidence_ids = [];
expectOk("IntegrationResult 不成立時（方式A）", validateIntegrationResult(notEstablished));
const badNotEstablished = structuredClone(notEstablished);
badNotEstablished.basis_certainty = "exact";
expectNg("IntegrationResult 不成立時に exact を名乗る", validateIntegrationResult(badNotEstablished), "cross");
const badCompleted = structuredClone(integrationResult);
badCompleted.basis_certainty = null;
expectNg("IntegrationResult 成立時に確実性が null", validateIntegrationResult(badCompleted), "cross");

// ---- NarrativePlan ----
const plan = {
  schema_version: "1.0",
  plan_id: "plan-1",
  chapters: [
    {
      order: 1,
      role: "intro",
      template_id: "tpl-intro",
      evidence_ids: [],
      template_args: {
        core: { ref_kind: "integration_result", ref_id: "result-1", field: "core_attribute_id" },
        age_years: 36,
      },
    },
  ],
  contributing_systems: ["numerology", "western", "four_pillars"],
  selected_concern_attribute_id: null,
};
expectOk("NarrativePlan 正常系（型付き参照）", validateNarrativePlan(plan));
const proseArg = structuredClone(plan);
proseArg.chapters[0].template_args = { note: "これは自然言語の文章です" };
expectNg("NarrativePlan 文章の直接埋め込み", validateNarrativePlan(proseArg), "natural_language_suspect");
const badRef = structuredClone(plan);
badRef.chapters[0].template_args = { core: { ref_kind: "unknown_kind", ref_id: "x", field: "y" } };
expectNg("NarrativePlan 未定義の参照種別", validateNarrativePlan(badRef), "enum");

// ---- LocalizedReport ----
const report = {
  schema_version: "1.0",
  language: "ja",
  plan_id: "plan-1",
  pair_id: "pair-1",
  chapters: [{ chapter_no: 1, title: "導入", paragraphs: ["本文"] }],
  body: "本文",
  resource_versions: { text_resource_version: "1.0", template_version: "1.0" },
  total_chars_body: 2,
};
expectOk("LocalizedReport 正常系", validateLocalizedReport(report));
const emptyBody = structuredClone(report);
emptyBody.body = "";
expectNg("LocalizedReport 空の本文", validateLocalizedReport(emptyBody));
const futureSchema = structuredClone(report);
futureSchema.schema_version = "2.0";
expectNg("未知のメジャー版", validateLocalizedReport(futureSchema), "unknown_major_version");

// ---- 結果 ----
if (failures.length > 0) {
  console.error(`smoke: ${failures.length} 件の失敗`);
  for (const f of failures) console.error(` - ${f}`);
  process.exit(1);
}
console.log(`smoke: ${passed} 件すべて合格`);
