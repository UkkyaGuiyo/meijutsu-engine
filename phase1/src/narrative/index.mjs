// P1-08 文章計画の分離：統合結果（P1-06）から NarrativePlan を生成する。
//
// 正本：設計書 v2 §9（契約05 NarrativePlan）、改訂補遺 改訂3 §3.3（型付き参照）・
// §3.4（自然言語の文章を直接埋め込まない）、基本式独立仕様書 M12（章構成）、
// 改訂補遺 改訂1 §1.3（文章生成規則の継承範囲＝現行の章構成・材料選定の規則）。
//
// 計画は言語非依存であり、保持するのは次のものだけである：
// - 章構成（役割と順序）と、各章のテンプレート参照（文章生成規則の ID）
// - テンプレート引数（識別子・数値・真偽値・型付き参照のみ。契約の検証器が
//   自然言語らしい文字列を機械的に拒否する）
// - 章ごとに参照する証拠（InterpretationEvidence の ID）
// - 選定された課題属性（無ければ null）
// 年齢・年齢区分・件数などの派生値は、文章ではなくデータとして引数に保持する。
// 材料選定（核・第2位・補完属性・競合・悩み）は P1-06 の統合結果とその詳細が
// 既に確定したものであり、本モジュールは選定をやり直さない。
import { validateNarrativePlan } from "../contracts/index.mjs";
import { loadContentData } from "../data_sources.mjs";
import { deriveAgeContext } from "../monpu/age_context.mjs";
import { evaluateMonpuBasicPermissions } from "../permission/index.mjs";

export const NARRATIVE_TEMPLATE_IDS = {
  intro: "monpu.basic.narrative.intro",
  persona: "monpu.basic.narrative.persona",
  past: "monpu.basic.narrative.past",
  present: "monpu.basic.narrative.present",
  future: "monpu.basic.narrative.future",
  concern: "monpu.basic.narrative.concern",
  remedy: "monpu.basic.narrative.remedy",
  closing: "monpu.basic.narrative.closing",
};

const AXIS_FEATURES = ["life_path", "sun_sign", "twelve_stage"];

function irRef(resultId, field) {
  return { ref_kind: "integration_result", ref_id: resultId, field };
}

/**
 * 紋譜命術・基本式の固有結果から NarrativePlan を生成する。
 *
 * @param monpuOutcome computeMonpuBasic の戻り値（成立していること）
 * @param birthInput 元の BirthInput（生年月日・基準日時の供給源）
 * @returns {ok:true, plan} | {ok:false, errors}
 *   不成立の結果からは計画を生成しない（方式A：部分的な基本式を文章化しない）。
 *   紋譜命術の提示許可（P1-07 の Pmonpu）が揃わない場合も生成しない。
 */
export function buildNarrativePlan(monpuOutcome, birthInput) {
  if (!monpuOutcome || monpuOutcome.ok !== true) {
    return { ok: false, errors: monpuOutcome?.errors ?? [{ path: "", code: "invalid_input", message: "基本式の結果が不正である" }] };
  }
  if (!monpuOutcome.established) {
    return {
      ok: false,
      errors: [
        {
          path: "",
          code: "not_established",
          message: "基本式が不成立のため文章計画は生成しない（不成立契約・方式A）",
        },
      ],
    };
  }

  const ir = monpuOutcome.integration_result;
  const detail = monpuOutcome.detail;
  const evidences = monpuOutcome.evidences;
  const calculationResults = monpuOutcome.calculation_results;
  const content = loadContentData();

  // 提示許可の確認（P1-07）：由来要素と解釈規則（属性写像・競合解決・文章生成）の
  // 許可が揃わなければ、紋譜命術の結果を文章化しない（許可の迂回防止）。
  // 判定に用いる登録簿は、基本式の実行で用いたもの（monpuOutcome.registry）を
  // そのまま用いる。計算経路と文章計画で異なる許可状態を暗黙に使わない（R462-1）。
  // あわせて、実際に使用した根拠の写像規則も検査対象に含め、使用する規則集合と
  // 許可検査の対象集合を一致させる。
  const appliedConflictRuleIds = ir.conflicts.map((c) => c.applied_rule_id).filter((id) => id !== null);
  const evidenceRuleIds = [...new Set(evidences.map((e) => e.interpretation_rule_id))];
  const permission = evaluateMonpuBasicPermissions({
    calculationResults,
    extraRuleIds: [...Object.values(NARRATIVE_TEMPLATE_IDS), ...appliedConflictRuleIds, ...evidenceRuleIds],
    registry: monpuOutcome.registry,
  });
  if (!permission.presentable) {
    return {
      ok: false,
      errors: [
        {
          path: "",
          code: "permission_denied",
          message: `紋譜命術の提示許可が揃わないため文章計画は生成しない: ${permission.reason_codes.join(", ")}`,
        },
      ],
    };
  }

  const byFeature = new Map(calculationResults.map((cr) => [cr.source_feature_id, cr]));
  const elementKeys = {
    life_path: String(byFeature.get("life_path").value),
    sun_sign: byFeature.get("sun_sign").value,
    twelve_stage: byFeature.get("twelve_stage").value,
  };
  const ageContext = deriveAgeContext(birthInput.birth_date, birthInput.reference_datetime);
  const allEvidenceIds = ir.adopted_evidence_ids.slice();
  const evidenceIdsOf = (attributeId) =>
    evidences.filter((e) => e.semantic_attribute_id === attributeId).map((e) => e.evidence_id);
  const coreRef = irRef(ir.result_id, "core_attribute_id");
  const coreEvidenceIds = evidenceIdsOf(ir.core_attribute_id);

  // 悩みの文章分岐（現行 M11／M12 の分岐条件）：選定された属性があり、
  // かつその属性の課題データが存在する場合に属性分岐、それ以外は区分フォールバック。
  const concernCode = detail.concern.code;
  const ageConcern = concernCode ? content.age_stages.attribute_concerns[concernCode] : null;
  const concernVariant = concernCode && ageConcern ? "attribute" : "stage_fallback";
  const concernTally = concernCode
    ? ir.attribute_tallies.find((t) => t.attribute_id === concernCode)
    : null;

  const chapters = [];
  const push = (role, template_id, evidence_ids, template_args) => {
    chapters.push({ order: chapters.length + 1, role, template_id, evidence_ids, template_args });
  };

  push("intro", NARRATIVE_TEMPLATE_IDS.intro, allEvidenceIds, {
    birth_month: birthInput.birth_date.month,
    birth_day: birthInput.birth_date.day,
    life_path_result: byFeature.get("life_path").value,
    sun_sign_key: elementKeys.sun_sign,
    twelve_stage_key: elementKeys.twelve_stage,
    age_years: ageContext.age_years,
    age_stage_id: ageContext.age_stage_id,
  });

  push("persona", NARRATIVE_TEMPLATE_IDS.persona, allEvidenceIds, {
    core_ref: coreRef,
    conflicts_ref: irRef(ir.result_id, "conflicts"),
    life_path_key: elementKeys.life_path,
    sun_sign_key: elementKeys.sun_sign,
    twelve_stage_key: elementKeys.twelve_stage,
    ...(detail.complement_attribute_id
      ? { complement_attribute_id: detail.complement_attribute_id }
      : {}),
  });

  // 過去の章は、現在の区分が S0 でなく完了した区分がある場合にのみ作る（M12）。
  if (ageContext.age_stage_id !== "S0" && ageContext.past_stages.length > 0) {
    push("past", NARRATIVE_TEMPLATE_IDS.past, coreEvidenceIds, {
      core_ref: coreRef,
      age_stage_id: ageContext.age_stage_id,
      age_stage_index: ageContext.age_stage_index,
      past_stage_count: ageContext.past_stages.length,
      sun_sign_key: elementKeys.sun_sign,
      twelve_stage_key: elementKeys.twelve_stage,
    });
  }

  push("present", NARRATIVE_TEMPLATE_IDS.present, allEvidenceIds, {
    core_ref: coreRef,
    second_attribute_id: detail.second_attribute_id,
    life_path_key: elementKeys.life_path,
    sun_sign_key: elementKeys.sun_sign,
    twelve_stage_key: elementKeys.twelve_stage,
    age_years: ageContext.age_years,
    age_stage_id: ageContext.age_stage_id,
  });

  push("future", NARRATIVE_TEMPLATE_IDS.future, coreEvidenceIds, {
    core_ref: coreRef,
    twelve_stage_key: elementKeys.twelve_stage,
    age_stage_id: ageContext.age_stage_id,
    has_next_stage: ageContext.next_stage !== null,
  });

  const concernEvidenceIds =
    concernVariant === "attribute" ? evidenceIdsOf(concernCode) : coreEvidenceIds;
  push("concern", NARRATIVE_TEMPLATE_IDS.concern, concernEvidenceIds, {
    variant: concernVariant,
    is_minor: ageContext.is_minor,
    age_stage_id: ageContext.age_stage_id,
    ...(concernVariant === "attribute"
      ? {
          concern_attribute_id: concernCode,
          concern_is_conflict_driven: detail.concern.is_conflict_driven,
          concern_count: concernTally ? concernTally.count : 0,
        }
      : { core_ref: coreRef }),
  });

  push("remedy", NARRATIVE_TEMPLATE_IDS.remedy, concernEvidenceIds, {
    variant: concernVariant,
    is_minor: ageContext.is_minor,
    age_stage_id: ageContext.age_stage_id,
    ...(concernVariant === "attribute"
      ? { concern_attribute_id: concernCode }
      : { core_ref: coreRef }),
  });

  push("closing", NARRATIVE_TEMPLATE_IDS.closing, coreEvidenceIds, {
    core_ref: coreRef,
    age_stage_id: ageContext.age_stage_id,
  });

  const contributing_systems = AXIS_FEATURES.map((f) => byFeature.get(f).source_system_id);
  const plan = {
    schema_version: "1.0",
    plan_id: `plan:${ir.result_id}`,
    chapters,
    contributing_systems,
    selected_concern_attribute_id: concernCode,
  };

  // 自己検証：契約検証と、参照の解決可能性（未解決の参照を含む計画は生成しない）。
  const v = validateNarrativePlan(plan);
  if (!v.ok) return { ok: false, errors: v.errors };
  const adopted = new Set(allEvidenceIds);
  const unresolved = [];
  for (const ch of plan.chapters) {
    for (const id of ch.evidence_ids) {
      if (!adopted.has(id)) unresolved.push(`chapters[${ch.order - 1}].evidence_ids: ${id}`);
    }
    for (const [k, val] of Object.entries(ch.template_args)) {
      if (val && typeof val === "object" && val.ref_kind === "integration_result" && val.ref_id !== ir.result_id) {
        unresolved.push(`chapters[${ch.order - 1}].template_args.${k}: ${val.ref_id}`);
      }
    }
  }
  if (unresolved.length > 0) {
    return {
      ok: false,
      errors: unresolved.map((u) => ({ path: "", code: "unresolved_reference", message: `未解決の参照: ${u}` })),
    };
  }
  return { ok: true, plan };
}
