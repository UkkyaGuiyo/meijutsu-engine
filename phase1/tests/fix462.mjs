// EVP-462 監査指摘（R462-1〜R462-3）への修正の検証。
// - R462-1: 明示的な許可指定は実効許可を狭めることだけができること（上書きで広げない）。
//   紋譜命術自身の許可を含む成立条件 Pmonpu が成立判定と提示判定の双方に適用され、
//   計算経路と文章計画が同じ登録簿を用いること。基本式が実際に使用する規則集合と
//   許可検査の対象集合が一致し、使用規則が登録簿に欠落していれば拒否すること。
// - R462-2: 属性写像規則の継承範囲が、凍結正本から確認済みの116件とコード規則11件に
//   固定され、新規登録や内容の改変では継承を得ないこと。公開段階表が配布データにも
//   適用され、CALCULATION_ONLY の命術の解釈データを含むビルドが失敗すること。
// - R462-3: 確定した正式名称（紋譜命術／Monpu）と文案（案1）が登録簿・用語辞書・
//   画面へ反映され、日本語本文の完全一致に影響しないこと。
import { spawnSync } from "node:child_process";
import { cpSync, mkdirSync, mkdtempSync, readFileSync, writeFileSync } from "node:fs";
import { tmpdir } from "node:os";
import path from "node:path";
import { fileURLToPath } from "node:url";
import { computeCalculationResults } from "../src/calc/index.mjs";
import { computeMonpuBasic } from "../src/monpu/basic.mjs";
import { buildNarrativePlan } from "../src/narrative/index.mjs";
import {
  INHERITED_ATTRIBUTE_MAP_RULES,
  attributeMapRuleContent,
  evaluateAction,
  indexRegistry,
  isInheritedRule,
  loadRegistry,
} from "../src/permission/index.mjs";
import { inspectDataPayload } from "../src/permission/contamination.mjs";
import { generateJapaneseReport } from "../src/report/ja.mjs";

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

const g1Fixture = readJson(path.join(repoRoot, "notes", "phase0-baseline", "fixtures", "G1.json"));
function birthInput(birth, overrides = {}) {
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
    ...overrides,
  };
}
const g1Input = birthInput(g1Fixture.birth);
const g1Results = computeCalculationResults(g1Fixture.birth);
const canonical = loadRegistry();

function registryWithCap(systemId, cap) {
  const reg = structuredClone(canonical);
  reg.systems.find((s) => s.system_id === systemId).publication_cap = cap;
  return reg;
}

/* ===== A. R462-1 許可制御の実行経路の一貫性 ===== */
{
  // 彼女の負例1: 公開上限 PRIVATE_ONLY の西洋占星術に太陽の明示許可 true を与えると
  // 基本式が成立した（修正前は明示許可が実効許可を置き換えていた）。
  const regPrivate = registryWithCap("western", "PRIVATE_ONLY");
  const overridden = computeMonpuBasic(g1Input, {
    registry: regPrivate,
    featurePermissions: { life_path: true, sun_sign: true, twelve_stage: true },
  });
  check(
    "R462-1 明示許可は実効許可を広げない（上限 PRIVATE_ONLY＋明示 true でも不成立）",
    overridden.ok === true &&
      overridden.established === false &&
      overridden.not_established_reasons.some(
        (r) => r.feature_id === "sun_sign" && r.reason_code === "permission_denied",
      ),
  );

  // 真理表（実効許可 true の正本登録簿）: 指定なし→許可、true→許可、false→拒否、
  // 指定あり・対象キーなし→拒否。
  check(
    "R462-1 実効許可 true＋指定なし→成立",
    computeMonpuBasic(g1Input).established === true,
  );
  check(
    "R462-1 実効許可 true＋全て true→成立",
    computeMonpuBasic(g1Input, {
      featurePermissions: { life_path: true, sun_sign: true, twelve_stage: true },
    }).established === true,
  );
  check(
    "R462-1 実効許可 true＋一部 false→不成立",
    computeMonpuBasic(g1Input, {
      featurePermissions: { life_path: true, sun_sign: false, twelve_stage: true },
    }).established === false,
  );
  check(
    "R462-1 実効許可 true＋指定あり・対象キーなし→不成立（fail-closed）",
    computeMonpuBasic(g1Input, {
      featurePermissions: { life_path: true, sun_sign: true },
    }).established === false,
  );
  // 実効許可 false＋指定なし→拒否は fix461 で確認済み。ここでは false＋true→拒否を
  // 上の負例で確認した。

  // 彼女の負例2: 紋譜命術自身の上限を PRIVATE_ONLY にした登録簿でも基本式が成立し
  // 文章計画が生成された（修正前は Pmonpu の Pself が成立判定に無かった）。
  const regMonpuPrivate = registryWithCap("monpu", "PRIVATE_ONLY");
  const selfDenied = computeMonpuBasic(g1Input, { registry: regMonpuPrivate });
  check(
    "R462-1 紋譜命術自身の上限が PRIVATE_ONLY なら基本式は不成立（Pself）",
    selfDenied.ok === true &&
      selfDenied.established === false &&
      selfDenied.not_established_reasons.some(
        (r) => r.reason_code === "effective_level_not_integration_allowed",
      ),
    JSON.stringify(selfDenied.not_established_reasons),
  );

  // 提示判定も同じ登録簿を用いる: 正本で成立した結果に、紋譜命術の上限を下げた
  // 登録簿を結び付けると、文章計画は生成されない（既定の登録簿への迂回をしない）。
  const established = computeMonpuBasic(g1Input);
  check("R462-1 前提: 正本の登録簿では成立し文章計画が生成できる", established.established === true && buildNarrativePlan(established, g1Input).ok === true);
  const rebound = { ...established, registry: regMonpuPrivate };
  const planDenied = buildNarrativePlan(rebound, g1Input);
  check(
    "R462-1 文章計画は基本式と同じ登録簿で提示許可を判定する（Pmonpu）",
    planDenied.ok === false && planDenied.errors.some((e) => e.code === "permission_denied"),
    JSON.stringify(planDenied).slice(0, 300),
  );

  // 彼女の負例3: 使用規則 attribute_map.* を登録簿から削除しても基本式が成立した
  // （修正前は使用規則集合と検査対象集合が一致していなかった）。
  const lifePathValue = g1Results.find((cr) => cr.source_feature_id === "life_path").value;
  const catalog = readJson(path.join(phase1Root, "data", "content", "interpretation_rules.json"));
  const usedRule = catalog.rules.find(
    (r) => r.source_feature_id === "life_path" && r.element_key === String(lifePathValue),
  );
  const regMissing = structuredClone(canonical);
  regMissing.interpretation_rules = regMissing.interpretation_rules.filter(
    (r) => r.rule_id !== usedRule.rule_id,
  );
  const missingOut = computeMonpuBasic(g1Input, { registry: regMissing });
  check(
    `R462-1 使用規則（${usedRule.rule_id}）が登録簿に欠落していれば不成立`,
    missingOut.ok === true &&
      missingOut.established === false &&
      missingOut.not_established_reasons.some((r) => r.reason_code === "rule_not_registered"),
    JSON.stringify(missingOut.not_established_reasons),
  );
}

/* ===== B. R462-2 継承の固定と混入検査の段階適用 ===== */
{
  const index = indexRegistry(canonical);
  check(
    "R462-2 継承一覧は属性写像規則116件を固定する",
    INHERITED_ATTRIBUTE_MAP_RULES.length === 116,
  );
  check(
    "R462-2 継承一覧の内容は正本登録簿の規則レコードと全件一致する",
    INHERITED_ATTRIBUTE_MAP_RULES.every((entry) => {
      const rec = index.rules.get(entry.rule_id);
      return rec !== undefined && attributeMapRuleContent(rec) === entry.content;
    }),
  );
  check(
    "R462-2 正本の属性写像規則は継承の対象である",
    isInheritedRule("attribute_map.life_path.1.LEAD", index) === true,
  );

  // 彼女の負例1: 新規 ID attribute_map.life_path.1.NEW を登録簿へ追加しても、
  // 凍結した継承一覧に無いため継承を得ない。
  const regNew = structuredClone(canonical);
  regNew.interpretation_rules.push({
    rule_id: "attribute_map.life_path.1.NEW",
    system_id: "numerology",
    feature_id: "life_path",
    element_key: "1",
    attribute_id: "LEAD",
    publication_permission: "INTEGRATION_ALLOWED",
    integration_permission: "allowed",
  });
  const newIndex = indexRegistry(regNew);
  check(
    "R462-2 新規登録した属性写像規則は自動的には継承を得ない",
    isInheritedRule("attribute_map.life_path.1.NEW", newIndex) === false,
  );
  const evNew = evaluateAction({
    action: "participate_integration",
    systemId: "monpu",
    ruleIds: ["attribute_map.life_path.1.NEW"],
    registry: regNew,
  });
  check(
    "R462-2 継承を得ない新規規則は権利条件で拒否される",
    evNew.allowed === false && evNew.reason_codes.includes("rights_unverified"),
  );

  // 内容の対応: 同じ規則 ID でも登録簿側の内容が一覧と異なれば継承を得ない。
  const regMutated = structuredClone(canonical);
  regMutated.interpretation_rules.find(
    (r) => r.rule_id === "attribute_map.life_path.1.LEAD",
  ).attribute_id = "COOP";
  check(
    "R462-2 内容が一覧と異なる規則は継承を得ない",
    isInheritedRule("attribute_map.life_path.1.LEAD", indexRegistry(regMutated)) === false,
  );

  // 彼女の負例2: western の上限を CALCULATION_ONLY に変えると、英語の太陽サイン
  // 解釈文が dist に残存した（修正前は段階表が配布データに適用されていなかった）。
  const regCalcOnly = registryWithCap("western", "CALCULATION_ONLY");
  const enContent = readJson(path.join(phase1Root, "data", "resources", "en.json")).content;
  const enFindings = inspectDataPayload("data/resources/en.json (content)", enContent, regCalcOnly);
  check(
    "R462-2 CALCULATION_ONLY の命術の解釈データ（英語の要素テキスト）を検出する",
    enFindings.some((f) => f.identifier === "sun_sign"),
    JSON.stringify(enFindings).slice(0, 300),
  );
  const contentData = readJson(path.join(phase1Root, "data", "content", "content_data.json"));
  const jaFindings = inspectDataPayload("data/content/content_data.json", contentData, regCalcOnly);
  check(
    "R462-2 CALCULATION_ONLY の命術の解釈データ（正本コンテンツ）を検出する",
    jaFindings.some((f) => f.identifier === "sun_sign"),
    JSON.stringify(jaFindings).slice(0, 300),
  );
  check(
    "R462-2 正本の登録簿では英語資源・正本コンテンツとも検出ゼロ",
    inspectDataPayload("en", enContent, canonical).length === 0 &&
      inspectDataPayload("content", contentData, canonical).length === 0,
  );

  // ビルド全体の失敗: 上限を CALCULATION_ONLY に変えた一時複製ではビルドが失敗する。
  const tmp = mkdtempSync(path.join(tmpdir(), "nenmon-fix462-"));
  for (const dir of ["src", "data", "build"]) {
    cpSync(path.join(phase1Root, dir), path.join(tmp, dir), { recursive: true });
  }
  cpSync(path.join(phase1Root, "package.json"), path.join(tmp, "package.json"));
  mkdirSync(path.join(tmp, "records"), { recursive: true });
  const regFile = path.join(tmp, "data", "registry.json");
  const regData = JSON.parse(readFileSync(regFile, "utf8"));
  regData.systems.find((s) => s.system_id === "western").publication_cap = "CALCULATION_ONLY";
  writeFileSync(regFile, JSON.stringify(regData, null, 2) + "\n");
  const build = spawnSync(process.execPath, [path.join(tmp, "build", "build.mjs")], { encoding: "utf8" });
  const record = JSON.parse(readFileSync(path.join(tmp, "records", "build_contamination_check.json"), "utf8"));
  check(
    "R462-2 CALCULATION_ONLY の解釈データを含む複製のビルドは混入を検出して失敗する",
    build.status !== 0 && record.ok === false && record.findings.some((f) => f.identifier === "sun_sign"),
    `status=${build.status} findings=${JSON.stringify(record.findings).slice(0, 300)}`,
  );
}

/* ===== C. R462-3 確定した名称・文案の実装反映 ===== */
{
  const registry = readJson(path.join(phase1Root, "data", "registry.json"));
  const glossary = readJson(path.join(phase1Root, "data", "resources", "glossary.json"));
  const monpuReg = registry.systems.find((s) => s.system_id === "monpu");
  const monpuGloss = glossary.systems.find((s) => s.system_id === "monpu");
  check(
    "R462-3 登録簿の名称状態が日英とも確定になる",
    monpuReg.name_ja === "紋譜命術" &&
      monpuReg.name_ja_status === "confirmed" &&
      monpuReg.name_en === "Monpu" &&
      monpuReg.name_en_status === "confirmed",
  );
  check(
    "R462-3 用語辞書の Monpu の状態が確定になる",
    monpuGloss.en === "Monpu" && monpuGloss.en_status === "confirmed",
  );

  const build = spawnSync(process.execPath, [path.join(phase1Root, "build", "build.mjs")], { encoding: "utf8" });
  check("R462-3 ビルドが成功する", build.status === 0, (build.stderr || "").slice(0, 400));
  const jaHtml = readFileSync(path.join(phase1Root, "dist", "index.html"), "utf8");
  const enHtml = readFileSync(path.join(phase1Root, "dist", "en", "index.html"), "utf8");
  check(
    "R462-3 日本語ページに決定文案が反映され、仮称表記が残らない",
    jaHtml.includes("ひとつの誕生日。複数の命術。ひとつの紋譜。") &&
      jaHtml.includes("生年月日から異なる命術の解釈を重ね、その根拠を残したまま、一つの人物像へ編み上げます。") &&
      !jaHtml.includes("（仮称）"),
  );
  check(
    "R462-3 英語ページに決定文案が反映され、仮称表記が残らない",
    enHtml.includes("One birthday. Many traditions. One portrait.") && !enHtml.includes("provisional"),
  );

  // 日本語本文の完全一致への影響確認: 名称・文案は画面（UI 資源）の範囲であり、
  // 鑑定書本文（言語層）には含まれないため、基準本文とバイト単位で一致する。
  const out = computeMonpuBasic(g1Input);
  const built = buildNarrativePlan(out, g1Input);
  const ja = generateJapaneseReport(built.plan, out);
  const expected = readFileSync(
    path.join(repoRoot, "notes", "phase0-baseline", "expected", "G1.reading.txt"),
    "utf8",
  );
  check("R462-3 日本語本文は基準と完全一致を維持する", built.ok === true && ja.body === expected);
}

if (failures.length > 0) {
  console.error(`fix462: ${failures.length} 件の失敗`);
  for (const f of failures) console.error(` - ${f}`);
  process.exit(1);
}
console.log(`fix462: ${passed} 件すべて合格`);
