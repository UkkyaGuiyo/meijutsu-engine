// 第3段階 P1-09 の確認：言語層・日本語。
// - 基準7ケースで、生成した日本語本文が基準成果物の reading.txt と完全一致すること
// - 章題・段落・本文の文字数が基準成果物の result.json と一致すること
// - LocalizedReport が契約検証を通過し、言語リソースの版が記録されること
// - 未解決の参照を含む計画からは生成できないこと
// 不一致の場合は、最初の差分位置と前後の文脈を失敗情報として出す（黙って合わせない）。
import { readFileSync, readdirSync } from "node:fs";
import path from "node:path";
import { fileURLToPath } from "node:url";
import { validateLocalizedReport } from "../src/contracts/index.mjs";
import { computeMonpuBasic } from "../src/monpu/basic.mjs";
import { buildNarrativePlan } from "../src/narrative/index.mjs";
import { JA_RESOURCE_VERSIONS, generateJapaneseReport } from "../src/report/ja.mjs";

const here = path.dirname(fileURLToPath(import.meta.url));
const repoRoot = path.resolve(here, "..", "..");
const fixturesDir = path.join(repoRoot, "notes", "phase0-baseline", "fixtures");
const expectedDir = path.join(repoRoot, "notes", "phase0-baseline", "expected");

let passed = 0;
const failures = [];
function check(name, cond, detail = "") {
  if (cond) passed += 1;
  else failures.push(detail ? `${name} :: ${detail}` : name);
}
function eq(a, b) {
  return JSON.stringify(a) === JSON.stringify(b);
}
function firstDiff(a, b) {
  let i = 0;
  while (i < Math.min(a.length, b.length) && a[i] === b[i]) i += 1;
  const ctx = (s) => JSON.stringify(s.slice(Math.max(0, i - 30), i + 50));
  return `位置 ${i}: 生成=${ctx(a)} 基準=${ctx(b)}`;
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
  const expectedText = readFileSync(path.join(expectedDir, `${fx.case_id}.reading.txt`), "utf8");
  const tag = fx.case_id;
  const input = birthInputFor(fx);
  const out = computeMonpuBasic(input);
  const built = buildNarrativePlan(out, input);
  check(`${tag}: 前提（基本式の成立と文章計画）が揃う`, out.established === true && built.ok === true);
  if (!built.ok) continue;

  let report = null;
  let thrown = null;
  try {
    report = generateJapaneseReport(built.plan, out);
  } catch (e) {
    thrown = e;
  }
  check(`${tag}: 日本語の鑑定書が生成される`, report !== null, thrown ? String(thrown.message ?? thrown) : "");
  if (!report) continue;

  check(`${tag}: LocalizedReport が契約検証を通過`, validateLocalizedReport(report).ok);
  check(
    `${tag}: 本文全文が基準成果物と完全一致`,
    report.body === expectedText,
    report.body === expectedText ? "" : firstDiff(report.body, expectedText),
  );
  check(
    `${tag}: 章題と段落が基準と一致`,
    eq(
      report.chapters.map((c) => ({ title: c.title, paragraphs: c.paragraphs })),
      exp.chapters.map((c) => ({ title: c.title, paragraphs: c.paragraphs })),
    ),
  );
  check(`${tag}: 本文の文字数が基準と一致`, report.total_chars_body === exp.total_chars_body);
  check(
    `${tag}: 言語リソースの版が記録される`,
    report.resource_versions.text_resource_version === JA_RESOURCE_VERSIONS.text_resource_version &&
      report.resource_versions.template_version === JA_RESOURCE_VERSIONS.template_version &&
      report.language === "ja" &&
      report.plan_id === built.plan.plan_id,
  );
}

/* ===== 負例：未解決の参照を含む計画からは生成しない ===== */
{
  const fx = JSON.parse(readFileSync(path.join(fixturesDir, "G1.json"), "utf8"));
  const input = birthInputFor(fx);
  const out = computeMonpuBasic(input);
  const built = buildNarrativePlan(out, input);
  const broken = structuredClone(built.plan);
  broken.chapters[0].evidence_ids = ["numerology:life_path:attribute_map.life_path.1.LEAD:NOPE"];
  let message = "";
  try {
    generateJapaneseReport(broken, out);
  } catch (e) {
    message = String(e.message ?? e);
  }
  check("負例(未解決の証拠参照): 生成が拒否される", message.includes("未解決の証拠参照"));
}

if (failures.length > 0) {
  console.error(`stage3_report_ja: ${failures.length} 件の失敗`);
  for (const f of failures) console.error(` - ${f}`);
  process.exit(1);
}
console.log(`stage3_report_ja: ${passed} 件すべて合格`);
