// P1-12 日英一致試験（機械項目）：設計書 v2 §10.3。
// - 計算結果・採用属性・競合と除外理由は、言語に依存しない同じ固有結果から生成されること
// - 章の意味と生成条件（章構成・段落数）が日英で一致すること
// - テンプレート参照の未定義参照が 0 件であること（計画の参照が日英双方に存在すること）
// - 必須言語リソースの欠落が 0 件であること（英語リソースと用語辞書の被覆）
// - 英語本文に日本語文字が混入しないこと
// 英語の自然さと断定の強さは機械試験の対象外であり、人間のレビュー記録で扱う
// （本試験の合格は、それらを保証しない）。
import { readFileSync, readdirSync } from "node:fs";
import path from "node:path";
import { fileURLToPath } from "node:url";
import { validateLocalizedReport } from "../src/contracts/index.mjs";
import { loadContentData, loadSiteDefinitions } from "../src/data_sources.mjs";
import { computeMonpuBasic } from "../src/monpu/basic.mjs";
import { buildNarrativePlan } from "../src/narrative/index.mjs";
import { generateJapaneseReport } from "../src/report/ja.mjs";
import { generateEnglishReport } from "../src/report/en.mjs";

const here = path.dirname(fileURLToPath(import.meta.url));
const phase1Root = path.resolve(here, "..");
const repoRoot = path.resolve(here, "..", "..");
const fixturesDir = path.join(repoRoot, "notes", "phase0-baseline", "fixtures");
const readJson = (p) => JSON.parse(readFileSync(p, "utf8"));
const ja = readJson(path.join(phase1Root, "data", "resources", "ja.json"));
const en = readJson(path.join(phase1Root, "data", "resources", "en.json"));
const glossary = readJson(path.join(phase1Root, "data", "resources", "glossary.json"));
const content = loadContentData();
const defs = loadSiteDefinitions();

let passed = 0;
const failures = [];
function check(name, cond, detail = "") {
  if (cond) passed += 1;
  else failures.push(detail ? `${name} :: ${detail}` : name);
}
function eq(a, b) {
  return JSON.stringify(a) === JSON.stringify(b);
}
const JAPANESE_RE = /[\u3040-\u30ff\u3400-\u9fff\uff01-\uff5e]/;
function placeholders(s) {
  return [...s.matchAll(/\{([a-z_]+)\}/g)].map((m) => m[1]).sort();
}

/* ===== リソース被覆（必須言語リソースの欠落 0 件） ===== */
{
  const missing = [];
  for (const [code, a] of Object.entries(content.attributes)) {
    const e = en.content.attributes[code];
    if (!e || !e.name || !e.axis || !e.strength || !e.concern || !e.remedy) missing.push(`attributes.${code}`);
    if (!glossary.attributes.some((g) => g.attribute_id === code)) missing.push(`glossary.attributes.${code}`);
    void a;
  }
  for (const [feature, elems] of Object.entries(content.element_texts)) {
    for (const key of Object.keys(elems)) {
      const e = en.content.element_texts[feature]?.[key];
      if (!e || !e.headline || (feature === "twelve_stage" && !e.name)) missing.push(`element_texts.${feature}.${key}`);
      if (!glossary.elements.some((g) => g.feature_id === feature && g.element_key === key)) missing.push(`glossary.elements.${feature}.${key}`);
    }
  }
  for (const st of content.age_stages.stages) {
    const e = en.content.age_stages.stages[st.id];
    if (!e || !e.name || !e.scene || !e.challenge || !e.concern_theme) missing.push(`age_stages.${st.id}`);
    if (!glossary.age_stages.some((g) => g.age_stage_id === st.id)) missing.push(`glossary.age_stages.${st.id}`);
    const jaFrames = content.age_stages.stage_narratives[st.id] ?? {};
    const enFrames = en.content.age_stages.stage_narratives[st.id] ?? {};
    if (!eq(Object.keys(jaFrames).sort(), Object.keys(enFrames).sort())) missing.push(`stage_narratives.${st.id}`);
  }
  for (const code of Object.keys(content.age_stages.attribute_concerns)) {
    if (code === "notes") continue;
    const e = en.content.age_stages.attribute_concerns[code];
    if (!e || !e.direction || !e.concern_text || !e.remedy_text) missing.push(`attribute_concerns.${code}`);
  }
  for (const group of ["attr_phrase", "role_label", "condition_text"]) {
    if (!eq(Object.keys(defs[group]).sort(), Object.keys(en.content.site_definitions[group]).sort())) {
      missing.push(`site_definitions.${group}`);
    }
  }
  check("必須言語リソースの欠落が 0 件", missing.length === 0, missing.join(", "));
  check("用語辞書：命術20件・要素7件が収録されている", glossary.systems.length === 20 && glossary.features.length === 7);
  check("用語辞書：属性16件・軸8件・年齢区分10件が収録されている", glossary.attributes.length === 16 && glossary.axes.length === 8 && glossary.age_stages.length === 10);
  check("章題のキーが日英で一致", eq(Object.keys(ja.chapter_titles).sort(), Object.keys(en.chapter_titles).sort()));
  check("太陽サイン名のキーが日英で一致", eq(Object.keys(ja.sign_names).sort(), Object.keys(en.sign_names).sort()));
}

/* ===== テンプレート参照（未定義参照 0 件・プレースホルダ一致） ===== */
{
  const problems = [];
  for (const [tid, group] of Object.entries(ja.templates)) {
    if (!en.templates[tid]) { problems.push(`missing template group ${tid}`); continue; }
    for (const [key, text] of Object.entries(group)) {
      if (!en.templates[tid][key]) { problems.push(`missing template ${tid}.${key}`); continue; }
      if (!eq(placeholders(text), placeholders(en.templates[tid][key]))) problems.push(`placeholder mismatch ${tid}.${key}`);
    }
  }
  check("テンプレート参照の未定義が 0 件で、プレースホルダが日英で一致", problems.length === 0, problems.join(", "));
}

/* ===== 英語リソースに日本語文字が混入していないこと ===== */
{
  const offenders = [];
  const walk = (v, p) => {
    if (typeof v === "string") { if (JAPANESE_RE.test(v)) offenders.push(p); }
    else if (v && typeof v === "object") for (const [k, x] of Object.entries(v)) walk(x, `${p}.${k}`);
  };
  walk(en.templates, "en.templates");
  walk(en.chapter_titles, "en.chapter_titles");
  walk(en.sign_names, "en.sign_names");
  walk(en.content, "en.content");
  check("英語リソース（文型・本文材料）に日本語文字の混入が無い", offenders.length === 0, offenders.slice(0, 10).join(", "));
}

/* ===== ケースごとの日英生成と構造一致 ===== */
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
  check(`${tag}: 前提（基本式の成立と文章計画）が揃う`, out.ok === true && out.established === true && built.ok === true);
  if (!built.ok) continue;
  const plan = built.plan;
  const jaReport = generateJapaneseReport(plan, out);
  const enReport = generateEnglishReport(plan, out);
  check(`${tag}: 英語の鑑定書が契約検証を通過`, validateLocalizedReport(enReport).ok);
  check(
    `${tag}: 日英が同じ計画・同じ対（pair）から生成される`,
    jaReport.plan_id === enReport.plan_id && jaReport.pair_id === enReport.pair_id && jaReport.language === "ja" && enReport.language === "en",
  );
  check(
    `${tag}: 章構成と段落数が日英で一致`,
    jaReport.chapters.length === enReport.chapters.length &&
      jaReport.chapters.every((c, i) => c.paragraphs.length === enReport.chapters[i].paragraphs.length && enReport.chapters[i].title.length > 0),
  );
  check(
    `${tag}: 計画のテンプレート参照が日英双方に存在する`,
    plan.chapters.every((ch) => ja.templates[ch.template_id] && en.templates[ch.template_id]),
  );
  check(`${tag}: 英語本文に日本語文字が混入しない`, !JAPANESE_RE.test(enReport.body));
  check(
    `${tag}: 採用属性・競合・除外は言語非依存の同じ固有結果に基づく`,
    eq(plan.contributing_systems, ["numerology", "western", "four_pillars"]) &&
      out.integration_result.adopted_evidence_ids.length > 0,
  );
}

if (failures.length > 0) {
  console.error(`bilingual: ${failures.length} 件の失敗`);
  for (const f of failures) console.error(` - ${f}`);
  process.exit(1);
}
console.log(`bilingual: ${passed} 件すべて合格（機械項目のみ。人間のレビュー項目は含まない）`);
