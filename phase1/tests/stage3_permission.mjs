// 第3段階 P1-07 の確認：許可判定の実装（実効許可の導出・混入検査）。
// - 基準7ケースで三軸すべての実効許可が導出され、紋譜命術の提示許可（Pmonpu）が揃うこと
// - 補遺（初版）補遺1 §1.6 の設定ミス判定例で、全ての行為が拒否されること
// - 命術単位の上限を要素側の設定で突破できないこと
// - 規則自身の統合許可（改訂補遺 改訂1 条件3b）・未登録規則・権利条件の拒否
// - 導出した許可を基本式へ渡すと、許可の欠けた軸がある場合は不成立（方式A）になること
// - 許可されていない命術の計算結果が基本式へ混入しないこと
// - 混入検査：Phase 1 のデータ・実装は無混入、合成した混入物は検出されること
import { readFileSync, readdirSync } from "node:fs";
import path from "node:path";
import { fileURLToPath } from "node:url";
import { computeCalculationResults } from "../src/calc/index.mjs";
import { computeMonpuBasic } from "../src/monpu/basic.mjs";
import {
  deriveFeaturePermissions,
  effectivePublicationPermission,
  evaluateAction,
  evaluateMonpuBasicPermissions,
  loadRegistry,
} from "../src/permission/index.mjs";
import { inspectArtifacts } from "../src/permission/contamination.mjs";

const here = path.dirname(fileURLToPath(import.meta.url));
const phase1Root = path.resolve(here, "..");
const repoRoot = path.resolve(here, "..", "..");
const fixturesDir = path.join(repoRoot, "notes", "phase0-baseline", "fixtures");

let passed = 0;
const failures = [];
function check(name, cond) {
  if (cond) passed += 1;
  else failures.push(name);
}

const registry = loadRegistry();

/* ===== 基準7ケース：実効許可の導出と Pmonpu ===== */
const fixtureFiles = readdirSync(fixturesDir).filter((f) => f.endsWith(".json")).sort();
for (const f of fixtureFiles) {
  const fx = JSON.parse(readFileSync(path.join(fixturesDir, f), "utf8"));
  const crs = computeCalculationResults(fx.birth);
  const derived = deriveFeaturePermissions({ calculationResults: crs });
  check(
    `${fx.case_id}: 三軸すべての統合参加が許可される`,
    derived.feature_permissions.life_path === true &&
      derived.feature_permissions.sun_sign === true &&
      derived.feature_permissions.twelve_stage === true,
  );
  const monpu = evaluateMonpuBasicPermissions({
    calculationResults: crs,
    extraRuleIds: ["monpu.basic.conflict_resolution.f_priority", "monpu.basic.narrative.intro"],
  });
  check(`${fx.case_id}: 紋譜命術の提示許可（Pmonpu）が揃う`, monpu.presentable === true);
}

/* ===== 補遺1 §1.6：設定ミスの判定例 ===== */
{
  const synthetic = structuredClone(registry);
  synthetic.features.push({
    feature_id: "rokusei_star",
    system_id: "rokusei",
    publication_permission: "INTEGRATION_ALLOWED", // 誤設定（命術の上限は CALCULATION_ONLY）
    integration_permission: "allowed", // 誤設定
    verification_status: "UNVERIFIED",
  });
  const calc = evaluateAction({
    action: "publish_calculation",
    systemId: "rokusei",
    featureId: "rokusei_star",
    registry: synthetic,
  });
  const interp = evaluateAction({
    action: "publish_interpretation",
    systemId: "rokusei",
    featureId: "rokusei_star",
    registry: synthetic,
  });
  const integ = evaluateAction({
    action: "participate_integration",
    systemId: "rokusei",
    featureId: "rokusei_star",
    registry: synthetic,
  });
  check("判定例: 計算結果の公開も権利条件で拒否される", calc.allowed === false && calc.reason_codes.includes("rights_unverified"));
  check("判定例: 個別解釈の公開が拒否される", interp.allowed === false && interp.reason_codes.includes("effective_level_below_interpretation_allowed"));
  check("判定例: 統合参加が拒否される", integ.allowed === false && integ.reason_codes.includes("effective_level_not_integration_allowed"));

  const rokusei = synthetic.systems.find((s) => s.system_id === "rokusei");
  const feature = synthetic.features.find((f) => f.feature_id === "rokusei_star");
  check(
    "判定例: 実効公開許可は命術の上限 CALCULATION_ONLY に制限される",
    effectivePublicationPermission(rokusei, feature, null) === "CALCULATION_ONLY",
  );
}

/* ===== 規則自身の統合許可（条件3b）と未登録規則 ===== */
{
  const synthetic = structuredClone(registry);
  synthetic.interpretation_rules.push({
    rule_id: "synthetic.rule.no_integration",
    system_id: "numerology",
    feature_id: "life_path",
    element_key: "1",
    attribute_id: "LEAD",
    publication_permission: "INTEGRATION_ALLOWED",
    integration_permission: "prohibited",
  });
  const crs = computeCalculationResults({ year: 1990, month: 3, day: 24 });
  const lp = crs.find((c) => c.source_feature_id === "life_path");
  const ev = evaluateAction({
    action: "participate_integration",
    systemId: "numerology",
    featureId: "life_path",
    ruleIds: ["synthetic.rule.no_integration"],
    calculationResult: lp,
    registry: synthetic,
  });
  check(
    "条件3b: 規則自身の統合許可が無い規則を使う統合は拒否される",
    ev.allowed === false && ev.reason_codes.includes("rule_integration_not_allowed"),
  );
  const evUnknown = evaluateAction({
    action: "participate_integration",
    systemId: "numerology",
    featureId: "life_path",
    ruleIds: ["synthetic.rule.unregistered"],
    calculationResult: lp,
    registry: synthetic,
  });
  check(
    "未登録の解釈規則は利用できない",
    evUnknown.allowed === false && evUnknown.reason_codes.includes("rule_not_registered"),
  );
}

/* ===== 権利条件：継承の無い新規要素は権利未確認で拒否、VERIFIED なら許可 ===== */
{
  const synthetic = structuredClone(registry);
  synthetic.features.push({
    feature_id: "moon_sign",
    system_id: "western",
    publication_permission: "INTEGRATION_ALLOWED",
    integration_permission: "allowed",
    verification_status: "UNVERIFIED",
  });
  const denied = evaluateAction({
    action: "publish_interpretation",
    systemId: "western",
    featureId: "moon_sign",
    registry: synthetic,
  });
  check(
    "権利条件: 継承の対象でない新規要素は権利未確認で拒否される",
    denied.allowed === false && denied.reason_codes.includes("rights_unverified"),
  );
  const verifiedReg = structuredClone(synthetic);
  verifiedReg.systems.find((s) => s.system_id === "western").rights_status = "VERIFIED";
  const allowed = evaluateAction({
    action: "publish_interpretation",
    systemId: "western",
    featureId: "moon_sign",
    registry: verifiedReg,
  });
  check("権利条件: 権利確認状態が VERIFIED なら許可される", allowed.allowed === true);
}

/* ===== 条件5（入力状態）：値なし・状態不一致では統合参加できない ===== */
{
  const crs = computeCalculationResults({ year: 1990, month: 3, day: 24 });
  const broken = crs.map((cr) =>
    cr.source_feature_id === "sun_sign"
      ? { ...cr, value: null, value_kind: "NONE", calculation_status: "INDETERMINATE" }
      : cr,
  );
  const derived = deriveFeaturePermissions({ calculationResults: broken });
  check(
    "条件5: 値なしの要素は統合参加が許可されない",
    derived.feature_permissions.sun_sign === false &&
      derived.details.sun_sign.reason_codes.includes("input_state_not_integrable"),
  );
  const tampered = crs.map((cr) =>
    cr.source_feature_id === "sun_sign" ? { ...cr, calculation_status: "CONFIRMED", value_kind: "EXACT" } : cr,
  );
  const derived2 = deriveFeaturePermissions({ calculationResults: tampered });
  check(
    "条件5: 判定表と異なる状態の要素は統合参加が許可されない（互換モードで一律適用）",
    derived2.feature_permissions.sun_sign === false,
  );
}

/* ===== 導出許可と基本式の連携（方式A）／混入防止 ===== */
{
  const fx = JSON.parse(readFileSync(path.join(fixturesDir, "G1.json"), "utf8"));
  const input = {
    schema_version: "1.0",
    birth_date: fx.birth,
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
  const crs = computeCalculationResults(fx.birth);
  const derived = deriveFeaturePermissions({ calculationResults: crs });
  const okOut = computeMonpuBasic(input, { featurePermissions: derived.feature_permissions });
  check("連携: 導出許可を渡すと基本式が成立する", okOut.ok === true && okOut.established === true);

  const deniedOut = computeMonpuBasic(input, {
    featurePermissions: { ...derived.feature_permissions, twelve_stage: false },
  });
  check(
    "連携: 許可の欠けた軸がある場合は不成立（方式A）になる",
    deniedOut.ok === true &&
      deniedOut.established === false &&
      deniedOut.integration_result.completion_status === "not_established" &&
      deniedOut.integration_result.basis_certainty === null &&
      deniedOut.not_established_reasons.some(
        (r) => r.feature_id === "twelve_stage" && r.reason_code === "permission_denied",
      ),
  );

  // 許可されていない命術の計算結果を混ぜても、基本式の結果へ混入しない。
  const forged = [
    ...crs,
    {
      schema_version: "1.0",
      source_system_id: "rokusei",
      source_feature_id: "rokusei_star",
      role: "axis",
      value: "x",
      calculation_status: "CONFIRMED",
      value_kind: "EXACT",
      method_ref: { method_id: "forged", engine_version: "0" },
      dependency_ids: [],
      trace: null,
    },
  ];
  const mixed = computeMonpuBasic(input, { calculationResults: forged });
  check(
    "混入防止: 未許可命術の計算結果は固有結果へ混入しない",
    mixed.ok === true &&
      mixed.established === true &&
      !JSON.stringify(mixed.integration_result).includes("rokusei") &&
      mixed.evidences.every((e) => ["numerology", "western", "four_pillars"].includes(e.source_system_id)),
  );
}

/* ===== Pmonpu の失敗形：紋譜命術自身の上限を引き下げると提示できない ===== */
{
  const synthetic = structuredClone(registry);
  synthetic.systems.find((s) => s.system_id === "monpu").publication_cap = "CALCULATION_ONLY";
  const crs = computeCalculationResults({ year: 1990, month: 3, day: 24 });
  const monpu = evaluateMonpuBasicPermissions({ calculationResults: crs, registry: synthetic });
  check(
    "Pmonpu: 紋譜命術自身の上限が下がれば提示許可は揃わない",
    monpu.presentable === false && monpu.reason_codes.includes("effective_level_not_integration_allowed"),
  );
}

/* ===== 混入検査 ===== */
{
  const files = [];
  const contentDir = path.join(phase1Root, "data", "content");
  for (const name of readdirSync(contentDir).filter((f) => f.endsWith(".json"))) {
    const text = readFileSync(path.join(contentDir, name), "utf8");
    files.push({ name: `data/content/${name}`, text, payload: JSON.parse(text) });
  }
  const jaText = readFileSync(path.join(phase1Root, "data", "resources", "ja.json"), "utf8");
  files.push({ name: "data/resources/ja.json", text: jaText });
  const srcDirs = ["calc", "contracts", "monpu", "narrative", "permission", "report"];
  for (const dir of srcDirs) {
    for (const name of readdirSync(path.join(phase1Root, "src", dir)).filter((f) => f.endsWith(".mjs"))) {
      files.push({ name: `src/${dir}/${name}`, text: readFileSync(path.join(phase1Root, "src", dir, name), "utf8") });
    }
  }
  files.push({ name: "src/data_sources.mjs", text: readFileSync(path.join(phase1Root, "src", "data_sources.mjs"), "utf8") });
  const clean = inspectArtifacts(files);
  check(
    "混入検査: Phase 1 の正本データと実装に未許可データの混入は無い",
    clean.ok === true && clean.findings.length === 0,
  );
  if (!clean.ok) for (const f of clean.findings) console.error("  finding:", JSON.stringify(f));

  const contaminatedPayload = inspectArtifacts([
    { name: "synthetic", payload: { element_texts: { taiyi_feature: { headline: "x" } } } },
  ]);
  check(
    "混入検査: 未許可要素のデータ本体を検出する",
    contaminatedPayload.ok === false &&
      contaminatedPayload.findings.some((f) => f.kind === "unpermitted_feature_data"),
  );
  const contaminatedText = inspectArtifacts([{ name: "synthetic", text: "const s = \"taiyi\";" }]);
  check(
    "混入検査: PRIVATE_ONLY 命術の識別子を検出する",
    contaminatedText.ok === false &&
      contaminatedText.findings.some((f) => f.kind === "private_only_system_reference"),
  );
  const contaminatedRule = inspectArtifacts([
    { name: "synthetic", payload: { rules: [{ rule_id: "attribute_map.x", source_feature_id: "taiyi_feature" }] } },
  ]);
  check(
    "混入検査: 未許可要素の解釈規則を検出する",
    contaminatedRule.ok === false &&
      contaminatedRule.findings.some((f) => f.kind === "unpermitted_rule_data"),
  );
}

if (failures.length > 0) {
  console.error(`stage3_permission: ${failures.length} 件の失敗`);
  for (const f of failures) console.error(` - ${f}`);
  process.exit(1);
}
console.log(`stage3_permission: ${passed} 件すべて合格`);
