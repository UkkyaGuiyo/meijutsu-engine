// EVP-461 監査指摘（R461-1〜R461-5）への修正の検証。
// - R461-1: 実効許可が実行経路（基本式の成立判定）に適用されること。未定義の許可は
//   許可済みとして扱わないこと。計算結果の由来（命術 ID × 要素 ID）・重複・値の状態が
//   検証され、由来の偽装が拒否されること。不成立時の表示材料は、計算結果の公開可否と
//   個別解釈の公開可否が別々に判定されること（裁定 §4.4 の段階表）。
// - R461-2: 継承が明示的な許可一覧で管理され、接頭辞の一致だけでは継承を得ないこと。
//   ビルド時の混入検査が規則自身の公開許可まで対象を広げ、PRIVATE_ONLY 化した規則を
//   含む一時複製のビルドが失敗すること。
// - R461-3: フォームが初期状態で無効であり、入力欄に送信用の name が無いこと
//   （構造の確認まで。実ブラウザでの再検証は別係の担当であり、本試験の範囲外）。
// - R461-4: 暦上の実在日とタイムゾーンの限定、未解決の型付き参照からの生成拒否、
//   result_id が基準日時を含んで結果を区別すること。
// - R461-5: 計算根拠表示（還元途中経過・太陽黄経・日柱・日干×月支・計算方式の説明）と
//   凍結サイトの静的紋章が結果画面に維持されること。
import { spawnSync } from "node:child_process";
import { cpSync, mkdirSync, mkdtempSync, readFileSync, writeFileSync } from "node:fs";
import { tmpdir } from "node:os";
import path from "node:path";
import { fileURLToPath, pathToFileURL } from "node:url";
import { computeCalculationResults } from "../src/calc/index.mjs";
import { validateBirthInput, validateBirthInputPhase1 } from "../src/contracts/index.mjs";
import { computeMonpuBasic } from "../src/monpu/basic.mjs";
import { buildNarrativePlan } from "../src/narrative/index.mjs";
import {
  INHERITED_CODE_RULES,
  evaluateAction,
  evaluateMonpuBasicPermissions,
  indexRegistry,
  isInheritedRule,
  loadRegistry,
  resolveRuleRecord,
} from "../src/permission/index.mjs";
import { inspectDataPayload } from "../src/permission/contamination.mjs";
import { generateEnglishReport } from "../src/report/en.mjs";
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

const g1Fixture = JSON.parse(
  readFileSync(path.join(repoRoot, "notes", "phase0-baseline", "fixtures", "G1.json"), "utf8"),
);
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

/* ===== A. R461-1 実効許可の実行経路への適用と由来検証 ===== */
{
  // 彼女の負例1: 許可情報が空でも基本式が成立してしまう（修正前）。
  const empty = computeMonpuBasic(g1Input, { featurePermissions: {} });
  check(
    "R461-1 許可情報が空の場合は成立しない（fail-closed）",
    empty.ok === true &&
      empty.established === false &&
      empty.not_established_reasons.length === 3 &&
      empty.not_established_reasons.every((r) => r.reason_code === "permission_denied"),
  );
  check(
    "R461-1 許可情報が空の場合も方式Aの状態契約を維持する",
    empty.integration_result.completion_status === "not_established" &&
      empty.integration_result.basis_certainty === null &&
      empty.integration_result.adopted_evidence_ids.length === 0,
  );

  // 既定の経路（接口なし）では実効許可の導出が使われ、正本の登録簿では成立する。
  const derived = computeMonpuBasic(g1Input);
  check(
    "R461-1 既定の経路では実効許可の導出で成立する",
    derived.ok === true && derived.established === true && derived.evidences.length === 10,
  );
  check(
    "R461-1 成立時も表示材料は3軸とも計算・解釈の双方が表示可",
    derived.individual_results.length === 3 &&
      derived.individual_results.every((i) => i.present_calculation && i.present_interpretation),
  );

  // 命術の公開上限が PRIVATE_ONLY の場合は、導出された実効許可で不成立になる。
  const regPrivate = structuredClone(loadRegistry());
  regPrivate.systems.find((s) => s.system_id === "western").publication_cap = "PRIVATE_ONLY";
  const priv = computeMonpuBasic(g1Input, { registry: regPrivate });
  const privSun = priv.individual_results.find(
    (i) => i.calculation_result.source_feature_id === "sun_sign",
  );
  check(
    "R461-1 由来命術の上限が PRIVATE_ONLY なら不成立になる",
    priv.established === false &&
      priv.not_established_reasons.some(
        (r) => r.feature_id === "sun_sign" && r.reason_code === "permission_denied",
      ),
  );
  check(
    "R461-1 上限 PRIVATE_ONLY の要素は計算結果の表示も不可（段階表 §4.4）",
    privSun !== undefined && privSun.present_calculation === false && privSun.present_interpretation === false,
  );

  // 段階表: 上限 CALCULATION_ONLY では計算結果のみ表示可、INTERPRETATION_ALLOWED では
  // 個別解釈まで表示可。いずれも統合は不成立。
  const regCalcOnly = structuredClone(loadRegistry());
  regCalcOnly.systems.find((s) => s.system_id === "western").publication_cap = "CALCULATION_ONLY";
  const calcOnly = computeMonpuBasic(g1Input, { registry: regCalcOnly });
  const coSun = calcOnly.individual_results.find(
    (i) => i.calculation_result.source_feature_id === "sun_sign",
  );
  check(
    "R461-1 上限 CALCULATION_ONLY では計算結果のみ表示可・解釈は不可・統合は不成立",
    calcOnly.established === false &&
      coSun.present_calculation === true &&
      coSun.present_interpretation === false,
  );
  const regInterp = structuredClone(loadRegistry());
  regInterp.systems.find((s) => s.system_id === "four_pillars").publication_cap = "INTERPRETATION_ALLOWED";
  const interp = computeMonpuBasic(g1Input, { registry: regInterp });
  const inStage = interp.individual_results.find(
    (i) => i.calculation_result.source_feature_id === "twelve_stage",
  );
  check(
    "R461-1 上限 INTERPRETATION_ALLOWED では個別解釈まで表示可・統合は不成立",
    interp.established === false &&
      inStage.present_calculation === true &&
      inStage.present_interpretation === true,
  );

  // 彼女の負例2: 由来を rokusei に偽装した計算結果（値を 9 に変更）が混入する。
  const forged = g1Results.map((cr) =>
    cr.source_feature_id === "life_path" ? { ...cr, source_system_id: "rokusei", value: 9 } : cr,
  );
  const forgedOut = computeMonpuBasic(g1Input, { calculationResults: forged });
  check(
    "R461-1 由来を偽装した計算結果は拒否され不成立になる",
    forgedOut.ok === true &&
      forgedOut.established === false &&
      forgedOut.not_established_reasons.some(
        (r) => r.feature_id === "life_path" && r.reason_code === "provenance_mismatch",
      ) &&
      forgedOut.integration_result.core_attribute_id === null &&
      forgedOut.evidences.length === 0,
  );
  check(
    "R461-1 偽装された計算結果は表示材料にも含まれない",
    forgedOut.individual_results.every((i) => i.calculation_result.source_feature_id !== "life_path"),
  );
  check(
    "R461-1 偽装を含む結果からは文章計画が生成されない",
    buildNarrativePlan(forgedOut, g1Input).ok === false,
  );

  // 重複した計算結果は材料を一意に定められないため拒否する。
  const duplicated = [
    ...g1Results,
    g1Results.find((cr) => cr.source_feature_id === "life_path"),
  ];
  const dupOut = computeMonpuBasic(g1Input, { calculationResults: duplicated });
  check(
    "R461-1 主軸の計算結果が重複する場合は不成立になる",
    dupOut.established === false &&
      dupOut.not_established_reasons.some(
        (r) => r.feature_id === "life_path" && r.reason_code === "duplicate_calculation_result",
      ),
  );
}

/* ===== B. R461-2 継承許可の限定とビルド混入検査 ===== */
{
  const registry = loadRegistry();
  const index = indexRegistry(registry);

  // 彼女の負例: 未登録の規則 ID が接頭辞の一致だけで継承許可を得る（修正前）。
  const ev = evaluateAction({
    action: "participate_integration",
    systemId: "monpu",
    ruleIds: ["monpu.basic.narrative.nonexistent_new_rule"],
    registry,
  });
  check(
    "R461-2 未登録の規則 ID は接頭辞が一致しても拒否される",
    ev.allowed === false && ev.reason_codes.includes("rule_not_registered"),
  );
  const pmonpu = evaluateMonpuBasicPermissions({
    calculationResults: g1Results,
    extraRuleIds: ["monpu.basic.narrative.nonexistent_new_rule"],
    registry,
  });
  check(
    "R461-2 未登録の追加規則を含む Pmonpu は提示不可になる",
    pmonpu.presentable === false && pmonpu.reason_codes.includes("rule_not_registered"),
  );
  check(
    "R461-2 明示一覧の規則は全てレコードが解決できる",
    INHERITED_CODE_RULES.length === 11 &&
      INHERITED_CODE_RULES.every((r) => resolveRuleRecord(index, r.rule_id) !== null),
  );
  check(
    "R461-2 一覧に無い同接頭辞の規則は解決できない",
    resolveRuleRecord(index, "monpu.basic.conflict_resolution.e_compensation") === null &&
      isInheritedRule("monpu.basic.narrative.nonexistent_new_rule", index) === false,
  );
  check(
    "R461-2 属性写像の継承は登録簿に実在する規則に限る",
    isInheritedRule("attribute_map.life_path.1.LEAD", index) === true &&
      isInheritedRule("attribute_map.life_path.99.NOPE", index) === false,
  );

  // 混入検査の対象拡大: 規則自身の公開許可が PRIVATE_ONLY のデータ本体を検出する。
  const privateRule = inspectDataPayload("synthetic", {
    rules: [
      {
        rule_id: "attribute_map.life_path.1.LEAD",
        source_system_id: "numerology",
        source_feature_id: "life_path",
        publication_permission: "PRIVATE_ONLY",
      },
    ],
  });
  check(
    "R461-2 混入検査は PRIVATE_ONLY の規則データ本体を検出する",
    privateRule.some((f) => f.kind === "private_only_rule_data"),
  );
  const genuine = JSON.parse(
    readFileSync(path.join(phase1Root, "data", "content", "interpretation_rules.json"), "utf8"),
  );
  check(
    "R461-2 正本の規則目録は拡張した混入検査でも検出ゼロ",
    inspectDataPayload("data/content/interpretation_rules.json", genuine).length === 0,
  );

  // 彼女の負例（§5.2）: 規則を PRIVATE_ONLY に変えた一時複製ではビルドが失敗する。
  for (const target of ["catalog", "registry"]) {
    const tmp = mkdtempSync(path.join(tmpdir(), "nenmon-fix461-"));
    for (const dir of ["src", "data", "build"]) {
      cpSync(path.join(phase1Root, dir), path.join(tmp, dir), { recursive: true });
    }
    cpSync(path.join(phase1Root, "package.json"), path.join(tmp, "package.json"));
    mkdirSync(path.join(tmp, "records"), { recursive: true });
    const rel =
      target === "catalog" ? path.join("data", "content", "interpretation_rules.json") : path.join("data", "registry.json");
    const file = path.join(tmp, rel);
    const data = JSON.parse(readFileSync(file, "utf8"));
    const rulesArr = target === "catalog" ? data.rules : data.interpretation_rules;
    const rule = rulesArr.find((r) => r.rule_id === "attribute_map.life_path.1.LEAD");
    rule.publication_permission = "PRIVATE_ONLY";
    writeFileSync(file, JSON.stringify(data, null, 2) + "\n");
    const build = spawnSync(process.execPath, [path.join(tmp, "build", "build.mjs")], { encoding: "utf8" });
    const record = JSON.parse(readFileSync(path.join(tmp, "records", "build_contamination_check.json"), "utf8"));
    check(
      `R461-2 PRIVATE_ONLY 化した規則を含む複製（${target}）のビルドは混入を検出して失敗する`,
      build.status !== 0 &&
        record.ok === false &&
        record.findings.some((f) => f.identifier === "attribute_map.life_path.1.LEAD"),
      `status=${build.status} findings=${JSON.stringify(record.findings).slice(0, 300)}`,
    );
  }
}

/* ===== C. R461-3 フォームの非送信性（生成 HTML と実装の構造確認） ===== */
{
  const build = spawnSync(process.execPath, [path.join(phase1Root, "build", "build.mjs")], { encoding: "utf8" });
  check("R461-3 ビルドが成功する", build.status === 0, (build.stderr || "").slice(0, 400));
  for (const rel of ["index.html", path.join("en", "index.html")]) {
    const html = readFileSync(path.join(phase1Root, "dist", rel), "utf8");
    const inputTag = /<input id="birth-date"[^>]*>/.exec(html)?.[0] ?? "";
    const buttonTag = /<button id="birth-submit"[^>]*>/.exec(html)?.[0] ?? "";
    check(
      `R461-3 ${rel}: 入力欄は初期状態で無効で、送信用の name を持たない`,
      inputTag.includes("disabled") && !inputTag.includes("name="),
      inputTag,
    );
    check(`R461-3 ${rel}: 送信ボタンは初期状態で無効`, buttonTag.includes("disabled"), buttonTag);
  }
  const appSrc = readFileSync(path.join(phase1Root, "src", "ui", "app.mjs"), "utf8");
  const listenerAt = appSrc.indexOf('addEventListener("submit"');
  check(
    "R461-3 有効化はイベント登録の完了後に行われる",
    listenerAt !== -1 &&
      appSrc.indexOf('getElementById("birth-date").disabled = false') > listenerAt &&
      appSrc.indexOf('getElementById("birth-submit").disabled = false') > listenerAt,
  );
  // 注: JavaScript 無効時・初期化失敗時に実際に通信が発生しないことの確認は、
  // 実ブラウザ試験（後続の別係）で行う。本試験は生成 HTML と実装の構造まで。
}

/* ===== D. R461-4 データ契約の負例拒否 ===== */
{
  const badDate = birthInput({ year: 2023, month: 2, day: 30 });
  const v = validateBirthInputPhase1(badDate);
  check(
    "R461-4 暦上に存在しない日（2023-02-30）は拒否される",
    v.ok === false && v.errors.some((e) => e.path === "birth_date.day" && e.code === "invalid_date"),
  );
  check("R461-4 2023-02-30 の入力では基本式が受理されない", computeMonpuBasic(badDate).ok === false);
  check(
    "R461-4 うるう年の 2000-02-29 は受理される",
    validateBirthInputPhase1(birthInput({ year: 2000, month: 2, day: 29 })).ok === true,
  );
  check(
    "R461-4 うるう年でない 1900-02-29 と 2023-04-31 は拒否される",
    validateBirthInputPhase1(birthInput({ year: 1900, month: 2, day: 29 })).ok === false &&
      validateBirthInputPhase1(birthInput({ year: 2023, month: 4, day: 31 })).ok === false,
  );

  const nyInput = birthInput(g1Fixture.birth, { timezone: "America/New_York" });
  const vNy = validateBirthInputPhase1(nyInput);
  check(
    "R461-4 タイムゾーンは Phase 1 の確定値 Asia/Tokyo に限定される",
    vNy.ok === false && vNy.errors.some((e) => e.path === "timezone" && e.code === "phase1_scope"),
  );
  check(
    "R461-4 基本契約自体はタイムゾーンを限定しない（限定は Phase 1 の範囲）",
    validateBirthInput(nyInput).ok === true && computeMonpuBasic(nyInput).ok === false,
  );

  // 未解決の型付き参照を含む計画からは鑑定書を生成しない（彼女の負例）。
  const outcome = computeMonpuBasic(g1Input);
  const built = buildNarrativePlan(outcome, g1Input);
  check("R461-4 対照: 正規の計画からは日英とも生成できる", built.ok === true);
  const context = {
    integration_result: outcome.integration_result,
    evidences: outcome.evidences,
    calculation_results: outcome.calculation_results,
    birth_input: g1Input,
  };
  const throws = (fn) => {
    try {
      fn();
      return false;
    } catch {
      return true;
    }
  };
  check(
    "R461-4 対照: 正規の計画は入口検証を通過する",
    !throws(() => generateJapaneseReport(built.plan, context)) &&
      !throws(() => generateEnglishReport(built.plan, context)),
  );
  const withBadResourceRef = structuredClone(built.plan);
  withBadResourceRef.chapters[0].template_args.unresolved_ref = {
    ref_kind: "language_resource",
    ref_id: "nonexistent",
    field: "nonexistent",
  };
  check(
    "R461-4 未解決の language_resource 参照を含む計画からは生成しない",
    throws(() => generateJapaneseReport(withBadResourceRef, context)) &&
      throws(() => generateEnglishReport(withBadResourceRef, context)),
  );
  const withBadFieldRef = structuredClone(built.plan);
  withBadFieldRef.chapters[0].template_args.unresolved_ref = {
    ref_kind: "integration_result",
    ref_id: outcome.integration_result.result_id,
    field: "nonexistent_field",
  };
  check(
    "R461-4 解決できない項目を指す integration_result 参照を含む計画からは生成しない",
    throws(() => generateJapaneseReport(withBadFieldRef, context)),
  );
  const withBadCalcRef = structuredClone(built.plan);
  withBadCalcRef.chapters[0].template_args.unresolved_ref = {
    ref_kind: "calculation_result",
    ref_id: "rokusei:life_path",
    field: "value",
  };
  check(
    "R461-4 存在しない（命術 ID, 要素 ID）の組を指す calculation_result 参照を含む計画からは生成しない",
    throws(() => generateJapaneseReport(withBadCalcRef, context)),
  );

  // result_id は基準日時を含み、異なる結果を区別できる。
  const at2026 = computeMonpuBasic(g1Input);
  const at2030 = computeMonpuBasic(
    birthInput(g1Fixture.birth, { reference_datetime: "2030-12-11T12:00:00+09:00" }),
  );
  check(
    "R461-4 result_id は基準日が異なれば異なる（同じ生年月日でも結果を区別できる）",
    at2026.established === true &&
      at2030.established === true &&
      at2026.integration_result.result_id !== at2030.integration_result.result_id &&
      at2026.integration_result.derived_context.age_years !==
        at2030.integration_result.derived_context.age_years,
    `${at2026.integration_result.result_id} vs ${at2030.integration_result.result_id}`,
  );
}

/* ===== E. R461-5 計算根拠表示と静的紋章（DOM スタブで dist の実アプリを実行） ===== */
class StubNode {
  constructor(tag) {
    this.tagName = tag;
    this.children = [];
    this._text = "";
    this._innerHTML = "";
    this.className = "";
    this.value = "";
    this.disabled = true;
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
  return { texts: collectTexts(doc.getElementById("result")).join("\n"), byId };
}
{
  const dateValue = `${g1Fixture.birth.year}-${String(g1Fixture.birth.month).padStart(2, "0")}-${String(g1Fixture.birth.day).padStart(2, "0")}`;
  const distApp = pathToFileURL(path.join(phase1Root, "dist", "assets", "app.mjs")).href;
  const byFeature = new Map(g1Results.map((cr) => [cr.source_feature_id, cr]));
  const lpTrace = byFeature.get("life_path").trace;
  const longitude = byFeature.get("sun_sign").trace;
  const dayPillar = byFeature.get("day_pillar").value;
  const dayStem = byFeature.get("day_stem").value;
  const monthBranch = byFeature.get("month_branch").value;

  const jaRun = await runApp(`${distApp}?case=ja-fix461`, "ja", dateValue);
  const jaText = jaRun.texts;
  check(
    "R461-5 静的紋章は凍結サイトの SVG が移植されている",
    jaText.includes('viewBox="0 0 200 200"') && jaText.includes("rotate(45 100 100)") && jaText.includes("紋"),
  );
  check(
    "R461-3 アプリ初期化の完了後に入力欄とボタンが有効化される",
    jaRun.byId["birth-date"].disabled === false && jaRun.byId["birth-submit"].disabled === false,
  );
  check(
    "R461-5 ライフパスの還元途中経過が根拠表示に含まれる",
    jaText.includes("計算の根拠（出所）") &&
      jaText.includes(`月 ${g1Fixture.birth.month}：${lpTrace.month_steps.join(" → ")}`) &&
      jaText.includes(`日 ${g1Fixture.birth.day}：${lpTrace.day_steps.join(" → ")}`) &&
      jaText.includes(`年 ${g1Fixture.birth.year}：${lpTrace.year_steps.join(" → ")}`) &&
      jaText.includes(`＝${lpTrace.final_steps.join(" → ")}`),
  );
  check(
    "R461-5 太陽黄経の実測値が表示桁（根拠は小数2桁・カードは小数1桁）で含まれる",
    jaText.includes(`太陽黄経 ${longitude.toFixed(2)}°`) && jaText.includes(`太陽黄経 ${longitude.toFixed(1)}°`),
  );
  check(
    "R461-5 日柱と日干×月支が根拠表示に含まれる",
    jaText.includes(`日柱： I_day`) &&
      jaText.includes(`により ${dayPillar}`) &&
      jaText.includes(`日干 ${dayStem} × 月支 ${monthBranch}`) &&
      jaText.includes(`（日柱 ${dayPillar}）`),
  );
  check(
    "R461-5 計算方式の説明（文章の組み立ての規則）が含まれる",
    jaText.includes("文章の組み立て："),
  );

  const enRun = await runApp(`${distApp}?case=en-fix461`, "en", dateValue);
  const enText = enRun.texts;
  check(
    "R461-5 英語画面にも計算根拠表示が含まれる",
    enText.includes("Basis of calculation (sources)") &&
      enText.includes(`solar longitude at noon on the birth date (Japan time), ${longitude.toFixed(2)}°`) &&
      enText.includes(`Solar longitude ${longitude.toFixed(1)}°`) &&
      enText.includes(`Day Stem ${dayStem} × Month Branch ${monthBranch}`) &&
      enText.includes("Assembly of the text:"),
  );

  const appSrc = readFileSync(path.join(phase1Root, "src", "ui", "app.mjs"), "utf8");
  check(
    "R461-5 置き換えられていた簡易な紋章図形は残っていない",
    !appSrc.includes("M60 22 L98 84") && appSrc.includes('viewBox="0 0 200 200"'),
  );
}

if (failures.length > 0) {
  console.error(`fix461: ${failures.length} 件の失敗`);
  for (const f of failures) console.error(` - ${f}`);
  process.exit(1);
}
console.log(`fix461: ${passed} 件すべて合格`);
