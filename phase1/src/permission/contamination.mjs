// P1-07 混入検査：公開ビルドへの未許可データの混入検査（設計書 v2 §3.5）。
//
// 契約：PRIVATE_ONLY の命術・要素については、画面から隠すだけでは不十分であり、
// 未許可のデータ（計算要素の定義・解釈規則・解釈文）を公開ビルドへ含めない。
// 本検査は、ビルド成果物（または成果物に含まれるデータ一式）を受け取り、
// 許可されていない命術・要素・規則の識別子やデータ本体が含まれていないかを検査する。
// 検査は fail-closed とし、判定できない対象は「混入の疑い」として報告する。
import {
  INHERITED_ATTRIBUTE_MAP_RULES,
  INHERITED_CODE_RULES,
  LEVEL_RANK,
  effectivePublicationPermission,
  evaluateAction,
  indexRegistry,
  loadRegistry,
  validateRequiredRuleSet,
} from "./index.mjs";

const INHERITED_CODE_RULE_IDS = new Set(INHERITED_CODE_RULES.map((r) => r.rule_id));
const INHERITED_ATTRIBUTE_MAP_RULE_IDS = new Set(INHERITED_ATTRIBUTE_MAP_RULES.map((r) => r.rule_id));

// 公開ビルドに含めてよい要素（実効公開許可が PRIVATE_ONLY でない要素）の集合。
export function publishableFeatureIds(registry = loadRegistry()) {
  const index = indexRegistry(registry);
  const ids = new Set();
  for (const feature of index.features.values()) {
    const system = index.systems.get(feature.system_id) ?? null;
    if (LEVEL_RANK[effectivePublicationPermission(system, feature, index)] > LEVEL_RANK.PRIVATE_ONLY) {
      ids.add(feature.feature_id);
    }
  }
  return ids;
}

// 解釈用データを含めてよい要素の集合（R462-2：公開段階表の配布データへの適用）。
// 段階表では、解釈用データは実効公開許可が INTERPRETATION_ALLOWED 以上の要素に
// 限る（CALCULATION_ONLY は計算用データのみ可、PRIVATE_ONLY はいずれも不可）。
export function interpretableFeatureIds(registry = loadRegistry()) {
  const index = indexRegistry(registry);
  const ids = new Set();
  for (const feature of index.features.values()) {
    const system = index.systems.get(feature.system_id) ?? null;
    if (
      LEVEL_RANK[effectivePublicationPermission(system, feature, index)] >=
      LEVEL_RANK.INTERPRETATION_ALLOWED
    ) {
      ids.add(feature.feature_id);
    }
  }
  return ids;
}

// 公開上限が PRIVATE_ONLY の命術（その識別子・データは成果物に現れてはならない）。
export function privateOnlySystemIds(registry = loadRegistry()) {
  const index = indexRegistry(registry);
  const ids = [];
  for (const system of index.systems.values()) {
    if ((system.publication_cap ?? "PRIVATE_ONLY") === "PRIVATE_ONLY") ids.push(system.system_id);
  }
  return ids.sort();
}

/**
 * データ本体（JSON として読み込める成果物）の混入検査。
 * 判定基準は確定設計の実効許可（登録簿）であり、対象は計算要素・解釈規則・解釈文に及ぶ（R461-2）。
 * 公開段階表は配布データにも適用する（R462-2）：PRIVATE_ONLY は計算用・解釈用の
 * いずれのデータも不可、CALCULATION_ONLY は計算用データのみ可（解釈用データは不可）、
 * INTERPRETATION_ALLOWED 以上は双方可。要素テキスト・解釈規則・属性の解釈文は
 * 解釈用データとして扱い、INTERPRETATION_ALLOWED 未満の要素のものは検出する。
 * - element_texts のキーは、公開可能な要素でなければならない。
 * - 解釈規則レコードは、公開可能な要素のものでなければならず、規則自身の公開許可が
 *   PRIVATE_ONLY であってはならず、所属命術の公開上限が PRIVATE_ONLY であってはならず、
 *   登録簿または継承の明示一覧に許可の根拠がなければならない。
 * - 属性の解釈文（attributes）は、公開可能な要素の写像規則によって生成される属性の
 *   ものでなければならない。
 */
export function inspectDataPayload(name, payload, registry = loadRegistry()) {
  const findings = [];
  const index = indexRegistry(registry);
  const publishable = publishableFeatureIds(registry);
  const interpretable = interpretableFeatureIds(registry);
  if (payload && typeof payload === "object") {
    if (payload.element_texts && typeof payload.element_texts === "object") {
      // 要素テキストは解釈用データである。段階表（R462-2）により、実効公開許可が
      // PRIVATE_ONLY の要素はデータ自体を含められず、CALCULATION_ONLY の要素は
      // 計算用データのみ可で解釈用データは含められない。
      for (const featureId of Object.keys(payload.element_texts)) {
        if (!publishable.has(featureId)) {
          findings.push({
            artifact: name,
            kind: "unpermitted_feature_data",
            identifier: featureId,
            detail: `要素 ${featureId} のデータ本体が成果物に含まれているが、その要素は公開可能でない`,
          });
        } else if (!interpretable.has(featureId)) {
          findings.push({
            artifact: name,
            kind: "interpretation_data_below_level",
            identifier: featureId,
            detail: `要素 ${featureId} の解釈用データ（要素テキスト）が成果物に含まれているが、その要素の実効公開許可は INTERPRETATION_ALLOWED 未満である`,
          });
        }
      }
    }
    const rules = Array.isArray(payload.rules)
      ? payload.rules
      : Array.isArray(payload.interpretation_rules)
        ? payload.interpretation_rules
        : [];
    // 属性 → 生成元の要素（登録簿の規則と、成果物に含まれる規則の双方から集める）。
    const attributeFeatures = new Map();
    const noteRule = (rule) => {
      const featureId = rule.source_feature_id ?? rule.feature_id;
      if (featureId && rule.attribute_id) {
        if (!attributeFeatures.has(rule.attribute_id)) attributeFeatures.set(rule.attribute_id, new Set());
        attributeFeatures.get(rule.attribute_id).add(featureId);
      }
    };
    for (const rule of index.rules.values()) noteRule(rule);
    for (const rule of rules) noteRule(rule);
    for (const rule of rules) {
      const featureId = rule.source_feature_id ?? rule.feature_id;
      const ruleId = rule.rule_id ?? null;
      if (featureId && !publishable.has(featureId)) {
        findings.push({
          artifact: name,
          kind: "unpermitted_rule_data",
          identifier: ruleId ?? featureId,
          detail: `解釈規則 ${ruleId ?? "?"} は公開可能でない要素 ${featureId} のものである`,
        });
      }
      if (rule.publication_permission === "PRIVATE_ONLY") {
        findings.push({
          artifact: name,
          kind: "private_only_rule_data",
          identifier: ruleId ?? featureId ?? "?",
          detail: `解釈規則 ${ruleId ?? "?"} は公開許可が PRIVATE_ONLY であり、成果物に含めることはできない`,
        });
      }
      const systemId = rule.system_id ?? rule.source_system_id;
      const system = systemId ? index.systems.get(systemId) : null;
      if (system && (system.publication_cap ?? "PRIVATE_ONLY") === "PRIVATE_ONLY") {
        findings.push({
          artifact: name,
          kind: "private_only_system_rule_data",
          identifier: ruleId ?? systemId,
          detail: `解釈規則 ${ruleId ?? "?"} は公開上限が PRIVATE_ONLY の命術 ${systemId} のものである`,
        });
      }
      // 解釈規則そのものも解釈用データである（R462-2）：所属要素の実効公開許可が
      // INTERPRETATION_ALLOWED 未満であれば、配布データに含めることはできない。
      if (featureId && publishable.has(featureId) && !interpretable.has(featureId)) {
        findings.push({
          artifact: name,
          kind: "interpretation_rule_below_level",
          identifier: ruleId ?? featureId,
          detail: `解釈規則 ${ruleId ?? "?"} は要素 ${featureId} のものであるが、その要素の実効公開許可は INTERPRETATION_ALLOWED 未満である`,
        });
      }
      if (
        ruleId &&
        !index.rules.has(ruleId) &&
        !INHERITED_CODE_RULE_IDS.has(ruleId) &&
        !INHERITED_ATTRIBUTE_MAP_RULE_IDS.has(ruleId)
      ) {
        findings.push({
          artifact: name,
          kind: "rule_without_permission_basis",
          identifier: ruleId,
          detail: `解釈規則 ${ruleId} は登録簿にも継承の明示一覧にも無く、許可の根拠が無い`,
        });
      }
      // 必要規則の欠落（R464-2）：固定三軸の必要規則が配布データに残っている
      // のに登録簿に無い場合、後段の実効許可検査は対象を欠いて省略されて
      // しまう。欠落は検査の省略ではなく拒否として扱い、ここで検出する。
      const registryRecord = ruleId ? index.rules.get(ruleId) : undefined;
      if (ruleId && !registryRecord && INHERITED_ATTRIBUTE_MAP_RULE_IDS.has(ruleId)) {
        findings.push({
          artifact: name,
          kind: "required_rule_not_registered",
          identifier: ruleId,
          detail: `解釈規則 ${ruleId} は固定三軸の必要規則であるが登録簿に無く、実効許可を判定できないため配布できない`,
        });
      }
      // 実効許可の検査（R463-2）：配布対象の規則は、実行経路と同じ許可判定器
      // （evaluateAction）に使用規則として渡して検査する。ビルド専用の不完全な
      // 判定は持たず、判定規則を実行経路と共有する。これにより、規則自身の
      // 公開段階が PRIVATE_ONLY／CALCULATION_ONLY のもの、権利未確認で継承も
      // 無いもの、登録簿レコードと対応が一致しないものは、全て配布不可となる。
      if (registryRecord && rule.element_key !== undefined && rule.attribute_id !== undefined) {
        const pubDiverged =
          rule.publication_permission !== undefined &&
          rule.publication_permission !== registryRecord.publication_permission;
        const intDiverged =
          rule.integration_permission !== undefined &&
          rule.integration_permission !== registryRecord.integration_permission;
        if (pubDiverged || intDiverged) {
          findings.push({
            artifact: name,
            kind: "rule_record_mismatch",
            identifier: ruleId,
            detail: `解釈規則 ${ruleId} の配布データ側の許可値が登録簿レコードと一致しない`,
          });
        }
        if (systemId && featureId) {
          const ev = evaluateAction({
            action: "participate_integration",
            systemId,
            featureId,
            usedRules: [rule],
            registry,
          });
          if (!ev.allowed) {
            findings.push({
              artifact: name,
              kind: "rule_effective_permission_denied",
              identifier: ruleId,
              detail: `解釈規則 ${ruleId} は実効許可の検査を満たさない（理由: ${ev.reason_codes.join(", ")}）`,
            });
          }
        }
      }
    }
    if (payload.attributes && typeof payload.attributes === "object") {
      // 属性の解釈文は解釈用データである（R462-2）：生成元の要素のうち少なくとも
      // 一つが解釈用データを含められる段階（INTERPRETATION_ALLOWED 以上）でなければ
      // ならない。
      for (const attributeId of Object.keys(payload.attributes)) {
        const features = attributeFeatures.get(attributeId);
        if (!features || ![...features].some((f) => interpretable.has(f))) {
          findings.push({
            artifact: name,
            kind: "unpermitted_interpretation_text",
            identifier: attributeId,
            detail: `属性 ${attributeId} の解釈文が成果物に含まれているが、解釈用データを含められる要素の写像規則によって生成される属性でない`,
          });
        }
      }
    }
  }
  return findings;
}

/**
 * 必要規則集合の照合（R464-2）：固定三軸について凍結正本から要求される
 * 116件の写像を基準とし、登録簿と規則目録の対応を照合する findings を返す。
 * 欠落・不一致・重複があれば配布データ全体の整合性が取れていないものとして
 * 検出し、ビルドは失敗する。照合そのものは validateRequiredRuleSet
 * （permission/index.mjs）が担い、実行経路（基本式）と基準を共有する。
 */
export function inspectRequiredRuleSet(registry, catalog) {
  const { problems } = validateRequiredRuleSet(registry, catalog);
  return problems.map((p) => ({
    artifact: "required rule set (registry x catalog)",
    kind: p.kind,
    identifier: p.rule_id,
    detail: p.detail,
  }));
}

/**
 * テキスト成果物（ビルド済みスクリプト・HTML 等）の混入検査。
 * PRIVATE_ONLY の命術の識別子が成果物の文字列に現れてはならない。
 * あわせて、登録簿に無い（＝許可の根拠が無い）命術らしき識別子の混入は検査対象外とし、
 * 本検査は登録簿に基づく識別子のみを対象とする（本文中の偶然の一致を避けるため、
 * 識別子は引用符・区切りで囲まれた形での出現を数える）。
 */
export function inspectTextArtifact(name, text, registry = loadRegistry()) {
  const findings = [];
  for (const systemId of privateOnlySystemIds(registry)) {
    const patterns = [`"${systemId}"`, `'${systemId}'`, `\`${systemId}\``, `:${systemId}:`, `.${systemId}.`];
    if (patterns.some((p) => text.includes(p))) {
      findings.push({
        artifact: name,
        kind: "private_only_system_reference",
        identifier: systemId,
        detail: `PRIVATE_ONLY の命術 ${systemId} の識別子が成果物に含まれている`,
      });
    }
  }
  return findings;
}

/**
 * 成果物一式の混入検査。files は {name, text?, payload?} の配列。
 * 戻り値 {ok, findings}。findings が空でない場合は公開ビルドとして不合格とする。
 */
export function inspectArtifacts(files, registry = loadRegistry()) {
  const findings = [];
  for (const f of files) {
    if (f.payload !== undefined) findings.push(...inspectDataPayload(f.name, f.payload, registry));
    if (typeof f.text === "string") findings.push(...inspectTextArtifact(f.name, f.text, registry));
  }
  return { ok: findings.length === 0, findings };
}
