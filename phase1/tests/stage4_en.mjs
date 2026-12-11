// 第4段階 P1-10 の確認：言語層・英語と用語辞書。
// - 用語辞書が日英対応を一元管理していること（20命術・35要素・16属性・8軸・10年齢区分）
// - 英語名称（U2-03）が所有者の決定（2026-12-11）により確定として明示されていること
// - 基準7ケースで英語の鑑定書が生成でき、契約検証を通過すること
// - 英語本文に日本語文字が混入しないこと、言語リソースの版が記録されること
import { readFileSync, readdirSync } from "node:fs";
import path from "node:path";
import { fileURLToPath } from "node:url";
import { validateLocalizedReport } from "../src/contracts/index.mjs";
import { computeMonpuBasic } from "../src/monpu/basic.mjs";
import { buildNarrativePlan } from "../src/narrative/index.mjs";
import { EN_RESOURCE_VERSIONS, generateEnglishReport } from "../src/report/en.mjs";
import { generateJapaneseReport } from "../src/report/ja.mjs";

const here = path.dirname(fileURLToPath(import.meta.url));
const phase1Root = path.resolve(here, "..");
const repoRoot = path.resolve(here, "..", "..");
const fixturesDir = path.join(repoRoot, "notes", "phase0-baseline", "fixtures");
const readJson = (p) => JSON.parse(readFileSync(p, "utf8"));
const en = readJson(path.join(phase1Root, "data", "resources", "en.json"));
const glossary = readJson(path.join(phase1Root, "data", "resources", "glossary.json"));
const registry = readJson(path.join(phase1Root, "data", "registry.json"));

let passed = 0;
const failures = [];
function check(name, cond, detail = "") {
  if (cond) passed += 1;
  else failures.push(detail ? `${name} :: ${detail}` : name);
}
const JAPANESE_RE = /[\u3040-\u30ff\u3400-\u9fff]/;

/* ===== 用語辞書 ===== */
check("用語辞書：命術20件", glossary.systems.length === 20);
check("用語辞書：要素35件", glossary.elements.length === 35);
check("用語辞書：属性16件・軸8件・年齢区分10件", glossary.attributes.length === 16 && glossary.axes.length === 8 && glossary.age_stages.length === 10);
check(
  "用語辞書：全エントリに日英が揃う",
  [...glossary.systems, ...glossary.elements, ...glossary.attributes, ...glossary.age_stages].every((e) => e.ja && e.en),
);
check(
  "用語辞書：意味領域は Phase 1 では未確定のまま保持される（ID を捏造しない）",
  glossary.semantic_domains.status === "RESERVED_NOT_ACTIVE_IN_PHASE_1" && glossary.semantic_domains.ids.length === 0,
);

/* ===== 英語名称（U2-03）は所有者の決定により確定として明示される ===== */
{
  const monpuReg = registry.systems.find((s) => s.system_id === "monpu");
  const monpuGloss = glossary.systems.find((s) => s.system_id === "monpu");
  check(
    "紋譜命術の英語名称は確定として明示される",
    monpuReg.name_en_status === "confirmed" && monpuGloss.en_status === "confirmed" && en.meta.human_review_status === "PENDING_HUMAN_REVIEW",
  );
}

/* ===== 基準7ケースの英語生成 ===== */
function birthInputFor(fx) {
  return {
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
}
const fixtureFiles = readdirSync(fixturesDir).filter((f) => f.endsWith(".json")).sort();
for (const f of fixtureFiles) {
  const fx = JSON.parse(readFileSync(path.join(fixturesDir, f), "utf8"));
  const tag = fx.case_id;
  const input = birthInputFor(fx);
  const out = computeMonpuBasic(input);
  const built = buildNarrativePlan(out, input);
  check(`${tag}: 前提が揃う`, out.ok === true && out.established === true && built.ok === true);
  if (!built.ok) continue;
  const enReport = generateEnglishReport(built.plan, out);
  const jaReport = generateJapaneseReport(built.plan, out);
  check(`${tag}: 英語の鑑定書が契約検証を通過`, validateLocalizedReport(enReport).ok);
  check(`${tag}: 言語と版が記録される`, enReport.language === "en" && enReport.resource_versions.text_resource_version === EN_RESOURCE_VERSIONS.text_resource_version);
  check(`${tag}: 日英で同じ pair_id`, enReport.pair_id === jaReport.pair_id);
  check(`${tag}: 英語本文に日本語文字が混入しない`, !JAPANESE_RE.test(enReport.body));
}

if (failures.length > 0) {
  console.error(`stage4_en: ${failures.length} 件の失敗`);
  for (const f of failures) console.error(` - ${f}`);
  process.exit(1);
}
console.log(`stage4_en: ${passed} 件すべて合格`);
