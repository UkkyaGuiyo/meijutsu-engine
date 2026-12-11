// P1-11 結果画面（検証環境）のブラウザ用エントリ。
// このファイルは build/build.mjs が dist/assets/app.mjs へ複製して使う。
// そのため import の相対パスは dist/assets/ を起点とした配置で書かれている
// （./src/... は複製された実装モジュール、./data.mjs はビルド生成データ）。
// 計算はブラウザ内で完結し、出生情報は URL・外部ログへ送られない。
import { computeMonpuBasic } from "./src/monpu/basic.mjs";
import { buildNarrativePlan } from "./src/narrative/index.mjs";
import { generateJapaneseReport } from "./src/report/ja.mjs";
import { generateEnglishReport } from "./src/report/en.mjs";
import { UI_TEXT, GLOSSARY, CONTENT_DATA, EN_RESOURCES, JA_RESOURCES } from "./data.mjs";

const lang = document.documentElement.lang === "en" ? "en" : "ja";
const T = UI_TEXT[lang];
const L = T.labels;

function el(tag, text, cls) {
  const node = document.createElement(tag);
  if (text !== undefined && text !== null) node.textContent = String(text);
  if (cls) node.className = cls;
  return node;
}

function glossaryEntry(list, key, value) {
  return GLOSSARY[list].find((e) => e[key] === value) ?? null;
}
function termName(entry) {
  return entry ? (lang === "ja" ? entry.ja : entry.en) : "";
}
function attributeName(code) {
  const a = glossaryEntry("attributes", "attribute_id", code);
  return a ? (lang === "ja" ? a.ja : a.en) : code;
}
function featureLabel(featureId) {
  const f = glossaryEntry("features", "feature_id", featureId);
  return f ? (lang === "ja" ? f.ja : f.en) : featureId;
}
function systemName(systemId) {
  const s = glossaryEntry("systems", "system_id", systemId);
  return s ? (lang === "ja" ? s.ja : s.en) : systemId;
}
function statusLabel(kind, value) {
  const t = GLOSSARY.calculation_terms?.[kind]?.[value];
  return t ? (lang === "ja" ? t.ja : t.en) : String(value);
}
function valueDisplay(cr) {
  if (cr.value === null || cr.value === undefined) return L.none;
  if (cr.source_feature_id === "life_path") return String(cr.value);
  if (cr.source_feature_id === "sun_sign") {
    return (lang === "ja" ? JA_RESOURCES : EN_RESOURCES).sign_names[cr.value] ?? cr.value;
  }
  if (cr.source_feature_id === "twelve_stage") {
    if (lang === "ja") return CONTENT_DATA.element_texts.twelve_stage[cr.value]?.name_ja ?? cr.value;
    return EN_RESOURCES.content.element_texts.twelve_stage[cr.value]?.name ?? cr.value;
  }
  return String(cr.value);
}
function headlineOf(cr) {
  if (lang === "ja") return CONTENT_DATA.element_texts[cr.source_feature_id]?.[String(cr.value)]?.headline ?? "";
  return EN_RESOURCES.content.element_texts[cr.source_feature_id]?.[String(cr.value)]?.headline ?? "";
}
function elementTextOf(cr) {
  if (lang === "ja") return CONTENT_DATA.element_texts[cr.source_feature_id]?.[String(cr.value)]?.text ?? "";
  return EN_RESOURCES.content.element_texts[cr.source_feature_id]?.[String(cr.value)]?.text ?? "";
}

// 根拠カード（現行サイトの「鑑定の根拠」の要素カードに対応する表示）。
// 各命術の計算結果・見出し・要素テキスト全文を提示する。全文は要約（見出し）を
// 先に示し、展開して閲覧できる形にする（全文自体は削除しない。R460-2 対応）。
// 計算根拠の材料（ライフパスのマスター数、太陽黄経、日柱、日干×月支）は
// CalculationResult に保持済みの値から添える（R461-5。新規の計算は行わない）。
// interpretation が偽の場合は見出しと要素テキストを示さず、計算結果と計算根拠
// だけを示す（計算結果の公開と個別解釈の公開は別の許可である。R461-1）。
function elementCard(cr, byAnyFeature = new Map(), { interpretation = true } = {}) {
  const card = el("div", null, "ev-card");
  let nameLine = `${systemName(cr.source_system_id)} / ${featureLabel(cr.source_feature_id)} — ${valueDisplay(cr)}`;
  if (cr.source_feature_id === "twelve_stage") {
    const dayPillar = byAnyFeature.get("day_pillar");
    if (dayPillar) nameLine += `（${L.day_pillar} ${valueDisplay(dayPillar)}）`;
  }
  nameLine += ` (${statusLabel("calculation_status", cr.calculation_status)} / ${statusLabel("value_kind", cr.value_kind)})`;
  card.append(el("p", nameLine, "ev-name"));
  if (cr.source_feature_id === "life_path" && (cr.value === 11 || cr.value === 22)) {
    card.append(el("p", L.master_number, "ev-sub"));
  }
  if (cr.source_feature_id === "sun_sign" && typeof cr.trace === "number") {
    card.append(el("p", `${L.sun_longitude} ${cr.trace.toFixed(1)}°`, "ev-sub"));
  }
  if (cr.source_feature_id === "twelve_stage") {
    const dayStem = byAnyFeature.get("day_stem");
    const monthBranch = byAnyFeature.get("month_branch");
    if (dayStem && monthBranch) {
      card.append(
        el("p", `${L.day_stem} ${valueDisplay(dayStem)} × ${L.month_branch} ${valueDisplay(monthBranch)}`, "ev-sub"),
      );
    }
  }
  if (interpretation) {
    card.append(el("p", headlineOf(cr), "ev-headline"));
    const details = document.createElement("details");
    details.append(el("summary", L.element_text));
    details.append(el("p", elementTextOf(cr), "ev-text"));
    card.append(details);
  }
  return card;
}

// 静的紋章は凍結サイト（site/index.html）の既存 SVG を移植して維持する（R461-5）。
const STATIC_CREST = `<svg width="120" height="120" viewBox="0 0 200 200" fill="none" stroke="#c9a63f" role="img" aria-label="crest">
<circle cx="100" cy="100" r="96" stroke-width="1" opacity="0.55" />
<circle cx="100" cy="100" r="86" stroke-width="0.75" opacity="0.9" />
<circle cx="100" cy="100" r="58" stroke-width="0.75" opacity="0.9" />
<g stroke-width="0.6" opacity="0.65">
<line x1="100" y1="14" x2="100" y2="42" /><line x1="100" y1="158" x2="100" y2="186" />
<line x1="14" y1="100" x2="42" y2="100" /><line x1="158" y1="100" x2="186" y2="100" />
<line x1="39.2" y1="39.2" x2="59" y2="59" /><line x1="141" y1="141" x2="160.8" y2="160.8" />
<line x1="160.8" y1="39.2" x2="141" y2="59" /><line x1="59" y1="141" x2="39.2" y2="160.8" />
<line x1="100" y1="4" x2="100" y2="14" /><line x1="100" y1="186" x2="100" y2="196" />
<line x1="4" y1="100" x2="14" y2="100" /><line x1="186" y1="100" x2="196" y2="100" />
</g>
<rect x="71" y="71" width="58" height="58" transform="rotate(45 100 100)" stroke-width="0.75" opacity="0.8" />
<text x="100" y="118" text-anchor="middle" font-size="42" fill="#ecd27c" stroke="none" style="font-family: 'Shippori Mincho B1', serif; font-weight: 800;">紋</text>
</svg>`;

function fillTemplate(template, values) {
  let out = String(template);
  for (const [k, v] of Object.entries(values)) out = out.split(`{${k}}`).join(String(v));
  return out;
}

// 計算の根拠（出所）の提示（R461-5）。凍結サイトの根拠表示に含まれる項目を、
// CalculationResult に保持済みの材料（還元過程・太陽黄経・日柱・日干・月支）から
// 組み立てる。新規の占術計算は行わない。
function calcBasisLines(outcome, input) {
  const byFeature = new Map(outcome.calculation_results.map((cr) => [cr.source_feature_id, cr]));
  const lines = [];
  const lp = byFeature.get("life_path");
  if (lp && lp.trace && Array.isArray(lp.trace.month_steps)) {
    const t = lp.trace;
    const last = (arr) => arr[arr.length - 1];
    lines.push(
      fillTemplate(L.calc_life_path, {
        month: input.birth_date.month,
        month_steps: t.month_steps.join(" → "),
        day: input.birth_date.day,
        day_steps: t.day_steps.join(" → "),
        year: input.birth_date.year,
        year_steps: t.year_steps.join(" → "),
        mc: last(t.month_steps),
        dc: last(t.day_steps),
        yc: last(t.year_steps),
        final_steps: t.final_steps.join(" → "),
      }),
    );
  }
  const sun = byFeature.get("sun_sign");
  if (sun && typeof sun.trace === "number") {
    lines.push(fillTemplate(L.calc_sun_sign, { lon2: sun.trace.toFixed(2) }));
  }
  const dayPillar = byFeature.get("day_pillar");
  const dayStem = byFeature.get("day_stem");
  const monthBranch = byFeature.get("month_branch");
  const stage = byFeature.get("twelve_stage");
  if (dayPillar && dayStem && monthBranch && stage) {
    lines.push(
      fillTemplate(L.calc_day_pillar, {
        day_pillar: valueDisplay(dayPillar),
        month_branch: valueDisplay(monthBranch),
        day_stem: valueDisplay(dayStem),
        stage_name: valueDisplay(stage),
      }),
    );
  }
  lines.push(L.calc_assembly);
  return lines;
}

function kvRow(parent, key, value) {
  const tr = document.createElement("tr");
  tr.append(el("th", key), el("td", value));
  parent.append(tr);
}

function render(outcome, plan, report, input) {
  const root = document.getElementById("result");
  root.replaceChildren();
  const ir = outcome.integration_result;
  const byFeature = new Map(outcome.calculation_results.map((cr) => [cr.source_feature_id, cr]));

  // 第1層 紋譜：紋譜命術の結果が主役。静的装飾の紋章（Phase 1 は現行維持）、
  // 人物像の要約、統合参加数と入力状態の内訳、厳密モード未実装の明示。
  const s1 = el("section", null, "layer");
  const crest = el("div", null, "crest");
  crest.innerHTML = STATIC_CREST;
  s1.append(crest, el("h2", T.layers.layer1_title));
  s1.append(el("p", report.chapters[0].paragraphs[0]));
  const chips = el("p", null, "chips");
  const states = { CONFIRMED: 0, CONDITIONAL: 0, INDETERMINATE: 0 };
  for (const f of ["life_path", "sun_sign", "twelve_stage"]) {
    const cr = byFeature.get(f);
    if (cr && states[cr.calculation_status] !== undefined) states[cr.calculation_status] += 1;
  }
  for (const [label, value] of [
    [L.core, attributeName(ir.core_attribute_id)],
    [L.participating_systems, plan.contributing_systems.length],
    [`${L.calculation_states}: ${L.confirmed}`, states.CONFIRMED],
    [`${L.calculation_states}: ${L.conditional}`, states.CONDITIONAL],
    [`${L.calculation_states}: ${L.indeterminate}`, states.INDETERMINATE],
    [`${L.strict_mode}`, L.unimplemented],
  ]) {
    const chip = el("span", `${label}: ${value}`);
    chips.append(chip);
  }
  s1.append(chips);
  root.append(s1);

  // 第2層 属性：採用属性の一覧（件数・出現元・強化）。
  const s2 = el("section", null, "layer");
  s2.append(el("h2", T.layers.layer2_title));
  const table2 = document.createElement("table");
  const head2 = document.createElement("tr");
  head2.append(el("th", L.attributes_count), el("th", "count"), el("th", L.sources), el("th", L.reinforced));
  table2.append(head2);
  for (const t of ir.attribute_tallies) {
    const tr = document.createElement("tr");
    tr.append(
      el("td", attributeName(t.attribute_id)),
      el("td", t.count),
      el("td", t.source_feature_ids.map(featureLabel).join(", ")),
      el("td", ir.reinforced_attribute_ids.includes(t.attribute_id) ? "✓" : ""),
    );
    table2.append(tr);
  }
  s2.append(table2);
  root.append(s2);

  // 第3層 テーマ別解釈：鑑定書の全文（LocalizedReport）。
  const s3 = el("section", null, "layer");
  s3.append(el("h2", T.layers.layer3_title));
  for (const ch of report.chapters) {
    const art = document.createElement("article");
    art.append(el("h3", ch.title));
    for (const p of ch.paragraphs) art.append(el("p", p));
    s3.append(art);
  }
  root.append(s3);

  // 第4層 命術別詳細：主軸3要素の根拠カード（計算結果・見出し・要素テキスト全文）。
  const s4 = el("section", null, "layer");
  s4.append(el("h2", T.layers.layer4_title));
  for (const f of ["life_path", "sun_sign", "twelve_stage"]) {
    const cr = byFeature.get(f);
    if (!cr) continue;
    s4.append(elementCard(cr, byFeature));
  }
  s4.append(el("p", `${L.excluded}: ${ir.excluded.length === 0 ? L.none : ir.excluded.length}`));
  root.append(s4);

  // 第5層 根拠：規則・状態・採用根拠と依存関係（生年月日そのものは表示しない）。
  const s5 = el("section", null, "layer");
  s5.append(el("h2", T.layers.layer5_title));
  const table5 = document.createElement("table");
  kvRow(table5, L.rule_set, `${ir.integration_rule_ref.rule_set_id} (version ${ir.integration_rule_ref.version})`);
  kvRow(table5, L.completion_status, statusLabel("completion_status", ir.completion_status));
  kvRow(table5, L.basis_certainty, ir.basis_certainty === null ? L.none : statusLabel("basis_certainty", ir.basis_certainty));
  kvRow(table5, L.age_stage, ir.derived_context.age_stage_id);
  kvRow(table5, L.selected_concern, plan.selected_concern_attribute_id ? attributeName(plan.selected_concern_attribute_id) : L.none);
  s5.append(table5);
  const calcDetails = document.createElement("details");
  calcDetails.append(el("summary", L.calc_basis));
  const calcUl = document.createElement("ul");
  for (const line of calcBasisLines(outcome, input)) calcUl.append(el("li", line));
  calcDetails.append(calcUl);
  s5.append(calcDetails);
  const details = document.createElement("details");
  details.append(el("summary", `${L.adopted_evidence} (${outcome.evidences.length})`));
  const ul = document.createElement("ul");
  for (const ev of outcome.evidences) {
    const deps = ev.dependency_ids.map((d) => d.id).join(", ");
    ul.append(el("li", `${ev.evidence_id} — ${attributeName(ev.semantic_attribute_id)} — ${ev.interpretation_rule_id} — ${L.dependencies}: ${deps}`));
  }
  details.append(ul);
  s5.append(details);
  if (outcome.evidences[0]) {
    s5.append(el("p", `${L.source_reference}: ${outcome.evidences[0].source_reference.source_name} (${outcome.evidences[0].source_reference.locator})`));
  }
  root.append(s5);
}

// 不成立時の表示（改訂補遺 §4.4／EVP-459、R460-3 対応。R461-1 で表示判定を改訂）:
// 部分的な基本式（統合鑑定書）は生成せず、表示可能な個別結果と不成立の理由の
// 両方を表示する。表示は individual_results に基づく: 計算結果の公開が許可された
// 要素だけを出し、個別解釈の公開が許可された要素には見出しと要素テキストも添える。
// 計算結果の公開自体が許可されていない要素は表示しない。
function renderNotEstablished(outcome) {
  const root = document.getElementById("result");
  root.replaceChildren();
  const s = el("section", null, "layer");
  s.append(el("h2", T.layers.layer1_title), el("p", T.not_established));
  const byAnyFeature = new Map((outcome.calculation_results ?? []).map((cr) => [cr.source_feature_id, cr]));
  const presentable = (outcome.individual_results ?? []).filter((i) => i.present_calculation);
  if (presentable.length > 0) {
    s.append(el("h3", T.individual_results));
    for (const item of presentable) {
      s.append(elementCard(item.calculation_result, byAnyFeature, { interpretation: item.present_interpretation }));
    }
  }
  s.append(el("h3", T.not_established_reasons));
  const ul = document.createElement("ul");
  for (const r of outcome.not_established_reasons ?? []) {
    ul.append(el("li", `${featureLabel(r.feature_id)}: ${r.reason_code}`));
  }
  s.append(ul);
  root.append(s);
}

function todayInTokyo() {
  const parts = new Intl.DateTimeFormat("en-CA", {
    timeZone: "Asia/Tokyo",
    year: "numeric",
    month: "2-digit",
    day: "2-digit",
  }).format(new Date());
  return parts; // YYYY-MM-DD
}

document.getElementById("birth-form").addEventListener("submit", (event) => {
  event.preventDefault();
  const value = document.getElementById("birth-date").value;
  const m = /^(\d{4})-(\d{2})-(\d{2})$/.exec(value ?? "");
  const root = document.getElementById("result");
  if (!m) {
    root.replaceChildren(el("p", T.invalid_date));
    return;
  }
  const birth = { year: Number(m[1]), month: Number(m[2]), day: Number(m[3]) };
  const input = {
    schema_version: "1.0",
    birth_date: birth,
    birth_time: null,
    birth_place: null,
    calendar: "gregorian",
    timezone: "Asia/Tokyo",
    reference_datetime: `${todayInTokyo()}T12:00:00+09:00`,
    requested_system_id: "monpu",
    mode: "basic",
    calculation_mode: "compat",
    selected_systems: ["numerology", "western", "four_pillars"],
    rule_set_id: "monpu.basic.v1",
  };
  const outcome = computeMonpuBasic(input);
  if (!outcome.ok) {
    root.replaceChildren(el("p", T.invalid_date));
    return;
  }
  if (!outcome.established) {
    renderNotEstablished(outcome);
    return;
  }
  const built = buildNarrativePlan(outcome, input);
  if (!built.ok) {
    root.replaceChildren(el("p", T.not_established));
    return;
  }
  const report = lang === "ja" ? generateJapaneseReport(built.plan, outcome) : generateEnglishReport(built.plan, outcome);
  render(outcome, built.plan, report, input);
});

// イベント登録が完了した後にだけ、入力欄とボタンを有効化する（R461-3）。
// JavaScript が読み込まれない・初期化に失敗した場合は無効のままであり、
// 出生情報がフォーム送信されることはない（設計書 v2 §14.2）。
document.getElementById("birth-date").disabled = false;
document.getElementById("birth-submit").disabled = false;
