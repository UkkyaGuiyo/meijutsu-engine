// P1-06 基本式の移行（統合処理と固有結果）。
//
// 現行の統合処理（属性変換・集計・強化・競合検出と解決・核の決定・補完属性・
// 年齢文脈・課題の選定）を、紋譜命術の基本式（規則セット monpu.basic.v1、
// 基本式独立仕様書 v1 の M03〜M12、正誤表 §1〜§4 の訂正を適用）として
// 契約ベースへ移行したもの。固有結果は IntegrationResult 契約で生成する。
//
// 不成立契約（正誤表 §4、方式A）:
// - 基本式は三軸すべての計算結果が取得でき、かつ許可条件を満たす場合に限り成立する。
// - 不成立の場合は completion_status = "not_established"、basis_certainty = null とし、
//   部分的な基本式（集計・核・競合等）を生成しない。表示可能な個別結果
//   （CalculationResult）と不成立理由は、戻り値に保持する。
// - 表示材料は individual_results として保持する（裁定 EVP-461 §4.4 の段階表）:
//   主軸ごとに、計算結果の公開可否（present_calculation）と個別解釈の公開可否
//   （present_interpretation）を別々に判定する。統合の許可とは独立の判定であり、
//   統合が不成立でも、公開が許可された個別結果は表示できる。
//   permitted_individual_results は、present_calculation が真の計算結果の一覧である
//   （R460-3 で導入した接口の互換のための別名）。
// - 一般規則（寄与2件以上）は拡張式の成立判定であり、基本式には適用しない。
//
// 許可判定との接口（R461-1 で実効許可の適用に改訂、R462-1 で一貫性を徹底）:
// - 成立判定に必要な許可は、許可判定（P1-07）の紋譜命術の許可条件 Pmonpu
//   （permission/index.mjs の evaluateMonpuBasicPermissions）の導出結果を用いる。
//   Pmonpu ＝ Pself ∧ ⋀[e ∈ Eused] Pe であり、紋譜命術自身の許可（Pself）も
//   成立条件に含む。要素の実効許可 Pe は統合参加と個別解釈の公開の双方を含む。
// - options.featurePermissions は追加の許可指定であり、実効許可を狭めることだけが
//   できる（広げることはできない）。実効許可が true で、指定が無い場合はそのまま
//   許可される。指定がある場合は、対象キーが明示的に true の要素だけが許可され、
//   キーの欠落・false は拒否となる（fail-closed）。実効許可が false の要素は、
//   指定の内容にかかわらず許可されない。
// - 基本式が実際に使用する解釈規則（規則目録の要素→属性の写像）は、登録簿に
//   実在しなければ材料にしない。使用する規則集合と許可検査の対象集合を一致させる。
// - 許可判定の入力は、実際に使用する規則集合そのものである（R463-1）：属性変換に
//   使う規則（規則目録側のレコード）を許可判定器へ渡し、登録簿レコードとの対応
//   （命術・要素・要素キー・属性）まで照合する。あわせて、計算途中で適用候補の
//   競合解決規則を確定し、実際に適用される規則の許可を成立前に確認する。
//   許可が揃わない場合は方式Aで不成立とし、採用根拠や核を確定しない。
// - 計算結果は主軸ごとに（命術 ID, 要素 ID）の組で照合し、由来の不一致・重複・
//   契約不適合のものは基本式の材料にしない（由来の偽装を拒否する）。
// - 必要規則集合の照合（R464-2）：固定三軸について凍結正本から要求される
//   116件の写像を基準に、登録簿と規則目録の対応を許可判定に先立って照合する
//   （validateRequiredRuleSet）。欠落・不一致・重複のある要素は例外ではなく
//   方式Aで不成立とし、個別解釈も許可しない。
import {
  validateBirthInputPhase1,
  validateCalculationResult,
  validateIntegrationResult,
  validateInterpretationEvidence,
} from "../contracts/index.mjs";
import { computeCalculationResults } from "../calc/index.mjs";
import { loadContentData, loadRuleCatalog, loadSiteDefinitions } from "../data_sources.mjs";
import {
  evaluateAction,
  evaluateMonpuBasicPermissions,
  indexRegistry,
  loadRegistry,
  validateRequiredRuleSet,
} from "../permission/index.mjs";
import { deriveAgeContext } from "./age_context.mjs";

const content = loadContentData();
const defs = loadSiteDefinitions();
const ruleCatalog = loadRuleCatalog();
const ATTRIBUTES = content.attributes;
const ROLE_ORDER = defs.role_order;
const JUDGE_SET = new Set(defs.judge_set);
const EXEC_SET = new Set(defs.exec_set);
const CONDITION_AXES = new Set(defs.condition_axes);
const CONDITION_TEXT = defs.condition_text;
const STAGE_RELEVANCE = defs.stage_relevance;

export const MONPU_SYSTEM_ID = "monpu";
export const BASIC_RULE_SET_ID = "monpu.basic.v1";
export const AXES = [
  { feature_id: "life_path", system_id: "numerology" },
  { feature_id: "sun_sign", system_id: "western" },
  { feature_id: "twelve_stage", system_id: "four_pillars" },
];

// 競合解決規則の適用規則 ID（本パッケージで付番。規則セット monpu.basic.v1 の構成規則）。
export const CONFLICT_RESOLUTION_RULE_IDS = {
  D_stage_separation: "monpu.basic.conflict_resolution.d_stage_separation",
  C_condition_switch: "monpu.basic.conflict_resolution.c_condition_switch",
  F_priority: "monpu.basic.conflict_resolution.f_priority",
};

const ruleByKey = new Map(
  ruleCatalog.rules.map((r) => [`${r.source_feature_id}:${r.element_key}:${r.attribute_id}`, r]),
);

// 実際に使用する規則（R463-1）：要素テキストの属性に対応する規則目録のレコード群。
// 許可検査の入力はこの集合であり、登録簿から逆引きした規則ではない。
// 要素テキストが無い場合は、その要素キーに対応する目録規則の全体を候補とする。
function usedRulesFor(featureId, elementKey, element) {
  if (element) {
    const rules = [];
    for (const attributeId of element.attributes) {
      const rule = ruleByKey.get(`${featureId}:${elementKey}:${attributeId}`);
      if (rule) rules.push(rule);
    }
    return rules;
  }
  return ruleCatalog.rules.filter(
    (r) => r.source_feature_id === featureId && r.element_key === elementKey,
  );
}

// 競合の詳細（解決類型と解決文）を、検出結果と集計から組み立てる。
function detailConflicts(conflictsRaw, counts) {
  return conflictsRaw.map((cf, idx) => {
    const { resolution_type, sentence } = resolveConflict(cf, counts);
    return {
      axis_code: cf.axis_code,
      a: cf.a,
      b: cf.b,
      resolution_type,
      resolution_sentence: sentence,
      attempted_in_chapter1: idx < 2,
      included_in_chapter1: sentence !== null && idx < 2,
    };
  });
}

/* ===== M04 属性集計 ===== */

export function aggregate(elements) {
  const counts = {};
  for (const el of elements) {
    for (const code of el.attrs) {
      if (!counts[code]) counts[code] = { count: 0, sources: [] };
      counts[code].count += 1;
      if (!counts[code].sources.includes(el.role)) counts[code].sources.push(el.role);
    }
  }
  return counts;
}

export function minRole(sources) {
  let m = 99;
  for (const r of sources) if (ROLE_ORDER[r] < m) m = ROLE_ORDER[r];
  return m;
}

// M04 並び順：出現件数の降順 → 出現元の役割優先順位の最小値の昇順 → 属性コードの昇順。
export function sortAttrs(counts, codes) {
  return codes.slice().sort((a, b) => {
    if (counts[b].count !== counts[a].count) return counts[b].count - counts[a].count;
    const d = minRole(counts[a].sources) - minRole(counts[b].sources);
    if (d !== 0) return d;
    return a < b ? -1 : 1;
  });
}

/* ===== M06 競合検出 ===== */

export function detectConflicts(counts) {
  const byAxis = {};
  for (const code of Object.keys(counts)) {
    const at = ATTRIBUTES[code];
    if (!at) continue;
    if (!byAxis[at.axis_code]) byAxis[at.axis_code] = [];
    byAxis[at.axis_code].push(code);
  }
  const conflicts = [];
  for (const axis of Object.keys(byAxis)) {
    const poles = {};
    for (const c of byAxis[axis]) poles[ATTRIBUTES[c].pole] = c;
    if (poles.A && poles.B) conflicts.push({ axis_code: axis, a: poles.A, b: poles.B });
  }
  conflicts.sort((x, y) => (x.axis_code < y.axis_code ? -1 : 1));
  return conflicts;
}

/* ===== M07 競合解決（D 段階分離 → C 条件転換 → F 優先順位 → G 未定義） ===== */

function stripPeriod(s) {
  return s.replace(/。$/, "");
}

// 戻り値: { resolution_type, sentence }。類型G は sentence = null（文を生成しない）。
// 解決文は現行互換の確認材料として詳細に保持するもので、文章計画・言語層は後段の範囲。
export function resolveConflict(conf, counts) {
  const A = ATTRIBUTES[conf.a];
  const B = ATTRIBUTES[conf.b];
  const srcA = counts[conf.a].sources;
  const srcB = counts[conf.b].sources;
  const onlyStage = (src) => src.length === 1 && src[0] === "twelve_stage";
  const noStage = (src) => !src.includes("twelve_stage");

  // M07.1 類型D 段階分離（出現元条件：判断側は十二運由来でないこと、実行側は十二運のみ）。
  let judge = null;
  let exec = null;
  if (JUDGE_SET.has(conf.a) && EXEC_SET.has(conf.b) && noStage(srcA) && onlyStage(srcB)) {
    judge = conf.a;
    exec = conf.b;
  } else if (JUDGE_SET.has(conf.b) && EXEC_SET.has(conf.a) && noStage(srcB) && onlyStage(srcA)) {
    judge = conf.b;
    exec = conf.a;
  }
  if (judge) {
    const J = ATTRIBUTES[judge];
    const E = ATTRIBUTES[exec];
    return {
      resolution_type: "D_stage_separation",
      sentence:
        `判断の段階では${J.name_ja}が働きます。${J.strength}` +
        `一方、実行の段階に入ると${E.name_ja}が前に出ます。${E.strength}`,
    };
  }

  // M07.2 類型C 条件転換（対象軸のみ。主従は minRole、同点では極A側が主）。
  if (CONDITION_AXES.has(conf.axis_code)) {
    const mainC = minRole(srcA) <= minRole(srcB) ? conf.a : conf.b;
    const subC = mainC === conf.a ? conf.b : conf.a;
    return {
      resolution_type: "C_condition_switch",
      sentence:
        `普段は${ATTRIBUTES[mainC].name_ja}を軸に動きますが、` +
        `${CONDITION_TEXT[conf.axis_code] || "状況が変わる場面"}では` +
        `${ATTRIBUTES[subC].name_ja}が優先され、進め方が切り替わります。${ATTRIBUTES[subC].strength}`,
    };
  }

  // M07.3 類型F 優先順位（minRole → 件数。両方同点なら不成立で類型G）。
  let win = null;
  if (minRole(srcA) !== minRole(srcB)) win = minRole(srcA) < minRole(srcB) ? conf.a : conf.b;
  else if (counts[conf.a].count !== counts[conf.b].count) win = counts[conf.a].count > counts[conf.b].count ? conf.a : conf.b;
  if (win) {
    const W = ATTRIBUTES[win];
    const L = ATTRIBUTES[win === conf.a ? conf.b : conf.a];
    return {
      resolution_type: "F_priority",
      sentence:
        `同じ場面で${A.name_ja}と${B.name_ja}が重なるときは、${W.name_ja}の側が優先されます。${W.strength}` +
        `もう一方の${L.name_ja}は消えるのではなく、${stripPeriod(L.strength)}という形で、その判断を支える位置に残ります。`,
    };
  }

  // M07.4 類型G 未定義：文を生成しない。
  return { resolution_type: "G_undefined", sentence: null };
}

/* ===== M11 課題の選定 ===== */

// 戻り値: { code, mode: "attribute" | "stage_fallback", is_conflict_driven }。
// M11.1：最高スコアが1（強化なし）の場合は選定しない（フォールバック）。
// M11.2：選定順位は STAGE_RELEVANCE の掲載順 → 件数降順 → minRole 昇順 → コード昇順。
export function selectConcern(counts, conflicts, ageStageId) {
  const allCodes = Object.keys(counts);
  let maxScore = 0;
  for (const c of allCodes) if (counts[c].count > maxScore) maxScore = counts[c].count;
  if (maxScore < 2) return { code: null, mode: "stage_fallback", is_conflict_driven: false };

  const isConflictDriven = conflicts.some((cf) => counts[cf.a].count >= 2 && counts[cf.b].count >= 2);
  const rel = STAGE_RELEVANCE[ageStageId] || [];
  const dom = allCodes.filter((c) => counts[c].count >= 2);
  const ranked = dom.slice().sort((a, b) => {
    const ra = rel.indexOf(a);
    const rb = rel.indexOf(b);
    const sa = ra === -1 ? 99 : ra;
    const sb = rb === -1 ? 99 : rb;
    if (sa !== sb) return sa - sb;
    if (counts[b].count !== counts[a].count) return counts[b].count - counts[a].count;
    const d = minRole(counts[a].sources) - minRole(counts[b].sources);
    if (d !== 0) return d;
    return a < b ? -1 : 1;
  });
  return { code: ranked[0], mode: "attribute", is_conflict_driven: isConflictDriven };
}

/* ===== 基本式の実行 ===== */

function pad2(n) {
  return String(n).padStart(2, "0");
}

// result_id は生年月日と基準日（reference_datetime の日付部分）から生成する。
// 同じ生年月日でも基準日が異なれば別の結果として区別できる（R461-4）。
// 識別子の有効範囲の明記は phase1/records/result_id_scope.md を参照。
function resultIdFor(birth, referenceDatetime) {
  const ref = typeof referenceDatetime === "string" ? referenceDatetime.slice(0, 10) : "unknown-date";
  return `monpu.basic:${birth.year}-${pad2(birth.month)}-${pad2(birth.day)}@${ref}`;
}

function checkIntegrationResult(ir) {
  const v = validateIntegrationResult(ir);
  if (!v.ok) throw new Error(`IntegrationResult の自己検証に失敗: ${JSON.stringify(v.errors)}`);
  return ir;
}

/**
 * 紋譜命術・基本式の固有結果を生成する。
 *
 * @param birthInput BirthInput 契約の入力（Phase 1 有効入力のみ受理する）。
 * @param options.calculationResults 計算結果の差し替え（通常は省略し、アダプターが生成する）。
 * @param options.featurePermissions 成立判定に使う統合許可（接口は冒頭のコメントを参照）。
 * @param options.registry 許可判定に使う登録簿（通常は省略し、正本の登録簿を用いる）。
 * @returns {ok:false, errors} | {ok:true, established, integration_result, evidences,
 *           calculation_results, not_established_reasons, individual_results,
 *           permitted_individual_results, detail, registry}
 *   registry は本実行で用いた登録簿であり、後段（文章計画）が同じ許可状態で
 *   判定するための受け渡しである（異なる登録簿を暗黙に参照しない）。
 */
export function computeMonpuBasic(birthInput, options = {}) {
  const inputCheck = validateBirthInputPhase1(birthInput);
  if (!inputCheck.ok) return { ok: false, errors: inputCheck.errors };

  const calculationResults = options.calculationResults ?? computeCalculationResults(birthInput.birth_date);

  // 循環防止の二重防御：紋譜命術自身の計算結果が材料に混入していたら拒否する（改訂補遺 改訂5）。
  if (calculationResults.some((cr) => cr.source_system_id === MONPU_SYSTEM_ID)) {
    return {
      ok: false,
      errors: [
        {
          path: "calculation_results",
          code: "self_reference",
          message: "紋譜命術自身の計算結果を基本式の材料に含めることはできない",
        },
      ],
    };
  }

  const registry = options.registry ?? loadRegistry();
  const index = indexRegistry(registry);

  // 必要規則集合の照合（R464-2）：固定三軸について凍結正本から要求される
  // 116件の写像を基準に、登録簿と規則目録の対応を先に照合する。必要な規則が
  // 欠落・不一致・重複している集合は受理しない：該当する要素は基本式の材料に
  // せず（例外ではなく方式Aで不成立）、個別解釈も許可しない。使用規則が
  // 目録に無い場合に usedRulesFor が規則を静かに落とすことで許可判定の入力
  // から必要規則が消える、という迂回をここで断つ。
  const ruleSetValidation = validateRequiredRuleSet(registry, ruleCatalog);
  const ruleSetProblemsByFeature = new Map();
  for (const problem of ruleSetValidation.problems) {
    if (!problem.feature_id) continue;
    if (!ruleSetProblemsByFeature.has(problem.feature_id)) {
      ruleSetProblemsByFeature.set(problem.feature_id, []);
    }
    ruleSetProblemsByFeature.get(problem.feature_id).push(problem);
  }

  // 由来検証（R461-1）：主軸ごとに計算結果を（命術 ID, 要素 ID）の組で照合する。
  // 由来の不一致・重複・契約不適合の計算結果は基本式の材料にしない。
  const provenance = new Map();
  for (const { feature_id, system_id } of AXES) {
    const matches = calculationResults.filter((cr) => cr && cr.source_feature_id === feature_id);
    if (matches.length === 0) {
      provenance.set(feature_id, {
        cr: null,
        reason_code: "calculation_unavailable",
        detail: "計算結果が取得できない",
      });
    } else if (matches.length > 1) {
      provenance.set(feature_id, {
        cr: matches[0],
        reason_code: "duplicate_calculation_result",
        detail: `要素 ${feature_id} の計算結果が ${matches.length} 件あり、材料を一意に定められない`,
      });
    } else if (matches[0].source_system_id !== system_id) {
      provenance.set(feature_id, {
        cr: matches[0],
        reason_code: "provenance_mismatch",
        detail: `計算結果の由来命術が一致しない: ${matches[0].source_system_id}（期待: ${system_id}）`,
      });
    } else {
      const v = validateCalculationResult(matches[0]);
      provenance.set(
        feature_id,
        v.ok
          ? { cr: matches[0], reason_code: null, detail: null }
          : {
              cr: matches[0],
              reason_code: "invalid_calculation_result",
              detail: `計算結果が CalculationResult 契約を満たさない: ${v.errors.map((e) => e.code).join(", ")}`,
            },
      );
    }
  }
  const byFeature = new Map(AXES.map(({ feature_id }) => [feature_id, provenance.get(feature_id).cr]));

  // 使用規則と適用候補の確定（R463-1）：属性変換に実際に使用する規則と、
  // 実際に適用される競合解決規則を、許可検査に先立って候補として確定する。
  // 許可判定器が調べる対象はこの候補集合であり、登録簿からの逆引きではない。
  const usedRulesByFeature = {};
  const candidateElements = [];
  let candidateComplete = true;
  for (const { feature_id } of AXES) {
    const p = provenance.get(feature_id);
    const cr = p.cr;
    if (p.reason_code !== null || !cr || cr.value === null || cr.value_kind === "NONE") {
      candidateComplete = false;
      continue;
    }
    const elementKey = feature_id === "life_path" ? String(cr.value) : cr.value;
    const element = content.element_texts[feature_id]?.[elementKey] ?? null;
    usedRulesByFeature[feature_id] = usedRulesFor(feature_id, elementKey, element);
    if (!element) {
      candidateComplete = false;
      continue;
    }
    candidateElements.push({ role: feature_id, attrs: element.attributes.slice() });
  }
  let candidateCounts = null;
  let candidateConflictsRaw = null;
  let candidateConflicts = null;
  let appliedConflictRuleIds = [];
  if (candidateComplete && candidateElements.length === AXES.length) {
    candidateCounts = aggregate(candidateElements);
    candidateConflictsRaw = detectConflicts(candidateCounts);
    candidateConflicts = detailConflicts(candidateConflictsRaw, candidateCounts);
    appliedConflictRuleIds = [
      ...new Set(
        candidateConflicts
          .map((c) =>
            c.resolution_type === "G_undefined" ? null : CONFLICT_RESOLUTION_RULE_IDS[c.resolution_type],
          )
          .filter((id) => id !== null),
      ),
    ];
  }

  // 実効許可（R462-1）：許可判定の Pmonpu 導出結果を用いる。全実行経路が同じ
  // 許可判定器を通ることで、成立判定・表示判定・文章計画の許可状態を一致させる。
  // 検査対象は上で確定した使用規則と適用候補の競合解決規則である（R463-1）。
  const permissionEval = evaluateMonpuBasicPermissions({
    calculationResults,
    registry,
    usedRulesByFeature,
    extraRuleIds: appliedConflictRuleIds,
  });
  const derivedPermissions = {};
  for (const { feature_id } of AXES) {
    derivedPermissions[feature_id] = permissionEval.per_feature[feature_id].allowed === true;
  }
  // 追加の許可指定は実効許可を狭めることだけができる（上書きで広げない）。
  let permissions;
  if (options.featurePermissions == null) {
    permissions = derivedPermissions;
  } else {
    permissions = {};
    for (const { feature_id } of AXES) {
      permissions[feature_id] =
        derivedPermissions[feature_id] === true && options.featurePermissions[feature_id] === true;
    }
  }
  const pselfCheck = permissionEval.checks.find((c) => c.id === "pself") ?? null;

  const ageContext = deriveAgeContext(birthInput.birth_date, birthInput.reference_datetime);
  const derivedContext = { age_years: ageContext.age_years, age_stage_id: ageContext.age_stage_id };
  const ruleRef = { rule_set_id: BASIC_RULE_SET_ID, version: "1" };
  const resultId = resultIdFor(birthInput.birth_date, birthInput.reference_datetime);

  // 表示材料（裁定 EVP-461 §4.4）：計算結果の公開可否と個別解釈の公開可否を
  // 別々に判定する。統合の許可とは独立の判定である。
  const individualResults = [];
  for (const { feature_id, system_id } of AXES) {
    const p = provenance.get(feature_id);
    const cr = p.cr;
    if (p.reason_code !== null || !cr || cr.value === null || cr.value_kind === "NONE") continue;
    const calcEval = evaluateAction({
      action: "publish_calculation",
      systemId: system_id,
      featureId: feature_id,
      registry,
    });
    // 個別解釈も、実際に使用する規則を検査対象とする（R463-1）。
    const interpEval = evaluateAction({
      action: "publish_interpretation",
      systemId: system_id,
      featureId: feature_id,
      usedRules: usedRulesByFeature[feature_id] ?? [],
      registry,
    });
    individualResults.push({
      calculation_result: cr,
      present_calculation: calcEval.allowed,
      // 必要規則集合が不完全な要素は、個別解釈も許可しない（R464-2）。
      present_interpretation:
        interpEval.allowed && !ruleSetProblemsByFeature.has(feature_id),
    });
  }
  const permittedIndividualResults = individualResults
    .filter((i) => i.present_calculation)
    .map((i) => i.calculation_result);

  // 成立判定（正誤表 §4.1：三軸すべての計算結果と許可が揃う場合に限り成立）。
  const reasons = [];
  for (const { feature_id } of AXES) {
    const p = provenance.get(feature_id);
    const cr = p.cr;
    if (p.reason_code !== null) {
      reasons.push({ feature_id, reason_code: p.reason_code, detail: p.detail });
    } else if (!cr || cr.value === null || cr.value_kind === "NONE") {
      reasons.push({
        feature_id,
        reason_code: "calculation_unavailable",
        detail: "計算結果が取得できない、または値なし（NONE）である",
      });
    } else if (permissions[feature_id] !== true) {
      reasons.push({
        feature_id,
        reason_code: "permission_denied",
        detail: "その要素の統合が許可されていない（実効許可が明示的に「許可」でない）",
      });
    }
  }

  // Pself（R462-1）：紋譜命術自身の許可も成立条件である。
  if (pselfCheck && !pselfCheck.passed) {
    reasons.push({
      feature_id: null,
      reason_code: pselfCheck.reason_code ?? "permission_denied",
      detail: `紋譜命術自身の許可条件（Pself）を満たさない: ${pselfCheck.detail}`,
    });
  }

  // 適用候補の競合解決規則の許可（R463-1）：実際に適用される規則が禁止されて
  // いれば、その規則を適用済みとして固有結果に記録することはできない。
  for (const entry of permissionEval.extra_rules) {
    if (!entry.allowed) {
      reasons.push({
        feature_id: null,
        reason_code: entry.reason_code ?? "permission_denied",
        detail: `基本式が適用する競合解決規則 ${entry.rule_id} の許可が無い`,
      });
    }
  }

  // 必要規則集合の不整合（R464-2）：欠落・不一致・重複のある要素は材料に
  // できない。例外ではなく、方式Aの不成立理由として保持する。
  for (const { feature_id } of AXES) {
    const problems = ruleSetProblemsByFeature.get(feature_id) ?? [];
    if (problems.length === 0) continue;
    const p = provenance.get(feature_id);
    const cr = p.cr;
    if (p.reason_code !== null || !cr || cr.value === null || cr.value_kind === "NONE") continue;
    for (const problem of problems) {
      reasons.push({
        feature_id,
        reason_code: "rule_set_incomplete",
        detail: `必要規則集合が完全でない: ${problem.detail}`,
      });
    }
  }

  // 使用規則の登録確認（R462-1）：基本式が実際に使用する写像規則（規則目録の
  // 要素→属性の写像）が登録簿に実在しなければ、その要素は材料にできない。
  // 許可検査の対象（登録簿の規則）と使用する規則集合を一致させる。
  for (const { feature_id } of AXES) {
    const p = provenance.get(feature_id);
    const cr = p.cr;
    if (p.reason_code !== null || !cr || cr.value === null || cr.value_kind === "NONE") continue;
    const elementKey = feature_id === "life_path" ? String(cr.value) : cr.value;
    for (const rule of ruleCatalog.rules) {
      if (rule.source_feature_id !== feature_id || rule.element_key !== elementKey) continue;
      if (!index.rules.has(rule.rule_id)) {
        reasons.push({
          feature_id,
          reason_code: "rule_not_registered",
          detail: `基本式が使用する解釈規則が登録簿に無い: ${rule.rule_id}`,
        });
      }
    }
  }

  if (reasons.length > 0) {
    // 方式A：不成立として保持し、部分的な基本式は生成しない。
    // 表示材料（individual_results）は不成立理由とともに分離して保持する。
    const ir = checkIntegrationResult({
      schema_version: "1.0",
      result_system_id: MONPU_SYSTEM_ID,
      result_id: resultId,
      adopted_evidence_ids: [],
      excluded: [],
      conflicts: [],
      attribute_tallies: [],
      core_attribute_id: null,
      reinforced_attribute_ids: [],
      derived_context: derivedContext,
      integration_rule_ref: ruleRef,
      independent_basis_count: null,
      completion_status: "not_established",
      basis_certainty: null,
    });
    return {
      ok: true,
      established: false,
      integration_result: ir,
      evidences: [],
      calculation_results: calculationResults,
      not_established_reasons: reasons,
      individual_results: individualResults,
      permitted_individual_results: permittedIndividualResults,
      detail: null,
      registry,
    };
  }

  // 属性変換（M03）と根拠の生成：要素ごとに、写像規則ごとの根拠を作る。
  const evidences = [];
  const elements = [];
  for (const { feature_id, system_id } of AXES) {
    const cr = byFeature.get(feature_id);
    const elementKey = feature_id === "life_path" ? String(cr.value) : cr.value;
    const element = content.element_texts[feature_id][elementKey];
    if (!element) throw new Error(`要素テキストが正本データに無い: ${feature_id}.${elementKey}`);
    elements.push({ role: feature_id, attrs: element.attributes.slice() });
    for (const attributeId of element.attributes) {
      const rule = ruleByKey.get(`${feature_id}:${elementKey}:${attributeId}`);
      if (!rule) throw new Error(`写像規則が目録に無い: ${feature_id}.${elementKey}.${attributeId}`);
      const ev = {
        schema_version: "1.0",
        evidence_id: `${system_id}:${feature_id}:${rule.rule_id}:${attributeId}`,
        source_system_id: system_id,
        source_feature_id: feature_id,
        interpretation_rule_id: rule.rule_id,
        semantic_attribute_id: attributeId,
        semantic_domain_id: null,
        applicability_conditions: [],
        dependency_ids: [{ kind: "feature", id: `${system_id}:${feature_id}` }],
        source_reference: {
          source_name: "年月日紋譜コンテンツデータ（phase1/data/content/content_data.json）",
          edition: content.meta.version,
          locator: `element_texts.${feature_id}.${elementKey}`,
        },
      };
      const v = validateInterpretationEvidence(ev);
      if (!v.ok) throw new Error(`InterpretationEvidence の自己検証に失敗: ${JSON.stringify(v.errors)}`);
      evidences.push(ev);
    }
  }

  // 集計・並び・核・強化（M04・M05・M08）。強化属性が0件でも核は決まる。
  // 集計と競合は、許可検査の前に確定した候補（candidateCounts／candidateConflicts）を
  // そのまま用いる。許可が揃った場合に限り、ここで固有結果として確定する（R463-1）。
  const counts = candidateCounts ?? aggregate(elements);
  const allCodes = Object.keys(counts);
  const sorted = sortAttrs(counts, allCodes);
  const core = sorted[0];
  const second = sorted.length > 1 ? sorted[1] : core;
  const reinforced = sortAttrs(
    counts,
    allCodes.filter((c) => counts[c].count >= 2),
  );

  // 競合の検出と解決（M06・M07）。候補として確定済みのものを用いる。
  const conflictsRaw = candidateConflictsRaw ?? detectConflicts(counts);
  const conflictsDetail = candidateConflicts ?? detailConflicts(conflictsRaw, counts);

  // M09 補完属性：並び順に走査し、核ではなく競合関係にない最初の属性。
  const conflictCodes = new Set(conflictsRaw.flatMap((c) => [c.a, c.b]));
  const complement = sorted.find((c) => c !== core && !conflictCodes.has(c)) ?? null;

  // M11 課題の選定。
  const concern = selectConcern(counts, conflictsRaw, ageContext.age_stage_id);

  // 確実性（改訂補遺 改訂4）：採用した根拠の全てが EXACT の場合のみ exact。
  const basisCertainty = AXES.every(({ feature_id }) => byFeature.get(feature_id).value_kind === "EXACT")
    ? "exact"
    : "conditional";

  const ir = checkIntegrationResult({
    schema_version: "1.0",
    result_system_id: MONPU_SYSTEM_ID,
    result_id: resultId,
    adopted_evidence_ids: evidences.map((e) => e.evidence_id),
    excluded: [],
    conflicts: conflictsDetail.map((c) => ({
      axis_code: c.axis_code,
      attribute_ids: [c.a, c.b],
      resolution_type: c.resolution_type,
      applied_rule_id:
        c.resolution_type === "G_undefined" ? null : CONFLICT_RESOLUTION_RULE_IDS[c.resolution_type],
    })),
    attribute_tallies: sorted.map((code) => ({
      attribute_id: code,
      count: counts[code].count,
      source_feature_ids: counts[code].sources.slice(),
    })),
    core_attribute_id: core,
    reinforced_attribute_ids: reinforced,
    derived_context: derivedContext,
    integration_rule_ref: ruleRef,
    independent_basis_count: null,
    completion_status: "completed",
    basis_certainty: basisCertainty,
  });

  return {
    ok: true,
    established: true,
    integration_result: ir,
    evidences,
    calculation_results: calculationResults,
    not_established_reasons: [],
    individual_results: individualResults,
    registry,
    detail: {
      sorted_attributes: sorted,
      second_attribute_id: second,
      complement_attribute_id: complement,
      conflicts: conflictsDetail,
      concern: { code: concern.code, mode: concern.mode, is_conflict_driven: concern.is_conflict_driven },
      age_years: ageContext.age_years,
      age_stage_id: ageContext.age_stage_id,
    },
  };
}
