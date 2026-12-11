// EVP-463 監査指摘（R463-1・R463-2）への修正の検証。
// 根本原因は「許可判定器が調べたものと、実際に使用するものと、配布するものが異なる」
// ことであり、修正は許可判定の責任の一元化によって行う。
// - R463-1: 実際に使用する規則集合（規則目録の写像）を許可検査の入力とし、
//   登録簿レコードとの対応（命術・要素・要素キー・属性）を照合すること。
//   実際に適用される競合解決規則も成立前に許可を確認すること。
// - R463-2: 混入検査が配布対象規則の実効許可を、実行経路と同じ許可判定器で
//   検査すること（公開段階・権利・継承・登録簿と目録の一致）。
// - 組み合わせ試験: 解釈規則1件の許可判定の条件の組み合わせを表形式で網羅する。
import { spawnSync } from "node:child_process";
import { cpSync, mkdirSync, mkdtempSync, readFileSync, writeFileSync } from "node:fs";
import { tmpdir } from "node:os";
import path from "node:path";
import { fileURLToPath } from "node:url";
import { computeMonpuBasic } from "../src/monpu/basic.mjs";
import { evaluateAction, loadRegistry } from "../src/permission/index.mjs";
import { inspectDataPayload } from "../src/permission/contamination.mjs";

const here = path.dirname(fileURLToPath(import.meta.url));
const phase1Root = path.resolve(here, "..");
const repoRoot = path.resolve(phase1Root, "..");
const readJson = (p) => JSON.parse(readFileSync(p, "utf8"));

let passed = 0;
const failures = [];
function check(name, cond, detail = "") {
  if (cond) passed += 1;
  else failures.push(detail ? `${name} :: ${detail}` : name);
}

function birthInput(birth) {
  return {
    schema_version: "1.0",
    birth_date: birth,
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
}
const g1Fixture = readJson(path.join(repoRoot, "notes", "phase0-baseline", "fixtures", "G1.json"));
const g2Fixture = readJson(path.join(repoRoot, "notes", "phase0-baseline", "fixtures", "G2.json"));
const g1Input = birthInput(g1Fixture.birth);
const g2Input = birthInput(g2Fixture.birth);
const canonical = loadRegistry();
const catalog = readJson(path.join(phase1Root, "data", "content", "interpretation_rules.json"));

/* ===== A. R463-1 負例A: 登録簿レコードの要素キーを変えると使用規則と検査対象がずれる ===== */
{
  const reg = structuredClone(canonical);
  reg.interpretation_rules.find((r) => r.rule_id === "attribute_map.life_path.1.LEAD").element_key = "2";
  const out = computeMonpuBasic(g1Input, { registry: reg });
  check(
    "R463-1 負例A: 使用規則と登録簿レコードの対応がずれれば基本式は不成立",
    out.ok === true && out.established === false,
    JSON.stringify(out.not_established_reasons ?? out).slice(0, 300),
  );
  check(
    "R463-1 負例A: 不成立時は核を確定しない（方式A）",
    out.integration_result.core_attribute_id === null &&
      out.integration_result.completion_status === "not_established" &&
      out.evidences.length === 0,
  );
  const lp = (out.individual_results ?? []).find(
    (i) => i.calculation_result.source_feature_id === "life_path",
  );
  check(
    "R463-1 負例A: 個別解釈も実際に使用する規則で検査され、対応がずれれば表示しない",
    lp !== undefined && lp.present_interpretation === false,
  );
  check(
    "R463-1 対照: 正本の登録簿では G1 が成立する",
    computeMonpuBasic(g1Input).established === true,
  );
}

/* ===== B. R463-1 負例B: 実際に適用される競合解決規則への明示的な禁止 ===== */
{
  const base = computeMonpuBasic(g2Input);
  check(
    "R463-1 負例Bの前提: 正本では G2 が成立し類型Cが適用される",
    base.established === true &&
      base.integration_result.conflicts.some(
        (c) => c.applied_rule_id === "monpu.basic.conflict_resolution.c_condition_switch",
      ),
    JSON.stringify(base.integration_result?.conflicts ?? base).slice(0, 300),
  );
  const reg = structuredClone(canonical);
  reg.interpretation_rules.push({
    rule_id: "monpu.basic.conflict_resolution.c_condition_switch",
    system_id: "monpu",
    feature_id: null,
    element_key: null,
    attribute_id: null,
    publication_permission: "PRIVATE_ONLY",
    integration_permission: "prohibited",
  });
  const out = computeMonpuBasic(g2Input, { registry: reg });
  check(
    "R463-1 負例B: 適用される競合解決規則が禁止されていれば基本式は不成立",
    out.ok === true && out.established === false,
    JSON.stringify(out.not_established_reasons ?? out).slice(0, 300),
  );
  check(
    "R463-1 負例B: 禁止された規則は適用済みとして記録されず、核も確定しない",
    out.integration_result.core_attribute_id === null &&
      out.integration_result.conflicts.length === 0 &&
      out.not_established_reasons.some(
        (r) => r.reason_code === "rule_publication_not_integration_allowed",
      ),
    JSON.stringify(out.not_established_reasons).slice(0, 300),
  );
}

/* ===== C. 組み合わせ試験: 解釈規則1件の許可判定（32通り） ===== */
{
  // 条件: (1) 規則自身の公開段階 (2) 権利確認または正当な継承の有無
  //       (3) 登録簿と実際の規則の一致 (4) 規則自身の統合許可
  //       (5) 所属命術・要素の上位許可。全て favorable な場合に限り許可される。
  const ruleId = "attribute_map.life_path.1.TEST";
  let combos = 0;
  for (const rulePub of ["INTEGRATION_ALLOWED", "CALCULATION_ONLY"]) {
    for (const rightsOk of [true, false]) {
      for (const correspondenceOk of [true, false]) {
        for (const ruleInt of ["allowed", "prohibited"]) {
          for (const capOk of [true, false]) {
            combos += 1;
            const registry = {
              systems: [
                {
                  system_id: "numerology",
                  publication_cap: capOk ? "INTEGRATION_ALLOWED" : "CALCULATION_ONLY",
                  rights_status: rightsOk ? "VERIFIED" : "UNVERIFIED",
                },
              ],
              features: [
                {
                  feature_id: "life_path",
                  system_id: "numerology",
                  publication_permission: "INTEGRATION_ALLOWED",
                  integration_permission: "allowed",
                },
              ],
              interpretation_rules: [
                {
                  rule_id: ruleId,
                  system_id: "numerology",
                  feature_id: "life_path",
                  element_key: correspondenceOk ? "1" : "2",
                  attribute_id: "LEAD",
                  publication_permission: rulePub,
                  integration_permission: ruleInt,
                },
              ],
              default_feature_permission: {
                publication_permission: "PRIVATE_ONLY",
                integration_permission: "prohibited",
              },
            };
            const usedRule = {
              rule_id: ruleId,
              source_system_id: "numerology",
              source_feature_id: "life_path",
              element_key: "1",
              attribute_id: "LEAD",
            };
            const cr = {
              source_system_id: "numerology",
              source_feature_id: "life_path",
              value: 1,
              value_kind: "EXACT",
              calculation_status: "CONFIRMED",
            };
            const ev = evaluateAction({
              action: "participate_integration",
              systemId: "numerology",
              featureId: "life_path",
              usedRules: [usedRule],
              calculationResult: cr,
              registry,
            });
            const expected =
              rulePub === "INTEGRATION_ALLOWED" && rightsOk && correspondenceOk && ruleInt === "allowed" && capOk;
            check(
              `組合せ pub=${rulePub} rights=${rightsOk} corr=${correspondenceOk} int=${ruleInt} cap=${capOk} → ${expected}`,
              ev.allowed === expected,
              JSON.stringify(ev.reason_codes),
            );
          }
        }
      }
    }
  }
  check("組合せ試験は32通りを網羅する", combos === 32);
}

/* ===== D. R463-2 負例: 混入検査の実効許可化 ===== */
{
  check(
    "R463-2 対照: 正本では規則目録・登録簿写しのいずれも検出ゼロ",
    inspectDataPayload("catalog", catalog, canonical).length === 0 &&
      inspectDataPayload("registry subset", { rules: canonical.interpretation_rules }, canonical).length === 0,
  );

  // 負例①: 規則自身の公開段階を CALCULATION_ONLY へ変更（登録簿側）。
  const regCalc = structuredClone(canonical);
  regCalc.interpretation_rules.find((r) => r.rule_id === "attribute_map.life_path.1.LEAD").publication_permission =
    "CALCULATION_ONLY";
  check(
    "R463-2 負例①: 公開段階 CALCULATION_ONLY の規則を含む配布データを検出する",
    inspectDataPayload("catalog", catalog, regCalc).some(
      (f) => f.identifier === "attribute_map.life_path.1.LEAD",
    ),
  );
  // 負例①': 目録側の写しだけを CALCULATION_ONLY に変えた場合も検出する。
  const catCalc = structuredClone(catalog);
  catCalc.rules.find((r) => r.rule_id === "attribute_map.life_path.1.LEAD").publication_permission =
    "CALCULATION_ONLY";
  check(
    "R463-2 負例①': 目録側の公開段階が登録簿と異なれば検出する",
    inspectDataPayload("catalog", catCalc, canonical).some(
      (f) => f.identifier === "attribute_map.life_path.1.LEAD",
    ),
  );

  // 負例②: 権利未確認・継承なしの新規規則を登録簿・目録へ追加。
  const regNew = structuredClone(canonical);
  const newRuleReg = {
    rule_id: "attribute_map.life_path.1.NEW",
    system_id: "numerology",
    feature_id: "life_path",
    element_key: "1",
    attribute_id: "LEAD",
    publication_permission: "INTEGRATION_ALLOWED",
    integration_permission: "allowed",
  };
  regNew.interpretation_rules.push(newRuleReg);
  const catNew = structuredClone(catalog);
  catNew.rules.push({
    ...newRuleReg,
    source_system_id: newRuleReg.system_id,
    source_feature_id: newRuleReg.feature_id,
    system_id: undefined,
    feature_id: undefined,
  });
  check(
    "R463-2 負例②: 権利未確認・継承なしの新規規則を含む配布データを検出する",
    inspectDataPayload("catalog", catNew, regNew).some(
      (f) => f.identifier === "attribute_map.life_path.1.NEW",
    ),
    JSON.stringify(inspectDataPayload("catalog", catNew, regNew)).slice(0, 300),
  );

  // 負例③: 登録簿と規則目録の要素キーを不一致にする。
  const regMismatch = structuredClone(canonical);
  regMismatch.interpretation_rules.find((r) => r.rule_id === "attribute_map.life_path.1.LEAD").element_key = "2";
  check(
    "R463-2 負例③: 登録簿と目録の内容不一致を検出する",
    inspectDataPayload("catalog", catalog, regMismatch).some(
      (f) => f.identifier === "attribute_map.life_path.1.LEAD",
    ),
  );

  // ビルド失敗（負例②の一時複製）: 登録簿・目録の双方へ新規規則を加えた複製は
  // ビルドが混入を検出して失敗する。
  const tmp = mkdtempSync(path.join(tmpdir(), "nenmon-fix463-"));
  for (const dir of ["src", "data", "build"]) {
    cpSync(path.join(phase1Root, dir), path.join(tmp, dir), { recursive: true });
  }
  cpSync(path.join(phase1Root, "package.json"), path.join(tmp, "package.json"));
  mkdirSync(path.join(tmp, "records"), { recursive: true });
  const regFile = path.join(tmp, "data", "registry.json");
  const regData = JSON.parse(readFileSync(regFile, "utf8"));
  regData.interpretation_rules.push(newRuleReg);
  writeFileSync(regFile, JSON.stringify(regData, null, 2) + "\n");
  const catFile = path.join(tmp, "data", "content", "interpretation_rules.json");
  const catData = JSON.parse(readFileSync(catFile, "utf8"));
  catData.rules.push({
    rule_id: "attribute_map.life_path.1.NEW",
    source_system_id: "numerology",
    source_feature_id: "life_path",
    element_key: "1",
    attribute_id: "LEAD",
    publication_permission: "INTEGRATION_ALLOWED",
    integration_permission: "allowed",
    basis: "負例②の再現用に追加した規則",
  });
  writeFileSync(catFile, JSON.stringify(catData, null, 2) + "\n");
  const build = spawnSync(process.execPath, [path.join(tmp, "build", "build.mjs")], { encoding: "utf8" });
  const record = JSON.parse(readFileSync(path.join(tmp, "records", "build_contamination_check.json"), "utf8"));
  check(
    "R463-2 負例②: 新規規則を含む複製のビルドは混入を検出して失敗する",
    build.status !== 0 &&
      record.ok === false &&
      record.findings.some((f) => f.identifier === "attribute_map.life_path.1.NEW"),
    `status=${build.status} findings=${JSON.stringify(record.findings).slice(0, 300)}`,
  );
}

if (failures.length > 0) {
  console.error(`fix463: ${failures.length} 件の失敗`);
  for (const f of failures) console.error(` - ${f}`);
  process.exit(1);
}
console.log(`fix463: ${passed} 件すべて合格`);
