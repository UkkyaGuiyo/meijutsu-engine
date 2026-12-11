// P1-12 回帰試験（正式版）：基準ゴールデンケース7件との全項目照合。
// 照合範囲：
// - 計算結果（7要素：ライフパスの還元過程・太陽黄経・太陽サイン・日柱・日干・月支・十二運）
// - 要素と属性写像（elements）
// - 統合結果（属性集計・並び順・核・第2位・強化・競合と解決文・悩みの選定・年齢文脈）
// - 根拠追跡（採用根拠 ID・依存関係の解決・集計全属性への根拠の存在）
// - 日本語本文（reading.txt 全文・章題と段落・文字数）
// 基準成果物は notes/phase0-baseline/ を読み取り参照のみで使う。
import { readFileSync, readdirSync } from "node:fs";
import path from "node:path";
import { fileURLToPath } from "node:url";
import { loadContentData } from "../src/data_sources.mjs";
import { computeMonpuBasic } from "../src/monpu/basic.mjs";
import { buildNarrativePlan } from "../src/narrative/index.mjs";
import { generateJapaneseReport } from "../src/report/ja.mjs";

const here = path.dirname(fileURLToPath(import.meta.url));
const repoRoot = path.resolve(here, "..", "..");
const fixturesDir = path.join(repoRoot, "notes", "phase0-baseline", "fixtures");
const expectedDir = path.join(repoRoot, "notes", "phase0-baseline", "expected");
const content = loadContentData();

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

const fixtureFiles = readdirSync(fixturesDir).filter((f) => f.endsWith(".json")).sort();
const expectedFiles = readdirSync(expectedDir).sort();
check("基準成果物は7ケース・期待出力14ファイルである", fixtureFiles.length === 7 && expectedFiles.length === 14);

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

for (const f of fixtureFiles) {
  const fx = JSON.parse(readFileSync(path.join(fixturesDir, f), "utf8"));
  const exp = JSON.parse(readFileSync(path.join(expectedDir, `${fx.case_id}.result.json`), "utf8"));
  const expectedText = readFileSync(path.join(expectedDir, `${fx.case_id}.reading.txt`), "utf8");
  const tag = fx.case_id;
  const input = birthInputFor(fx);
  const out = computeMonpuBasic(input);
  check(`${tag}: 基本式が成立する`, out.ok === true && out.established === true);
  if (!out.ok || !out.established) continue;
  const ir = out.integration_result;
  const byFeature = new Map(out.calculation_results.map((cr) => [cr.source_feature_id, cr]));

  // 計算結果（7要素）
  const lp = byFeature.get("life_path");
  check(
    `${tag}: ライフパス（結果・合計・還元過程）が基準と一致`,
    lp.value === exp.life_path.result &&
      lp.trace.total === exp.life_path.total &&
      eq(lp.trace.month_steps, exp.life_path.steps.month) &&
      eq(lp.trace.day_steps, exp.life_path.steps.day) &&
      eq(lp.trace.year_steps, exp.life_path.steps.year) &&
      eq(lp.trace.final_steps, exp.life_path.steps.final),
  );
  const lon = byFeature.get("sun_longitude");
  check(`${tag}: 太陽黄経が基準と完全一致`, lon.value === exp.solar_longitude_deg);
  check(`${tag}: 太陽サインが基準と一致`, byFeature.get("sun_sign").value === exp.sun_sign.key);
  check(
    `${tag}: 日柱・日干が基準と一致`,
    byFeature.get("day_pillar").value === exp.day_pillar && byFeature.get("day_stem").value === exp.day_stem,
  );
  check(`${tag}: 月支が基準と一致`, byFeature.get("month_branch").value === exp.month_branch);
  check(`${tag}: 十二運が基準と一致`, byFeature.get("twelve_stage").value === exp.twelve_stage.key);

  // 要素と属性写像
  const elements = ["life_path", "sun_sign", "twelve_stage"].map((featureId) => {
    const cr = byFeature.get(featureId);
    const key = featureId === "life_path" ? String(cr.value) : cr.value;
    return { role: featureId, key, attributes: content.element_texts[featureId][key].attributes };
  });
  check(`${tag}: 要素と属性写像が基準と一致`, eq(elements, exp.elements));

  // 統合結果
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
  check(`${tag}: 属性の並び順が基準と一致`, eq(ir.attribute_tallies.map((t) => t.attribute_id), exp.sorted_attributes));
  check(`${tag}: 核・第2位が基準と一致`, ir.core_attribute_id === exp.core && out.detail.second_attribute_id === exp.second);
  check(`${tag}: 強化属性が基準と一致`, eq(ir.reinforced_attribute_ids, exp.reinforced));
  check(
    `${tag}: 競合（軸・両極・解決類型）が基準と一致`,
    ir.conflicts.length === exp.conflicts.length &&
      ir.conflicts.every((c, i) => {
        const e = exp.conflicts[i];
        return c.axis_code === e.axis_code && eq(c.attribute_ids, [e.a, e.b]) && c.resolution_type === e.resolution_type;
      }),
  );
  check(
    `${tag}: 競合の解決文と章への収録が基準と一致`,
    out.detail.conflicts.every((c, i) => {
      const e = exp.conflicts[i];
      return (
        c.resolution_sentence === e.resolution_text &&
        c.attempted_in_chapter1 === e.attempted_in_chapter1 &&
        c.included_in_chapter1 === e.included_in_chapter1
      );
    }),
  );
  check(
    `${tag}: 悩みの選定が基準と一致`,
    out.detail.concern.code === exp.concern.code &&
      out.detail.concern.mode === exp.concern.mode &&
      out.detail.concern.is_conflict_driven === exp.concern.is_conflict_driven,
  );
  check(
    `${tag}: 年齢文脈が基準と一致`,
    ir.derived_context.age_years === exp.age && ir.derived_context.age_stage_id === exp.age_stage.id,
  );

  // 根拠追跡
  check(`${tag}: 採用根拠 ID が根拠一覧と一致`, eq(ir.adopted_evidence_ids, out.evidences.map((e) => e.evidence_id)));
  const calcKeys = new Set(out.calculation_results.map((cr) => `${cr.source_system_id}:${cr.source_feature_id}`));
  check(
    `${tag}: 根拠の依存関係が計算結果へ解決する`,
    out.evidences.every((ev) => ev.dependency_ids.every((d) => calcKeys.has(d.id))),
  );
  check(
    `${tag}: 集計の全属性に根拠がある`,
    ir.attribute_tallies.every((t) => out.evidences.some((ev) => ev.semantic_attribute_id === t.attribute_id)),
  );

  // 日本語本文
  const built = buildNarrativePlan(out, input);
  check(`${tag}: 文章計画が生成できる`, built.ok === true);
  if (!built.ok) continue;
  const report = generateJapaneseReport(built.plan, out);
  check(
    `${tag}: 日本語本文が基準と完全一致`,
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
}

if (failures.length > 0) {
  console.error(`regression: ${failures.length} 件の失敗`);
  for (const f of failures) console.error(` - ${f}`);
  process.exit(1);
}
console.log(`regression: ${passed} 件すべて合格（ゴールデンケース7件の全項目照合）`);
