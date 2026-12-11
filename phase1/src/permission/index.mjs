// P1-07 許可判定の実装：二段階の許可モデルと実効許可の導出。
//
// 正本：
// - 設計書 v2 §3.1（命術単位の公開上限と要素単位の許可の二段階）、§3.4（初期値）、
//   §3.5（公開ビルドへの混入禁止。検査は contamination.mjs）
// - 設計補遺（初版）補遺1（実効許可の導出規則）：§1.1 実効公開許可＝min(命術の上限, 要素の公開許可)、
//   §1.2 行為ごとの実効判定（全条件の AND）、§1.3 継承の例外は自動継承されない、
//   §1.4 内部依存要素の扱い、§1.6 設定ミスの判定例
// - 改訂補遺 改訂1：§1.2 統合参加条件への条件3b（規則自身の統合許可）の追加、
//   §1.3 継承範囲の明示（競合解決規則・文章生成規則を含む）、
//   §1.4 紋譜命術の許可条件 Pmonpu ＝ Pself ∧ ⋀[e ∈ Eused] Pe
// - 設計補遺（初版）補遺3 §3.1：互換モードの統合参加の状態判定表（条件5）
//
// 導出の原則：許可は保存された真偽値ではなく、正本状態（登録簿）から都度導出する。
// 一つでも条件を満たさない行為は拒否し、理由コードを返す（fail-closed）。
// 未登録の命術・要素・規則は、初期値（PRIVATE_ONLY／統合禁止・継承なし）として扱う。
import { readFileSync } from "node:fs";
import path from "node:path";
import { fileURLToPath } from "node:url";
import { PUBLICATION_LEVELS } from "../contracts/index.mjs";
import { INHERITED_ATTRIBUTE_MAP_RULES } from "./inherited_attribute_map_rules.mjs";

export { PUBLICATION_LEVELS };
export { INHERITED_ATTRIBUTE_MAP_RULES };

// 属性写像規則レコードの内容を、正規化した JSON 文字列で表す
// （継承一覧 INHERITED_ATTRIBUTE_MAP_RULES の content との照合に用いる）。
const ATTRIBUTE_MAP_CONTENT_FIELDS = [
  "rule_id",
  "system_id",
  "feature_id",
  "element_key",
  "attribute_id",
  "publication_permission",
  "integration_permission",
];
export function attributeMapRuleContent(record) {
  if (!record || typeof record !== "object") return null;
  const normalized = {};
  for (const field of ATTRIBUTE_MAP_CONTENT_FIELDS) normalized[field] = record[field] ?? null;
  return JSON.stringify(normalized);
}

// 規則レコードの識別項目を正規化する。登録簿側は system_id / feature_id、
// 規則目録（実際に使用する規則）側は source_system_id / source_feature_id を使う。
export function ruleIdentity(record) {
  if (!record || typeof record !== "object") return null;
  return {
    rule_id: record.rule_id ?? null,
    system_id: record.system_id ?? record.source_system_id ?? null,
    feature_id: record.feature_id ?? record.source_feature_id ?? null,
    element_key: record.element_key ?? null,
    attribute_id: record.attribute_id ?? null,
  };
}

const RULE_IDENTITY_FIELDS = ["rule_id", "system_id", "feature_id", "element_key", "attribute_id"];

// 登録簿レコードと使用規則の対応照合（R463-1）：許可判定器が調べる規則と
// 実際に使用する規則が同一であることを、識別項目（命術・要素・要素キー・属性）の
// 全一致で確認する。不一致の項目名の一覧を返す（空なら対応は一致）。
export function ruleCorrespondenceMismatch(registryRecord, usedRule) {
  const a = ruleIdentity(registryRecord);
  const b = ruleIdentity(usedRule);
  if (!a || !b) return ["record"];
  return RULE_IDENTITY_FIELDS.filter((f) => a[f] !== b[f]);
}

export const LEVEL_RANK = Object.fromEntries(PUBLICATION_LEVELS.map((lv, i) => [lv, i]));

export const ACTIONS = ["publish_calculation", "publish_interpretation", "participate_integration"];

// 継承（既存公開範囲）の対象となる計算要素は、初期許可の3要素に限る
// （補遺（初版）補遺1 §1.3、設計書 v2 §3.4）。新しい要素には自動的には及ばない。
export const INHERITED_FEATURE_IDS = ["life_path", "sun_sign", "twelve_stage"];

// 継承の対象となる解釈規則の範囲（改訂補遺 改訂1 §1.3）は、
// (a) 凍結正本から確認済みの属性写像規則116件の明示一覧
//     （inherited_attribute_map_rules.mjs。規則 ID・版・内容との対応を保持）と、
// (b) 下記のコード規則の明示的な許可一覧で管理する。
// 接頭辞による自動継承は行わない（R461-2）: 一覧に無い規則 ID は、接頭辞が
// 一致しても継承の対象にならず、未登録として拒否される。
// 属性写像規則については、登録簿へ新しい規則 ID を追加しても継承は得られず、
// 登録簿側のレコード内容が一覧の content と異なる場合も継承は得られない
// （R462-2：継承範囲の固定）。
// 類型E（補償）・補助軸は実装されていないため継承対象に含めない。
export const INHERITED_CODE_RULES = [
  { rule_id: "monpu.basic.conflict_resolution.d_stage_separation", rule_set_id: "monpu.basic.v1", version: "1" },
  { rule_id: "monpu.basic.conflict_resolution.c_condition_switch", rule_set_id: "monpu.basic.v1", version: "1" },
  { rule_id: "monpu.basic.conflict_resolution.f_priority", rule_set_id: "monpu.basic.v1", version: "1" },
  { rule_id: "monpu.basic.narrative.intro", rule_set_id: "monpu.basic.v1", version: "1" },
  { rule_id: "monpu.basic.narrative.persona", rule_set_id: "monpu.basic.v1", version: "1" },
  { rule_id: "monpu.basic.narrative.past", rule_set_id: "monpu.basic.v1", version: "1" },
  { rule_id: "monpu.basic.narrative.present", rule_set_id: "monpu.basic.v1", version: "1" },
  { rule_id: "monpu.basic.narrative.future", rule_set_id: "monpu.basic.v1", version: "1" },
  { rule_id: "monpu.basic.narrative.concern", rule_set_id: "monpu.basic.v1", version: "1" },
  { rule_id: "monpu.basic.narrative.remedy", rule_set_id: "monpu.basic.v1", version: "1" },
  { rule_id: "monpu.basic.narrative.closing", rule_set_id: "monpu.basic.v1", version: "1" },
];
const INHERITED_CODE_RULE_IDS = new Set(INHERITED_CODE_RULES.map((r) => r.rule_id));

// 補遺3 §3.1 の判定表：互換モードで統合参加が可能な要素と、その計算状態・値の由来。
// 表に無い要素（内部依存要素を含む）は統合参加の対象外である。
export const COMPAT_INTEGRATION_STATES = {
  life_path: { calculation_status: "CONFIRMED", value_kind: "EXACT" },
  sun_sign: { calculation_status: "CONDITIONAL", value_kind: "REPRESENTATIVE" },
  twelve_stage: { calculation_status: "CONDITIONAL", value_kind: "REPRESENTATIVE" },
};

const registryPath = path.resolve(
  path.dirname(fileURLToPath(import.meta.url)),
  "..",
  "..",
  "data",
  "registry.json",
);

let cachedRegistry = null;
export function loadRegistry() {
  if (!cachedRegistry) cachedRegistry = JSON.parse(readFileSync(registryPath, "utf8"));
  return cachedRegistry;
}

const INHERITED_ATTRIBUTE_MAP_BY_ID = new Map(
  INHERITED_ATTRIBUTE_MAP_RULES.map((r) => [r.rule_id, r]),
);

// 属性写像規則の継承判定（R462-2）：凍結した明示一覧に含まれる規則 ID であり、
// かつ登録簿側のレコード内容が一覧の content と一致する場合に限り継承の対象とする。
// 登録簿の文脈（index）が無い場合は、一覧への収録だけをもって判定する。
export function isInheritedAttributeMapRule(ruleId, index = null) {
  const entry = INHERITED_ATTRIBUTE_MAP_BY_ID.get(ruleId);
  if (!entry) return false;
  if (index === null) return true;
  const record = index.rules.get(ruleId);
  if (!record) return false;
  return attributeMapRuleContent(record) === entry.content;
}

export function isInheritedRule(ruleId, index = null) {
  if (typeof ruleId !== "string") return false;
  if (INHERITED_CODE_RULE_IDS.has(ruleId)) return true;
  return isInheritedAttributeMapRule(ruleId, index);
}

// 登録簿から命術・要素・規則のレコードを引くための索引を作る。
// 呼び出し側が合成した登録簿（設定ミスの判定例など）でも同じ形で使える。
export function indexRegistry(registry) {
  return {
    systems: new Map((registry.systems ?? []).map((s) => [s.system_id, s])),
    features: new Map((registry.features ?? []).map((f) => [f.feature_id, f])),
    rules: new Map((registry.interpretation_rules ?? []).map((r) => [r.rule_id, r])),
    defaultFeature: registry.default_feature_permission ?? {
      publication_permission: "PRIVATE_ONLY",
      integration_permission: "prohibited",
    },
  };
}

// 規則の許可レコードを解決する。登録簿に個別レコードが無いコード規則
// （競合解決規則・文章生成規則）は、明示的な許可一覧 INHERITED_CODE_RULES に
// 含まれる場合に限り、改訂補遺 改訂1 §1.3 の継承範囲として
// INTEGRATION_ALLOWED／統合許可のレコードを合成する。それ以外は未登録（null）。
export function resolveRuleRecord(index, ruleId) {
  const rec = index.rules.get(ruleId);
  if (rec) return rec;
  const code = INHERITED_CODE_RULES.find((r) => r.rule_id === ruleId);
  if (code) {
    return {
      rule_id: ruleId,
      system_id: "monpu",
      publication_permission: "INTEGRATION_ALLOWED",
      integration_permission: "allowed",
      basis: `改訂補遺 改訂1 §1.3 の継承範囲（明示的な許可一覧 INHERITED_CODE_RULES、規則セット ${code.rule_set_id}・版 ${code.version}）`,
    };
  }
  return null;
}

// §1.1：実効公開許可 ＝ 命術単位の公開上限と要素の公開許可のうち小さい方。
// 要素レコードが無い場合は初期値（PRIVATE_ONLY）を用いるため、上限を超えることはない。
export function effectivePublicationPermission(systemRecord, featureRecord, index) {
  if (!systemRecord) return "PRIVATE_ONLY";
  const cap = systemRecord.publication_cap ?? "PRIVATE_ONLY";
  const featureLevel = (featureRecord ?? index?.defaultFeature ?? {}).publication_permission ?? "PRIVATE_ONLY";
  return LEVEL_RANK[cap] <= LEVEL_RANK[featureLevel] ? cap : featureLevel;
}

// 権利条件（補遺1 §1.2 の各行為共通）：権利確認状態が VERIFIED であるか、
// 既存公開範囲の継承の対象であること。権利未確認の新規公開は行わない。
function rightsCheck(systemRecord, { inheritance }) {
  if (!systemRecord) return { passed: false, detail: "命術が登録されていない" };
  if (systemRecord.rights_status === "VERIFIED") {
    return { passed: true, detail: "権利確認状態が VERIFIED である" };
  }
  if (inheritance) {
    return { passed: true, detail: "既存公開範囲の継承の対象である（権利確認状態は UNVERIFIED のまま）" };
  }
  return { passed: false, detail: "権利確認状態が VERIFIED でなく、継承の対象でもない" };
}

// 規則1件についての権利条件。規則の所属命術の権利状態で判定し、
// 継承は規則 ID が継承範囲に含まれる場合に限る。
function ruleRightsCheck(index, ruleRecord) {
  const systemRecord = index.systems.get(ruleRecord.system_id) ?? null;
  return rightsCheck(systemRecord, { inheritance: isInheritedRule(ruleRecord.rule_id, index) });
}

/**
 * 行為ごとの実効判定（補遺1 §1.2＋改訂補遺 改訂1 §1.2）。全条件の AND。
 *
 * @param action "publish_calculation" | "publish_interpretation" | "participate_integration"
 * @param systemId 対象の命術 ID（未登録なら全て拒否）
 * @param featureId 対象の計算要素 ID（省略時は初期値の要素として扱う）
 * @param ruleIds その行為に使用する解釈規則の ID 群（省略時は空）
 * @param usedRules 実際に使用する解釈規則のレコード群（規則目録側）。渡された場合は
 *   こちらを検査対象とし、各規則について登録簿レコードとの識別項目の対応まで
 *   照合する（R463-1：判定器が調べる規則と実際に使用する規則を一致させる）。
 *   許可の値は登録簿レコードを正とする。
 * @param calculationResult 条件5（入力状態）の検査対象。渡された場合にのみ検査する
 * @param registry 登録簿（省略時は正本の登録簿）
 * @returns {allowed, action, reason_codes, checks: [{id, passed, detail}]}
 */
export function evaluateAction({
  action,
  systemId,
  featureId = null,
  ruleIds = [],
  usedRules = null,
  calculationResult = undefined,
  registry = loadRegistry(),
}) {
  const index = indexRegistry(registry);
  const checks = [];
  const deny = (id, code, detail) => checks.push({ id, passed: false, reason_code: code, detail });
  const pass = (id, detail) => checks.push({ id, passed: true, detail });

  const systemRecord = index.systems.get(systemId) ?? null;
  const featureRecord = featureId ? (index.features.get(featureId) ?? null) : null;
  const inheritance = featureId ? INHERITED_FEATURE_IDS.includes(featureId) : false;

  if (!systemRecord) {
    deny("system_registered", "system_not_registered", `命術が登録簿に無い: ${systemId}`);
    return finish(action, checks);
  }
  pass("system_registered", `命術 ${systemId} は登録されている`);

  const effective = effectivePublicationPermission(systemRecord, featureRecord, index);

  // 規則レコードの解決（未登録の規則は利用しない＝拒否）。
  // usedRules が渡された場合は、実際に使用する規則を検査対象とし、登録簿に
  // 実在することに加えて識別項目の対応（命術・要素・要素キー・属性）まで照合する。
  // 対応がずれた規則は、判定器が調べた規則と使用する規則が異なるものとして拒否する。
  const ruleRecords = [];
  let rulesResolved = true;
  if (usedRules !== null) {
    for (const used of usedRules) {
      const rec = index.rules.get(used?.rule_id);
      if (!rec) {
        rulesResolved = false;
        deny("rules_registered", "rule_not_registered", `解釈規則が登録されていない: ${used?.rule_id}`);
        continue;
      }
      const mismatch = ruleCorrespondenceMismatch(rec, used);
      if (mismatch.length > 0) {
        rulesResolved = false;
        deny(
          "rule_correspondence",
          "rule_record_mismatch",
          `解釈規則 ${used.rule_id} の登録簿レコードと使用規則の対応が一致しない（項目: ${mismatch.join(", ")}）`,
        );
        continue;
      }
      ruleRecords.push(rec);
    }
  } else {
    for (const ruleId of ruleIds) {
      const rec = resolveRuleRecord(index, ruleId);
      if (!rec) {
        rulesResolved = false;
        deny("rules_registered", "rule_not_registered", `解釈規則が登録されていない: ${ruleId}`);
      } else {
        ruleRecords.push(rec);
      }
    }
  }
  if (rulesResolved) pass("rules_registered", `解釈規則 ${ruleRecords.length} 件は全て登録されている`);

  const rights = rightsCheck(systemRecord, { inheritance });

  if (action === "publish_calculation") {
    if (LEVEL_RANK[effective] >= LEVEL_RANK.CALCULATION_ONLY) {
      pass("effective_level", `実効公開許可 ${effective} は CALCULATION_ONLY 以上`);
    } else {
      deny("effective_level", "effective_level_below_calculation_only", `実効公開許可 ${effective} は CALCULATION_ONLY 未満`);
    }
    if (rights.passed) pass("rights", rights.detail);
    else deny("rights", "rights_unverified", rights.detail);
    return finish(action, checks);
  }

  if (action === "publish_interpretation") {
    if (LEVEL_RANK[effective] >= LEVEL_RANK.INTERPRETATION_ALLOWED) {
      pass("effective_level", `実効公開許可 ${effective} は INTERPRETATION_ALLOWED 以上`);
    } else {
      deny("effective_level", "effective_level_below_interpretation_allowed", `実効公開許可 ${effective} は INTERPRETATION_ALLOWED 未満`);
    }
    const badRules = ruleRecords.filter(
      (r) => LEVEL_RANK[r.publication_permission ?? "PRIVATE_ONLY"] < LEVEL_RANK.INTERPRETATION_ALLOWED,
    );
    if (badRules.length === 0) {
      pass("rule_publication", "使用する解釈規則は全て INTERPRETATION_ALLOWED 以上");
    } else {
      deny(
        "rule_publication",
        "rule_publication_below_interpretation_allowed",
        `INTERPRETATION_ALLOWED 未満の解釈規則: ${badRules.map((r) => r.rule_id).join(", ")}`,
      );
    }
    if (rights.passed) pass("rights", rights.detail);
    else deny("rights", "rights_unverified", rights.detail);
    // 規則側の権利条件（R464-1）：個別解釈の公開にも、統合参加と同じく、
    // 使用する全規則自身の権利条件（ruleRightsCheck）を適用する。
    // 要素側の権利条件（継承は要素単位）が通っても、規則が継承資格を失って
    // いれば、その規則による解釈は公開しない。
    const badRuleRights = ruleRecords.filter((r) => !ruleRightsCheck(index, r).passed);
    if (badRuleRights.length === 0) {
      pass("rule_rights", "使用する解釈規則の権利条件は全て満たす");
    } else {
      deny(
        "rule_rights",
        "rights_unverified",
        `権利条件を満たさない解釈規則: ${badRuleRights.map((r) => r.rule_id).join(", ")}`,
      );
    }
    return finish(action, checks);
  }

  if (action === "participate_integration") {
    // 条件1：実効公開許可が INTEGRATION_ALLOWED であること。
    if (effective === "INTEGRATION_ALLOWED") {
      pass("effective_level", "実効公開許可は INTEGRATION_ALLOWED");
    } else {
      deny("effective_level", "effective_level_not_integration_allowed", `実効公開許可 ${effective} は INTEGRATION_ALLOWED でない`);
    }
    // 条件2：要素の統合許可が明示的に「許可」であること。
    const integrationPermission = (featureRecord ?? index.defaultFeature).integration_permission;
    if (integrationPermission === "allowed") {
      pass("feature_integration", "要素の統合許可は明示的に「許可」");
    } else {
      deny("feature_integration", "feature_integration_not_allowed", "要素の統合許可が明示的な「許可」でない");
    }
    // 条件3：使用する解釈規則の公開許可が INTEGRATION_ALLOWED であること。
    const badPub = ruleRecords.filter((r) => r.publication_permission !== "INTEGRATION_ALLOWED");
    if (badPub.length === 0) {
      pass("rule_publication", "使用する解釈規則は全て INTEGRATION_ALLOWED");
    } else {
      deny(
        "rule_publication",
        "rule_publication_not_integration_allowed",
        `公開許可が INTEGRATION_ALLOWED でない解釈規則: ${badPub.map((r) => r.rule_id).join(", ")}`,
      );
    }
    // 条件3b（改訂補遺 改訂1）：規則自身の統合許可が明示的に「許可」であること。
    const badInt = ruleRecords.filter((r) => r.integration_permission !== "allowed");
    if (badInt.length === 0) {
      pass("rule_integration", "使用する解釈規則は全て統合許可が明示的に「許可」");
    } else {
      deny(
        "rule_integration",
        "rule_integration_not_allowed",
        `統合許可が明示的な「許可」でない解釈規則: ${badInt.map((r) => r.rule_id).join(", ")}`,
      );
    }
    // 条件4：権利条件。
    if (rights.passed) pass("rights", rights.detail);
    else deny("rights", "rights_unverified", rights.detail);
    // 規則側の権利条件（規則の所属命術についても同じ条件を課す）。
    const badRuleRights = ruleRecords.filter((r) => !ruleRightsCheck(index, r).passed);
    if (badRuleRights.length === 0) {
      pass("rule_rights", "使用する解釈規則の権利条件は全て満たす");
    } else {
      deny(
        "rule_rights",
        "rights_unverified",
        `権利条件を満たさない解釈規則: ${badRuleRights.map((r) => r.rule_id).join(", ")}`,
      );
    }
    // 条件5：入力状態（補遺3 の判定表）。計算結果が渡された場合にのみ検査する。
    if (calculationResult !== undefined) {
      const expected = featureId ? COMPAT_INTEGRATION_STATES[featureId] : undefined;
      const ok =
        expected !== undefined &&
        calculationResult !== null &&
        calculationResult.source_system_id === systemId &&
        calculationResult.source_feature_id === featureId &&
        calculationResult.value !== null &&
        calculationResult.value_kind === expected.value_kind &&
        calculationResult.calculation_status === expected.calculation_status;
      if (ok) {
        pass("input_state", "計算結果は補遺3 の判定表で「統合可」とされた状態である");
      } else {
        deny(
          "input_state",
          "input_state_not_integrable",
          "計算結果が補遺3 の判定表の統合参加条件を満たさない（対象外の要素・値なし・状態不一致）",
        );
      }
    }
    return finish(action, checks);
  }

  throw new Error(`未知の行為: ${action}`);
}

function finish(action, checks) {
  const failed = checks.filter((c) => !c.passed);
  return {
    allowed: failed.length === 0,
    action,
    reason_codes: [...new Set(failed.map((c) => c.reason_code))],
    checks,
  };
}

// 要素の属性写像規則（その要素の実際の値に対応するもの）の ID 群を返す。
// 要素キーは life_path では値の文字列化、その他は値そのもの（計算結果の値の規則）。
export function attributeMapRuleIds(index, featureId, elementKey) {
  const ids = [];
  for (const rec of index.rules.values()) {
    if (rec.feature_id === featureId && rec.element_key === elementKey) ids.push(rec.rule_id);
  }
  return ids.sort();
}

function elementKeyFor(featureId, calculationResult) {
  if (!calculationResult || calculationResult.value === null) return null;
  return featureId === "life_path" ? String(calculationResult.value) : calculationResult.value;
}

const AXIS_FEATURES = [
  { feature_id: "life_path", system_id: "numerology" },
  { feature_id: "sun_sign", system_id: "western" },
  { feature_id: "twelve_stage", system_id: "four_pillars" },
];

/**
 * 基本式の成立判定に使う実効許可を、接口の形（{ [feature_id]: boolean }）で導出する。
 * 各要素について「統合に参加できる」（属性写像規則・計算状態を含む全条件の AND）を
 * 判定し、その結果だけを基本式（P1-06）へ渡す。
 * usedRulesByFeature が渡された要素については、登録簿から逆引きした規則ではなく
 * 実際に使用する規則（規則目録側のレコード）を検査対象とする（R463-1）。
 */
export function deriveFeaturePermissions({
  calculationResults = [],
  registry = loadRegistry(),
  usedRulesByFeature = null,
} = {}) {
  const index = indexRegistry(registry);
  const byFeature = new Map(calculationResults.map((cr) => [cr.source_feature_id, cr]));
  const feature_permissions = {};
  const details = {};
  for (const { feature_id, system_id } of AXIS_FEATURES) {
    const cr = byFeature.get(feature_id) ?? null;
    const used = usedRulesByFeature ? usedRulesByFeature[feature_id] : undefined;
    const ev =
      used !== undefined
        ? evaluateAction({
            action: "participate_integration",
            systemId: system_id,
            featureId: feature_id,
            usedRules: used,
            calculationResult: cr,
            registry,
          })
        : evaluateAction({
            action: "participate_integration",
            systemId: system_id,
            featureId: feature_id,
            ruleIds: attributeMapRuleIds(index, feature_id, elementKeyFor(feature_id, cr)),
            calculationResult: cr,
            registry,
          });
    feature_permissions[feature_id] = ev.allowed;
    details[feature_id] = ev;
  }
  return { feature_permissions, details };
}

/**
 * 紋譜命術の許可条件 Pmonpu（改訂補遺 改訂1 §1.4）の判定。
 * Pmonpu ＝ Pself ∧ ⋀[e ∈ Eused] Pe であり、Pe は各由来要素の
 * 「統合に参加できる」かつ「個別解釈を公開できる」（使用規則を含む）。
 * 紋譜命術自身の権利条件は、既存の三軸統合の公開実績の継承範囲
 * （登録簿の monpu.publication_cap_note）として扱う。
 *
 * @param extraRuleIds 基本式の提示に追加で使用する規則（競合解決規則・文章生成規則など）
 * @param usedRulesByFeature 要素ごとに実際に使用する規則のレコード群（規則目録側）。
 *   渡された要素については、統合参加と個別解釈の双方で使用規則を検査対象とする。
 */
export function evaluateMonpuBasicPermissions({
  calculationResults = [],
  extraRuleIds = [],
  registry = loadRegistry(),
  usedRulesByFeature = null,
} = {}) {
  const index = indexRegistry(registry);
  const { feature_permissions, details } = deriveFeaturePermissions({
    calculationResults,
    registry,
    usedRulesByFeature,
  });
  const byFeature = new Map(calculationResults.map((cr) => [cr.source_feature_id, cr]));
  const reason_codes = new Set();
  const checks = [];

  // Pself：紋譜命術自身の公開許可（上限 INTEGRATION_ALLOWED）と権利条件。
  const monpu = index.systems.get("monpu") ?? null;
  if (!monpu) {
    checks.push({ id: "pself", passed: false, reason_code: "system_not_registered", detail: "紋譜命術が登録されていない" });
    reason_codes.add("system_not_registered");
  } else {
    const levelOk = monpu.publication_cap === "INTEGRATION_ALLOWED";
    const rights = rightsCheck(monpu, { inheritance: true });
    const ok = levelOk && rights.passed;
    checks.push({
      id: "pself",
      passed: ok,
      ...(ok ? {} : { reason_code: !levelOk ? "effective_level_not_integration_allowed" : "rights_unverified" }),
      detail: `紋譜命術自身の上限 ${monpu.publication_cap}／${rights.detail}`,
    });
    if (!levelOk) reason_codes.add("effective_level_not_integration_allowed");
    if (!rights.passed) reason_codes.add("rights_unverified");
  }

  // Pe：由来要素ごとに、統合参加（deriveFeaturePermissions で判定済み）に加えて
  // 個別解釈の公開（使用する属性写像規則を含む）も必要とする。
  const per_feature = {};
  for (const { feature_id, system_id } of AXIS_FEATURES) {
    const cr = byFeature.get(feature_id) ?? null;
    const used = usedRulesByFeature ? usedRulesByFeature[feature_id] : undefined;
    const interpretation =
      used !== undefined
        ? evaluateAction({
            action: "publish_interpretation",
            systemId: system_id,
            featureId: feature_id,
            usedRules: used,
            registry,
          })
        : evaluateAction({
            action: "publish_interpretation",
            systemId: system_id,
            featureId: feature_id,
            ruleIds: attributeMapRuleIds(index, feature_id, elementKeyFor(feature_id, cr)),
            registry,
          });
    const integrationOk = feature_permissions[feature_id] === true;
    const ok = integrationOk && interpretation.allowed;
    per_feature[feature_id] = { integration: details[feature_id], interpretation, allowed: ok };
    if (!ok) {
      for (const c of [...details[feature_id].reason_codes, ...interpretation.reason_codes]) reason_codes.add(c);
    }
    checks.push({
      id: `element:${feature_id}`,
      passed: ok,
      detail: `統合参加 ${integrationOk ? "可" : "不可"}／個別解釈の公開 ${interpretation.allowed ? "可" : "不可"}`,
    });
  }

  // 追加規則（競合解決規則・文章生成規則）：紋譜命術の規則として、
  // 公開許可 INTEGRATION_ALLOWED・規則自身の統合許可・権利条件を全て満たすこと。
  const extra = [];
  for (const ruleId of extraRuleIds) {
    const rec = resolveRuleRecord(index, ruleId);
    if (!rec) {
      extra.push({ rule_id: ruleId, allowed: false, reason_code: "rule_not_registered" });
      reason_codes.add("rule_not_registered");
      continue;
    }
    const pubOk = rec.publication_permission === "INTEGRATION_ALLOWED";
    const intOk = rec.integration_permission === "allowed";
    const rights = ruleRightsCheck(index, rec);
    const ok = pubOk && intOk && rights.passed;
    extra.push({
      rule_id: ruleId,
      allowed: ok,
      ...(ok
        ? {}
        : {
            reason_code: !pubOk
              ? "rule_publication_not_integration_allowed"
              : !intOk
                ? "rule_integration_not_allowed"
                : "rights_unverified",
          }),
    });
    if (!pubOk) reason_codes.add("rule_publication_not_integration_allowed");
    if (!intOk) reason_codes.add("rule_integration_not_allowed");
    if (!rights.passed) reason_codes.add("rights_unverified");
  }
  checks.push({
    id: "extra_rules",
    passed: extra.every((r) => r.allowed),
    detail: `追加規則 ${extra.length} 件の許可を確認`,
  });

  const presentable = checks.every((c) => c.passed);
  return {
    presentable,
    feature_permissions,
    per_feature,
    extra_rules: extra,
    checks,
    reason_codes: [...reason_codes],
  };
}

/* ===== 固定三軸の必要規則集合の照合（R464-2） =====
 *
 * 彼女の原則：検査対象が欠落している場合は、検査を省略せず拒否する。
 * 許可判定器を複雑化するのではなく、必要な規則集合を先に確定し、不完全な
 * 集合を受理しないことで単純化する。
 *
 * 必要規則集合は、固定三軸（life_path／sun_sign／twelve_stage）について
 * 凍結正本から要求される属性写像116件であり、その固定記録が
 * INHERITED_ATTRIBUTE_MAP_RULES（R462-2 で凍結した明示一覧）である。
 * 照合は件数ではなく対応の一致を見る：必要規則の各々について、登録簿と
 * 規則目録の双方に実在し（欠落は拒否）、重複が無く、識別項目
 * （規則ID・命術・要素・要素キー・属性）が基準・登録簿・目録の三者で
 * 一致することを確認する。登録簿全体を116件に制限するものではない
 * （固定三軸の必要規則についての検査であり、対象外の追加規則は扱わない）。
 * 許可の値（公開段階・統合許可・権利）そのものの判定は、本照合ではなく
 * evaluateAction の実効許可が担う。
 */
export function validateRequiredRuleSet(registry, catalog) {
  const problems = [];
  const regRules = Array.isArray(registry?.interpretation_rules) ? registry.interpretation_rules : [];
  const catRules = Array.isArray(catalog?.rules)
    ? catalog.rules
    : Array.isArray(catalog)
      ? catalog
      : [];
  const byId = (rules) => {
    const map = new Map();
    for (const r of rules) {
      if (!r || typeof r.rule_id !== "string") continue;
      if (!map.has(r.rule_id)) map.set(r.rule_id, []);
      map.get(r.rule_id).push(r);
    }
    return map;
  };
  const regById = byId(regRules);
  const catById = byId(catRules);
  for (const entry of INHERITED_ATTRIBUTE_MAP_RULES) {
    const required = JSON.parse(entry.content);
    const feature_id = required.feature_id ?? null;
    const regList = regById.get(entry.rule_id) ?? [];
    const catList = catById.get(entry.rule_id) ?? [];
    if (regList.length === 0) {
      problems.push({
        kind: "required_rule_missing_in_registry",
        rule_id: entry.rule_id,
        feature_id,
        detail: `必要規則 ${entry.rule_id} が登録簿に無い`,
      });
    }
    if (regList.length > 1) {
      problems.push({
        kind: "required_rule_duplicated_in_registry",
        rule_id: entry.rule_id,
        feature_id,
        detail: `必要規則 ${entry.rule_id} が登録簿に ${regList.length} 件重複している`,
      });
    }
    if (catList.length === 0) {
      problems.push({
        kind: "required_rule_missing_in_catalog",
        rule_id: entry.rule_id,
        feature_id,
        detail: `必要規則 ${entry.rule_id} が規則目録に無い`,
      });
    }
    if (catList.length > 1) {
      problems.push({
        kind: "required_rule_duplicated_in_catalog",
        rule_id: entry.rule_id,
        feature_id,
        detail: `必要規則 ${entry.rule_id} が規則目録に ${catList.length} 件重複している`,
      });
    }
    if (regList.length >= 1) {
      const mismatch = ruleCorrespondenceMismatch(required, regList[0]);
      if (mismatch.length > 0) {
        problems.push({
          kind: "required_rule_registry_mismatch",
          rule_id: entry.rule_id,
          feature_id,
          detail: `必要規則 ${entry.rule_id} の登録簿レコードが基準と一致しない（項目: ${mismatch.join(", ")}）`,
        });
      }
    }
    if (catList.length >= 1) {
      const mismatch = ruleCorrespondenceMismatch(required, catList[0]);
      if (mismatch.length > 0) {
        problems.push({
          kind: "required_rule_catalog_mismatch",
          rule_id: entry.rule_id,
          feature_id,
          detail: `必要規則 ${entry.rule_id} の規則目録レコードが基準と一致しない（項目: ${mismatch.join(", ")}）`,
        });
      }
    }
    if (regList.length >= 1 && catList.length >= 1) {
      const mismatch = ruleCorrespondenceMismatch(regList[0], catList[0]);
      if (mismatch.length > 0) {
        problems.push({
          kind: "required_rule_correspondence_mismatch",
          rule_id: entry.rule_id,
          feature_id,
          detail: `必要規則 ${entry.rule_id} の登録簿レコードと規則目録レコードの対応が一致しない（項目: ${mismatch.join(", ")}）`,
        });
      }
    }
  }
  return { ok: problems.length === 0, problems };
}
