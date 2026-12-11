// EVP-460 監査指摘（R460-2・R460-3・R460-5）への修正の検証。
// - R460-2: 要素テキスト35件の日英対応（対応・欠落・参照整合性）と、
//   結果画面の根拠カードに全文が表示されること（日英とも）。
// - R460-3: 不成立時に、部分的な基本式を生成せず、許可された個別結果と
//   不成立の理由の両方が表示されること（未許可の結果は表示されない）。
// - R460-5: 類型G（解決文を生成しない分岐）の合成入力による単体試験と、
//   悩みの競合駆動分岐について候補入力 1901-07-20 を凍結 JavaScript で
//   実際に実行し、移行後の実装と比較すること（既存挙動の維持）。
import { spawnSync } from "node:child_process";
import { cpSync, mkdtempSync, readFileSync, writeFileSync } from "node:fs";
import { tmpdir } from "node:os";
import path from "node:path";
import { fileURLToPath, pathToFileURL } from "node:url";
import { loadContentData } from "../src/data_sources.mjs";
import { computeCalculationResults } from "../src/calc/index.mjs";
import { aggregate, computeMonpuBasic, detectConflicts, resolveConflict } from "../src/monpu/basic.mjs";
import { buildNarrativePlan } from "../src/narrative/index.mjs";
import { generateJapaneseReport } from "../src/report/ja.mjs";

const here = path.dirname(fileURLToPath(import.meta.url));
const phase1Root = path.resolve(here, "..");
const repoRoot = path.resolve(phase1Root, "..");

let passed = 0;
const failures = [];
function check(name, cond, detail = "") {
  if (cond) passed += 1;
  else failures.push(detail ? `${name} :: ${detail}` : name);
}
function eq(a, b) {
  return JSON.stringify(a) === JSON.stringify(b);
}

const content = loadContentData();
const en = JSON.parse(readFileSync(path.join(phase1Root, "data", "resources", "en.json"), "utf8"));
const inventory = JSON.parse(
  readFileSync(path.join(phase1Root, "data", "resources", "translation_inventory.json"), "utf8"),
);
const GROUPS = { life_path: 11, sun_sign: 12, twelve_stage: 12 };
const JP_CHARS = /[぀-ヿ㐀-鿿豈-﫿]/;

/* ===== A. R460-2 要素テキスト35件のリソース整合性 ===== */
{
  const inventoryIds = new Set(inventory.items.map((it) => it.id));
  let total = 0;
  for (const [group, expectedCount] of Object.entries(GROUPS)) {
    const jaEntries = content.element_texts[group];
    const enEntries = en.content.element_texts[group];
    check(`R460-2 ${group}: 正本の要素数が ${expectedCount} 件`, Object.keys(jaEntries).length === expectedCount);
    check(
      `R460-2 ${group}: 英語リソースのキーが正本と完全一致`,
      eq(Object.keys(enEntries).sort(), Object.keys(jaEntries).sort()),
    );
    for (const [key, jaEntry] of Object.entries(jaEntries)) {
      total += 1;
      const tag = `R460-2 ${group}.${key}`;
      check(`${tag}: 正本に見出しと全文がある`, typeof jaEntry.headline === "string" && jaEntry.headline.length > 0 && typeof jaEntry.text === "string" && jaEntry.text.length > 0);
      const enEntry = enEntries[key];
      check(`${tag}: 英語の見出しと全文がある`, !!enEntry && typeof enEntry.headline === "string" && enEntry.headline.length > 0 && typeof enEntry.text === "string" && enEntry.text.length >= 200);
      check(`${tag}: 英語全文に日本語文字が混入していない`, !!enEntry && !JP_CHARS.test(enEntry.text ?? ""));
      check(`${tag}: 英語全文は見出しの複製ではない`, !!enEntry && enEntry.text !== enEntry.headline);
      check(`${tag}: 翻訳対象一覧に全文の項目がある`, inventoryIds.has(`content.element_texts.${group}.${key}.text`));
    }
  }
  check("R460-2 要素テキストは合計35件", total === 35);
  check(
    "R460-2 英語リソースは人間レビュー待ちと明示されている",
    en.meta.human_review_status === "PENDING_HUMAN_REVIEW",
  );
}

/* ===== B. R460-3 不成立時の結果構造（基本式レベル） ===== */
const g1Fixture = JSON.parse(
  readFileSync(path.join(repoRoot, "notes", "phase0-baseline", "fixtures", "G1.json"), "utf8"),
);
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
{
  const input = birthInput(g1Fixture.birth);
  // 許可の否定（太陽サイン）→ 不成立。許可された個別結果は残り2軸のみ。
  const denied = computeMonpuBasic(input, {
    featurePermissions: { life_path: true, sun_sign: false, twelve_stage: true },
  });
  check("R460-3 許可否定で不成立になる", denied.ok === true && denied.established === false);
  check(
    "R460-3 不成立の状態契約（not_established / null）が維持される",
    denied.integration_result.completion_status === "not_established" && denied.integration_result.basis_certainty === null,
  );
  check(
    "R460-3 部分的な基本式を生成しない（集計・核・競合が空）",
    denied.integration_result.attribute_tallies.length === 0 &&
      denied.integration_result.core_attribute_id === null &&
      denied.integration_result.conflicts.length === 0 &&
      denied.evidences.length === 0,
  );
  check(
    "R460-3 不成立理由に太陽サインの許可否定が記録される",
    denied.not_established_reasons.length === 1 &&
      denied.not_established_reasons[0].feature_id === "sun_sign" &&
      denied.not_established_reasons[0].reason_code === "permission_denied",
  );
  check(
    "R461-1 統合許可の否定だけでは個別結果の表示は妨げられない（裁定 §4.4: 表示は公開許可で別判定）",
    eq(denied.permitted_individual_results.map((cr) => cr.source_feature_id), [
      "life_path",
      "sun_sign",
      "twelve_stage",
    ]) &&
      denied.permitted_individual_results.every((cr) => cr.value !== null) &&
      denied.individual_results.every((i) => i.present_calculation && i.present_interpretation),
  );

  // 計算結果の欠落（十二運が NONE）→ 不成立。許可された個別結果は残り2軸。
  const real = computeCalculationResults(g1Fixture.birth);
  const nones = computeCalculationResults({});
  const withNone = real.map((cr) =>
    cr.source_feature_id === "twelve_stage" ? nones.find((n) => n.source_feature_id === "twelve_stage") : cr,
  );
  const unavailable = computeMonpuBasic(input, { calculationResults: withNone });
  check("R460-3 計算欠落で不成立になる", unavailable.ok === true && unavailable.established === false);
  check(
    "R460-3 不成立理由に十二運の計算欠落が記録される",
    unavailable.not_established_reasons.some(
      (r) => r.feature_id === "twelve_stage" && r.reason_code === "calculation_unavailable",
    ),
  );
  check(
    "R460-3 計算欠落時の許可された個別結果は値のある2軸のみ",
    eq(unavailable.permitted_individual_results.map((cr) => cr.source_feature_id), ["life_path", "sun_sign"]),
  );

  // 全軸の統合許可否定 → 不成立。ただし表示材料は公開許可で別に判定されるため、
  // 公開が許可された個別結果は表示材料として残る（R461-1、裁定 §4.4）。
  const allDenied = computeMonpuBasic(input, {
    featurePermissions: { life_path: false, sun_sign: false, twelve_stage: false },
  });
  check(
    "R461-1 全軸の統合許可否定でも、公開許可のある個別結果は表示材料として残る",
    allDenied.established === false &&
      allDenied.permitted_individual_results.length === 3 &&
      allDenied.not_established_reasons.length === 3,
  );
}

/* ===== C. R460-5 類型G の単体試験（合成した属性集計を入力） ===== */
{
  // agency 軸（LEAD/COOP）は D の対象外（両極とも判断集合に無い）かつ
  // C の対象軸でもない。役割順位・件数が同点なら F も不成立で類型G になる。
  const countsG = {
    LEAD: { count: 2, sources: ["life_path", "sun_sign"] },
    COOP: { count: 2, sources: ["life_path", "sun_sign"] },
  };
  const confG = { axis_code: "agency", a: "LEAD", b: "COOP" };
  const g = resolveConflict(confG, countsG);
  check("R460-5 類型G は D・C・F が不成立の場合に到達する", g.resolution_type === "G_undefined");
  check("R460-5 類型G は解決文を生成しない", g.sentence === null);

  // 集計・競合検出の実経路でも同じ合成入力が類型G になること。
  const agg = aggregate([
    { role: "life_path", attrs: ["LEAD", "COOP"] },
    { role: "sun_sign", attrs: ["LEAD", "COOP"] },
  ]);
  const detected = detectConflicts(agg);
  check(
    "R460-5 合成集計から agency の競合が検出され類型G になる",
    detected.length === 1 && detected[0].axis_code === "agency" && resolveConflict(detected[0], agg).sentence === null,
  );

  // 対照: 件数が異なれば F が成立し文を生成する（G の試験が空転していないこと）。
  const countsF = {
    LEAD: { count: 2, sources: ["life_path", "sun_sign"] },
    COOP: { count: 3, sources: ["life_path", "sun_sign", "twelve_stage"] },
  };
  const f = resolveConflict(confG, countsF);
  check("R460-5 対照: 件数差があれば類型F で文を生成する", f.resolution_type === "F_priority" && typeof f.sentence === "string");

  // 対照: D（段階分離）と C（条件転換）が成立する合成入力では文を生成する。
  const d = resolveConflict(
    { axis_code: "expression", a: "OBSERVE", b: "EXPRESS" },
    { OBSERVE: { count: 1, sources: ["life_path"] }, EXPRESS: { count: 1, sources: ["twelve_stage"] } },
  );
  check("R460-5 対照: 類型D は文を生成する", d.resolution_type === "D_stage_separation" && typeof d.sentence === "string");
  const c = resolveConflict(
    { axis_code: "awareness", a: "REFLECT", b: "SOCIAL" },
    { REFLECT: { count: 2, sources: ["life_path"] }, SOCIAL: { count: 2, sources: ["sun_sign"] } },
  );
  check("R460-5 対照: 類型C は文を生成する", c.resolution_type === "C_condition_switch" && typeof c.sentence === "string");
}

/* ===== E. 結果画面の表示（DOM スタブで dist の実アプリを実行） ===== */
class StubNode {
  constructor(tag) {
    this.tagName = tag;
    this.children = [];
    this._text = "";
    this._innerHTML = "";
    this.className = "";
    this.value = "";
    this._listeners = {};
  }
  set textContent(v) {
    this._text = String(v);
    this.children = [];
  }
  get textContent() {
    return this._text;
  }
  set innerHTML(v) {
    this._innerHTML = String(v);
  }
  get innerHTML() {
    return this._innerHTML;
  }
  append(...nodes) {
    this.children.push(...nodes);
  }
  appendChild(n) {
    this.children.push(n);
    return n;
  }
  replaceChildren(...nodes) {
    this.children = [...nodes];
    this._text = "";
  }
  addEventListener(type, fn) {
    this._listeners[type] = fn;
  }
}
function makeDocument(lang) {
  const byId = {};
  const doc = {
    documentElement: { lang },
    createElement: (tag) => new StubNode(tag),
    getElementById: (id) => byId[id] ?? (byId[id] = new StubNode(id === "birth-date" ? "input" : "div")),
  };
  return { doc, byId };
}
function collectTexts(node, out = []) {
  if (node._text) out.push(node._text);
  if (node._innerHTML) out.push(node._innerHTML);
  for (const c of node.children) collectTexts(c, out);
  return out;
}
async function runApp(appUrl, lang, dateValue) {
  const { doc, byId } = makeDocument(lang);
  globalThis.document = doc;
  await import(appUrl);
  doc.getElementById("birth-date").value = dateValue;
  const handler = byId["birth-form"]._listeners.submit;
  if (!handler) throw new Error("submit ハンドラが登録されていない");
  handler({ preventDefault() {} });
  return collectTexts(doc.getElementById("result")).join("\n");
}
{
  const build = spawnSync(process.execPath, [path.join(phase1Root, "build", "build.mjs")], { encoding: "utf8" });
  check("R460-2/3 ビルドが成功する", build.status === 0, (build.stderr || "").slice(0, 400));

  const g1Expected = JSON.parse(
    readFileSync(path.join(repoRoot, "notes", "phase0-baseline", "expected", "G1.result.json"), "utf8"),
  );
  const elementOf = (role) => g1Expected.elements.find((e) => e.role === role);
  const dateValue = `${g1Fixture.birth.year}-${String(g1Fixture.birth.month).padStart(2, "0")}-${String(g1Fixture.birth.day).padStart(2, "0")}`;
  const distApp = pathToFileURL(path.join(phase1Root, "dist", "assets", "app.mjs")).href;

  // 成立時（日本語）: 3要素の見出しと全文が結果画面に現れる。
  const jaText = await runApp(`${distApp}?case=ja-established`, "ja", dateValue);
  for (const role of ["life_path", "sun_sign", "twelve_stage"]) {
    const key = String(elementOf(role).key);
    const entry = content.element_texts[role][key];
    check(`R460-2 成立時 ja: ${role} の見出しが表示される`, jaText.includes(entry.headline));
    check(`R460-2 成立時 ja: ${role} の要素テキスト全文が表示される`, jaText.includes(entry.text));
  }

  // 成立時（英語）: 英語の見出しと全文が現れ、日本語全文は現れない。
  const enText = await runApp(`${distApp}?case=en-established`, "en", dateValue);
  for (const role of ["life_path", "sun_sign", "twelve_stage"]) {
    const key = String(elementOf(role).key);
    const enEntry = en.content.element_texts[role][key];
    const jaEntry = content.element_texts[role][key];
    check(`R460-2 成立時 en: ${role} の英語見出しが表示される`, enText.includes(enEntry.headline));
    check(`R460-2 成立時 en: ${role} の英語全文が表示される`, enText.includes(enEntry.text));
    check(`R460-2 成立時 en: ${role} の日本語全文が混入しない`, !enText.includes(jaEntry.text));
  }

  // 不成立時: 太陽サインの公開許可を PRIVATE_ONLY にした配布複製で実アプリを実行する。
  // 表示可能な個別結果（ライフパス・十二運）と不成立理由が表示され、
  // 計算結果の公開自体が許可されていない太陽サインの結果は表示されない（R461-1）。
  const tmp = mkdtempSync(path.join(tmpdir(), "nenmon-dist-"));
  cpSync(path.join(phase1Root, "dist"), tmp, { recursive: true });
  const dataPath = path.join(tmp, "assets", "data.mjs");
  const dataSrc = readFileSync(dataPath, "utf8");
  const marker = "export const REGISTRY = ";
  const start = dataSrc.indexOf(marker) + marker.length;
  const end = dataSrc.indexOf(";\n", start);
  const registry = JSON.parse(dataSrc.slice(start, end));
  for (const f of registry.features) {
    if (f.feature_id === "sun_sign") f.publication_permission = "PRIVATE_ONLY";
  }
  writeFileSync(dataPath, dataSrc.slice(0, start) + JSON.stringify(registry) + dataSrc.slice(end));
  const tmpApp = pathToFileURL(path.join(tmp, "assets", "app.mjs")).href;
  const neText = await runApp(tmpApp, "ja", dateValue);
  const sunKey = String(elementOf("sun_sign").key);
  const sunEntry = content.element_texts.sun_sign[sunKey];
  check("R460-3 不成立時: 不成立である旨が表示される", neText.includes("基本式は成立しませんでした"));
  check("R460-3 不成立時: 許可された個別結果の見出しがある", neText.includes("許可された個別結果"));
  for (const role of ["life_path", "twelve_stage"]) {
    const key = String(elementOf(role).key);
    const entry = content.element_texts[role][key];
    check(`R460-3 不成立時: 許可された ${role} の見出しと全文が表示される`, neText.includes(entry.headline) && neText.includes(entry.text));
  }
  check(
    "R460-3 不成立時: 未許可の太陽サインの見出し・全文は表示されない",
    !neText.includes(sunEntry.headline) && !neText.includes(sunEntry.text),
  );
  check(
    "R460-3 不成立時: 不成立の理由（許可否定）が表示される",
    neText.includes("不成立の理由") && neText.includes("permission_denied"),
  );
  check(
    "R460-3 不成立時: 統合鑑定書（第3層）は生成されない",
    !neText.includes("テーマ別解釈"),
  );
}

/* ===== D. R460-5 悩みの競合駆動分岐（凍結 JavaScript との照合） ===== */
{
  // 凍結サイトの処理を実際に実行する（基準再現スクリプトの runCase を使う。
  // この import は Date と document のグローバルを差し替えるため、最後に置く）。
  const baseline = await import(
    pathToFileURL(path.join(repoRoot, "notes", "phase0-baseline", "reproduce_baseline.mjs")).href
  );
  const birth = { year: 1901, month: 7, day: 20 };
  const frozen = baseline.runCase({ case_id: "R460-5", birth });
  check(
    "R460-5 凍結JS: 1901-07-20 で悩みの競合駆動分岐が発現する",
    frozen.concern.code === "COOP" && frozen.concern.is_conflict_driven === true && frozen.concern.mode === "attribute",
    JSON.stringify(frozen.concern),
  );
  const frozenSentence = frozen.chapters
    .flatMap((ch) => ch.paragraphs)
    .find((p) => p.includes("の軸で二つの力がともに強く働く"));
  check("R460-5 凍結JS: 競合駆動の文が生成される", typeof frozenSentence === "string");

  const input = birthInput(birth);
  const out = computeMonpuBasic(input);
  check("R460-5 移行後: 基本式が成立する", out.ok === true && out.established === true);
  check(
    "R460-5 移行後: 悩みの選定が凍結JS と一致する",
    out.detail.concern.code === frozen.concern.code &&
      out.detail.concern.is_conflict_driven === frozen.concern.is_conflict_driven &&
      out.detail.concern.mode === frozen.concern.mode,
  );
  const built = buildNarrativePlan(out, input);
  const report = generateJapaneseReport(built.plan, out);
  check(
    "R460-5 移行後: 日本語本文が凍結JS の生成文と全文一致する",
    report.body === baseline.renderReading(frozen),
  );
  check(
    "R460-5 移行後: 競合駆動の文が凍結JS と同一である",
    typeof frozenSentence === "string" && report.body.includes(frozenSentence),
  );

  // 軸名の扱い: 文に現れるのは選定された課題属性（COOP）の所属軸「主体性」であって、
  // 両極がともに強化された競合軸「意識方向」ではない（現行挙動の維持。M11）。
  const concernAttr = content.attributes[frozen.concern.code];
  const reinforcedConflictAxes = frozen.conflicts
    .filter((cf) => frozen.attribute_counts[cf.a].count >= 2 && frozen.attribute_counts[cf.b].count >= 2)
    .map((cf) => cf.axis_code);
  const axisNameOf = (code) => content.attributes[Object.keys(content.attributes).find((k) => content.attributes[k].axis_code === code)].axis;
  check(
    "R460-5 両極が強化された競合軸は awareness（意識方向）である",
    eq(reinforcedConflictAxes, ["awareness"]),
    JSON.stringify(reinforcedConflictAxes),
  );
  check(
    "R460-5 課題属性の所属軸（主体性）と強化された競合軸（意識方向）は異なる",
    concernAttr.axis === "主体性" && axisNameOf("awareness") === "意識方向" && concernAttr.axis !== axisNameOf("awareness"),
  );
  check(
    "R460-5 文の軸名は課題属性の所属軸であり、強化された競合軸名ではない（現行挙動を維持）",
    typeof frozenSentence === "string" &&
      frozenSentence.includes(`${concernAttr.axis}の軸で二つの力`) &&
      !frozenSentence.includes(`${axisNameOf("awareness")}の軸で二つの力`),
  );
}

if (failures.length > 0) {
  console.error(`fix460: ${failures.length} 件の失敗`);
  for (const f of failures) console.error(` - ${f}`);
  process.exit(1);
}
console.log(`fix460: ${passed} 件すべて合格`);
