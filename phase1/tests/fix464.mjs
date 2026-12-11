// EVP-464 監査指摘（R464-1・R464-2）への修正の検証。
// 彼女の原則は二つ：
// (1) 規則の権利条件は統合だけでなく個別解釈にも適用する。
// (2) 検査対象が欠落している場合は、検査を省略せず拒否する。
// 修正は、必要な規則集合（固定三軸について凍結正本から要求される116件の写像）を
// 先に確定し、登録簿・規則目録との対応を照合してから規則ごとの実効許可を検査する
// 方式で行う（許可判定器そのものは複雑化しない）。
import { spawnSync } from "node:child_process";
import { cpSync, mkdirSync, mkdtempSync, readFileSync, writeFileSync } from "node:fs";
import { tmpdir } from "node:os";
import path from "node:path";
import { fileURLToPath } from "node:url";
import { computeMonpuBasic } from "../src/monpu/basic.mjs";
import {
  evaluateAction,
  loadRegistry,
  validateRequiredRuleSet,
} from "../src/permission/index.mjs";
import {
  inspectDataPayload,
  inspectRequiredRuleSet,
} from "../src/permission/contamination.mjs";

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
const g1Input = birthInput(g1Fixture.birth);
const canonical = loadRegistry();
const catalog = readJson(path.join(phase1Root, "data", "content", "interpretation_rules.json"));
const TARGET_RULE = "attribute_map.life_path.1.LEAD";

/* ===== A. R464-1 彼女の負例: 規則の公開段階変更で継承資格を失わせる ===== */
{
  // 登録簿側の規則の公開段階を変えると、固定継承一覧との内容照合で継承資格を失う。
  // 所属命術（numerology）の権利状態は UNVERIFIED のままである。
  const reg = structuredClone(canonical);
  reg.interpretation_rules.find((r) => r.rule_id === TARGET_RULE).publication_permission =
    "INTERPRETATION_ALLOWED";
  const out = computeMonpuBasic(g1Input, { registry: reg });
  check(
    "R464-1 負例: 基本式は不成立で統合根拠は生成されない",
    out.ok === true &&
      out.established === false &&
      out.evidences.length === 0 &&
      out.integration_result.core_attribute_id === null,
    JSON.stringify(out.not_established_reasons ?? out).slice(0, 300),
  );
  const lp = (out.individual_results ?? []).find(
    (i) => i.calculation_result.source_feature_id === "life_path",
  );
  check(
    "R464-1 負例: 規則の権利条件が満たされなければ個別解釈は公開しない",
    lp !== undefined && lp.present_interpretation === false,
    JSON.stringify(lp ?? out.individual_results).slice(0, 300),
  );
  check(
    "R464-1 負例: 計算結果の公開は（それ自身の条件が揃えば）維持される",
    lp !== undefined && lp.present_calculation === true,
  );
  check(
    "R464-1 対照: 正本の登録簿では G1 の個別解釈が表示可である",
    (() => {
      const o = computeMonpuBasic(g1Input);
      const i = o.individual_results.find(
        (x) => x.calculation_result.source_feature_id === "life_path",
      );
      return o.established === true && i.present_interpretation === true;
    })(),
  );
}

/* ===== B. R464-1 彼女の状態表: 共通許可判定器の各行為への同一条件の適用 ===== */
{
  // 解釈規則1件について、行為（計算公開・個別解釈・統合参加）ごとの期待値を
  // 彼女の状態表どおりに確認する。規則の権利条件と公開段階だけを変える。
  function syntheticRegistry({ rightsStatus, rulePublication }) {
    return {
      systems: [
        { system_id: "numerology", publication_cap: "INTEGRATION_ALLOWED", rights_status: rightsStatus },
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
          rule_id: "attribute_map.life_path.1.SYNTH",
          system_id: "numerology",
          feature_id: "life_path",
          element_key: "1",
          attribute_id: "LEAD",
          publication_permission: rulePublication,
          integration_permission: "allowed",
        },
      ],
      default_feature_permission: {
        publication_permission: "PRIVATE_ONLY",
        integration_permission: "prohibited",
      },
    };
  }
  const ruleIds = ["attribute_map.life_path.1.SYNTH"];
  const cr = {
    source_system_id: "numerology",
    source_feature_id: "life_path",
    value: 1,
    value_kind: "EXACT",
    calculation_status: "CONFIRMED",
  };
  const judge = (registry) => ({
    calc: evaluateAction({
      action: "publish_calculation",
      systemId: "numerology",
      featureId: "life_path",
      ruleIds,
      registry,
    }).allowed,
    interp: evaluateAction({
      action: "publish_interpretation",
      systemId: "numerology",
      featureId: "life_path",
      ruleIds,
      registry,
    }).allowed,
    integ: evaluateAction({
      action: "participate_integration",
      systemId: "numerology",
      featureId: "life_path",
      ruleIds,
      calculationResult: cr,
      registry,
    }).allowed,
  });

  const all = judge(syntheticRegistry({ rightsStatus: "VERIFIED", rulePublication: "INTEGRATION_ALLOWED" }));
  check(
    "状態表1: 全条件充足 → 計算公開・個別解釈・統合すべて許可",
    all.calc === true && all.interp === true && all.integ === true,
    JSON.stringify(all),
  );
  const noRights = judge(
    syntheticRegistry({ rightsStatus: "UNVERIFIED", rulePublication: "INTEGRATION_ALLOWED" }),
  );
  check(
    "状態表2: 規則の権利未確認・継承なし → 計算公開のみ許可、個別解釈・統合は拒否",
    noRights.calc === true && noRights.interp === false && noRights.integ === false,
    JSON.stringify(noRights),
  );
  const interpOnly = judge(
    syntheticRegistry({ rightsStatus: "VERIFIED", rulePublication: "INTERPRETATION_ALLOWED" }),
  );
  check(
    "状態表3: 規則の公開段階が解釈限定で権利条件充足 → 計算公開・個別解釈は許可、統合は拒否",
    interpOnly.calc === true && interpOnly.interp === true && interpOnly.integ === false,
    JSON.stringify(interpOnly),
  );
  // 配布（混入検査）も同じ条件で判定されること：権利未確認・継承なしの規則は配布不可。
  const regNoRights = structuredClone(canonical);
  regNoRights.interpretation_rules.find((r) => r.rule_id === TARGET_RULE).publication_permission =
    "INTERPRETATION_ALLOWED";
  check(
    "状態表の配布: 権利条件を満たさない規則は配布データ検査でも検出される",
    inspectDataPayload("catalog", catalog, regNoRights).some((f) => f.identifier === TARGET_RULE),
  );
}

/* ===== C. R464-2 必要規則集合の照合（単体） ===== */
{
  check(
    "R464-2 対照: 正本の登録簿×目録は必要規則集合と完全に一致する",
    validateRequiredRuleSet(canonical, catalog).ok === true &&
      inspectRequiredRuleSet(canonical, catalog).length === 0,
    JSON.stringify(validateRequiredRuleSet(canonical, catalog).problems).slice(0, 300),
  );

  // 負例F の前提: 登録簿から規則を削除（目録には残る）。
  const regMissing = structuredClone(canonical);
  regMissing.interpretation_rules = regMissing.interpretation_rules.filter(
    (r) => r.rule_id !== TARGET_RULE,
  );
  const vF = validateRequiredRuleSet(regMissing, catalog);
  check(
    "R464-2 負例F: 登録簿に欠落した必要規則を集合照合が検出する",
    vF.ok === false && vF.problems.some((p) => p.rule_id === TARGET_RULE),
    JSON.stringify(vF.problems).slice(0, 300),
  );

  // 負例G の前提: 規則目録から規則を削除（目録115件）。
  const catMissing = structuredClone(catalog);
  catMissing.rules = catMissing.rules.filter((r) => r.rule_id !== TARGET_RULE);
  catMissing.count = catMissing.rules.length;
  const vG = validateRequiredRuleSet(canonical, catMissing);
  check(
    "R464-2 負例G: 目録に欠落した必要規則を集合照合が検出する",
    catMissing.rules.length === 115 &&
      vG.ok === false &&
      vG.problems.some((p) => p.rule_id === TARGET_RULE),
    JSON.stringify(vG.problems).slice(0, 300),
  );

  // 重複も拒否する（件数一致ではなく対応の一致を見る）。
  const regDup = structuredClone(canonical);
  regDup.interpretation_rules.push(
    structuredClone(regDup.interpretation_rules.find((r) => r.rule_id === TARGET_RULE)),
  );
  check(
    "R464-2: 必要規則の重複登録を集合照合が検出する",
    validateRequiredRuleSet(regDup, catalog).problems.some((p) => p.rule_id === TARGET_RULE),
  );
  // 登録簿全体を116件に制限するものではない：無関係な追加規則は集合照合の対象外。
  const regExtra = structuredClone(canonical);
  regExtra.interpretation_rules.push({
    rule_id: "attribute_map.life_path.1.EXTRA",
    system_id: "numerology",
    feature_id: "life_path",
    element_key: "1",
    attribute_id: "EXTRA",
    publication_permission: "INTEGRATION_ALLOWED",
    integration_permission: "allowed",
  });
  check(
    "R464-2: 必要集合の照合は登録簿全体の件数を制限しない（追加規則は対象外）",
    validateRequiredRuleSet(regExtra, catalog).ok === true,
    JSON.stringify(validateRequiredRuleSet(regExtra, catalog).problems).slice(0, 300),
  );
}

/* ===== D. R464-2 負例F: 登録簿欠落でも配布検査とビルドが拒否する ===== */
{
  const regMissing = structuredClone(canonical);
  regMissing.interpretation_rules = regMissing.interpretation_rules.filter(
    (r) => r.rule_id !== TARGET_RULE,
  );
  check(
    "R464-2 負例F: 登録簿に無い規則が目録（配布データ）に残れば混入検査が検出する",
    inspectDataPayload("catalog", catalog, regMissing).some((f) => f.identifier === TARGET_RULE),
    JSON.stringify(inspectDataPayload("catalog", catalog, regMissing)).slice(0, 300),
  );
  const outF = computeMonpuBasic(g1Input, { registry: regMissing });
  const lpF = (outF.individual_results ?? []).find(
    (i) => i.calculation_result.source_feature_id === "life_path",
  );
  check(
    "R464-2 負例F: 実行時も基本式は不成立で個別解釈は許可されない",
    outF.ok === true &&
      outF.established === false &&
      lpF !== undefined &&
      lpF.present_interpretation === false,
  );

  // ビルド失敗（負例F の一時複製）: 登録簿からだけ規則を消した複製はビルドが失敗する。
  const tmp = mkdtempSync(path.join(tmpdir(), "nenmon-fix464-f-"));
  for (const dir of ["src", "data", "build"]) {
    cpSync(path.join(phase1Root, dir), path.join(tmp, dir), { recursive: true });
  }
  cpSync(path.join(phase1Root, "package.json"), path.join(tmp, "package.json"));
  mkdirSync(path.join(tmp, "records"), { recursive: true });
  const regFile = path.join(tmp, "data", "registry.json");
  const regData = JSON.parse(readFileSync(regFile, "utf8"));
  regData.interpretation_rules = regData.interpretation_rules.filter((r) => r.rule_id !== TARGET_RULE);
  writeFileSync(regFile, JSON.stringify(regData, null, 2) + "\n");
  const build = spawnSync(process.execPath, [path.join(tmp, "build", "build.mjs")], { encoding: "utf8" });
  const record = JSON.parse(readFileSync(path.join(tmp, "records", "build_contamination_check.json"), "utf8"));
  check(
    "R464-2 負例F: 登録簿欠落の複製のビルドは失敗する",
    build.status !== 0 &&
      record.ok === false &&
      record.findings.some((f) => f.identifier === TARGET_RULE),
    `status=${build.status} findings=${JSON.stringify(record.findings).slice(0, 300)}`,
  );
}

/* ===== E. R464-2 負例G: 目録欠落でもビルドが失敗し、実行時は例外でなく不成立 ===== */
{
  const tmp = mkdtempSync(path.join(tmpdir(), "nenmon-fix464-g-"));
  for (const dir of ["src", "data", "build"]) {
    cpSync(path.join(phase1Root, dir), path.join(tmp, dir), { recursive: true });
  }
  cpSync(path.join(phase1Root, "package.json"), path.join(tmp, "package.json"));
  mkdirSync(path.join(tmp, "records"), { recursive: true });
  const catFile = path.join(tmp, "data", "content", "interpretation_rules.json");
  const catData = JSON.parse(readFileSync(catFile, "utf8"));
  catData.rules = catData.rules.filter((r) => r.rule_id !== TARGET_RULE);
  catData.count = catData.rules.length;
  writeFileSync(catFile, JSON.stringify(catData, null, 2) + "\n");

  const build = spawnSync(process.execPath, [path.join(tmp, "build", "build.mjs")], { encoding: "utf8" });
  const record = JSON.parse(readFileSync(path.join(tmp, "records", "build_contamination_check.json"), "utf8"));
  check(
    "R464-2 負例G: 目録欠落の複製のビルドは失敗する",
    build.status !== 0 &&
      record.ok === false &&
      record.findings.some((f) => f.identifier === TARGET_RULE),
    `status=${build.status} findings=${JSON.stringify(record.findings).slice(0, 300)}`,
  );

  // 実行時: 例外ではなく方式Aの不成立となり、個別解釈も許可されない。
  const runner = path.join(tmp, "run_basic.mjs");
  writeFileSync(
    runner,
    `import { computeMonpuBasic } from "./src/monpu/basic.mjs";\n` +
      `const input = JSON.parse(process.argv[2]);\n` +
      `try {\n` +
      `  const out = computeMonpuBasic(input);\n` +
      `  const lp = (out.individual_results ?? []).find((i) => i.calculation_result.source_feature_id === "life_path");\n` +
      `  console.log(JSON.stringify({ threw: false, ok: out.ok, established: out.established, present_interpretation: lp ? lp.present_interpretation : null, reasons: (out.not_established_reasons ?? []).map((r) => r.reason_code) }));\n` +
      `} catch (e) {\n` +
      `  console.log(JSON.stringify({ threw: true, message: String(e && e.message) }));\n` +
      `}\n`,
  );
  const run = spawnSync(process.execPath, [runner, JSON.stringify(g1Input)], { encoding: "utf8" });
  let result = null;
  try {
    result = JSON.parse(run.stdout.trim().split("\n").pop());
  } catch {
    result = null;
  }
  check(
    "R464-2 負例G: 目録欠落でも実行時は例外にならず方式Aで不成立となる",
    result !== null && result.threw === false && result.ok === true && result.established === false,
    `stdout=${run.stdout} stderr=${run.stderr}`.slice(0, 400),
  );
  check(
    "R464-2 負例G: 欠落した規則の要素は個別解釈も許可されない",
    result !== null && result.present_interpretation === false,
    JSON.stringify(result),
  );
}

if (failures.length > 0) {
  console.error(`fix464: ${failures.length} 件の失敗`);
  for (const f of failures) console.error(` - ${f}`);
  process.exit(1);
}
console.log(`fix464: ${passed} 件すべて合格`);
