// 04 IntegrationResult の定義と検証。
// 紋譜命術の鑑定においては、紋譜命術の固有結果を表す契約として位置づける（改訂補遺 改訂3 §3.1）。
// 正本：設計補遺（初版）補遺4 §4.5、改訂補遺 改訂3（帰属・派生値・状態の項目追加）・改訂4（状態の2軸分離）、
// 限定訂正記録兼追加設計補遺 §4（不成立契約＝方式A）。
import {
  checkInteger,
  checkRootObject,
  checkSchemaVersion,
  checkString,
  checkStringArray,
  isPlainObject,
  makeError,
  requireKey,
  result,
} from "./common.mjs";

export const COMPLETION_STATUSES = ["completed", "not_established"];
export const BASIS_CERTAINTIES = ["exact", "conditional"];
export const RESOLUTION_TYPES = [
  "D_stage_separation",
  "C_condition_switch",
  "F_priority",
  "G_undefined",
];

export function validateIntegrationResult(ir) {
  const errors = [];
  if (!checkRootObject(errors, ir, "IntegrationResult")) return result(errors);
  checkSchemaVersion(errors, ir);

  // 改訂3：結果の帰属。
  checkString(errors, ir, "result_system_id");
  checkString(errors, ir, "result_id");

  checkStringArray(errors, ir, "adopted_evidence_ids");

  // excluded（除外した読みと理由。reason_detail の null は「補足なし」）
  if (requireKey(errors, ir, "excluded")) {
    const ex = ir.excluded;
    if (!Array.isArray(ex)) {
      errors.push(makeError("excluded", "type", "excluded は配列でなければならない"));
    } else {
      ex.forEach((e, i) => {
        const p = `excluded[${i}]`;
        if (!isPlainObject(e)) {
          errors.push(makeError(p, "type", "excluded の要素はオブジェクトでなければならない"));
          return;
        }
        checkString(errors, e, "evidence_id", p);
        checkString(errors, e, "reason_code", p);
        checkString(errors, e, "reason_detail", p, { nullable: true });
      });
    }
  }

  // conflicts（空配列は「競合なし」。applied_rule_id の null は類型G）
  if (requireKey(errors, ir, "conflicts")) {
    const cf = ir.conflicts;
    if (!Array.isArray(cf)) {
      errors.push(makeError("conflicts", "type", "conflicts は配列でなければならない"));
    } else {
      cf.forEach((c, i) => {
        const p = `conflicts[${i}]`;
        if (!isPlainObject(c)) {
          errors.push(makeError(p, "type", "conflicts の要素はオブジェクトでなければならない"));
          return;
        }
        checkString(errors, c, "axis_code", p);
        checkStringArray(errors, c, "attribute_ids", p);
        if (requireKey(errors, c, "resolution_type", p) && !RESOLUTION_TYPES.includes(c.resolution_type)) {
          errors.push(
            makeError(`${p}.resolution_type`, "enum", `resolution_type は次のいずれかでなければならない: ${RESOLUTION_TYPES.join(" / ")}`),
          );
        }
        checkString(errors, c, "applied_rule_id", p, { nullable: true });
      });
    }
  }

  // attribute_tallies（属性の出現件数と出現元）
  if (requireKey(errors, ir, "attribute_tallies")) {
    const at = ir.attribute_tallies;
    if (!Array.isArray(at)) {
      errors.push(makeError("attribute_tallies", "type", "attribute_tallies は配列でなければならない"));
    } else {
      at.forEach((t, i) => {
        const p = `attribute_tallies[${i}]`;
        if (!isPlainObject(t)) {
          errors.push(makeError(p, "type", "attribute_tallies の要素はオブジェクトでなければならない"));
          return;
        }
        checkString(errors, t, "attribute_id", p);
        checkInteger(errors, t, "count", p, { min: 0 });
        checkStringArray(errors, t, "source_feature_ids", p);
      });
    }
  }

  // null は「核が定まらない」を意味する。
  checkString(errors, ir, "core_attribute_id", "", { nullable: true });
  // 改訂3：強化された属性の一覧（空配列は「強化なし」）。
  checkStringArray(errors, ir, "reinforced_attribute_ids");

  // 改訂3 §3.2：言語非依存の派生値の保持場所。オブジェクト自体の null は
  // 「年齢文脈を用いない結果」を、個々の値の null は「その派生値が無い」を意味する。
  if (requireKey(errors, ir, "derived_context")) {
    const dc = ir.derived_context;
    if (dc !== null) {
      if (!isPlainObject(dc)) {
        errors.push(makeError("derived_context", "type", "derived_context はオブジェクトまたは null でなければならない"));
      } else {
        checkInteger(errors, dc, "age_years", "derived_context", { nullable: true, min: 0 });
        checkString(errors, dc, "age_stage_id", "derived_context", { nullable: true });
      }
    }
  }

  if (requireKey(errors, ir, "integration_rule_ref")) {
    const ref = ir.integration_rule_ref;
    if (!isPlainObject(ref)) {
      errors.push(makeError("integration_rule_ref", "type", "integration_rule_ref はオブジェクトでなければならない"));
    } else {
      checkString(errors, ref, "rule_set_id", "integration_rule_ref");
      checkString(errors, ref, "version", "integration_rule_ref");
    }
  }

  // Phase 1 では未使用とし、常に null（独立根拠数の算出規則は Phase 3 で再定義する）。
  checkInteger(errors, ir, "independent_basis_count", "", { nullable: true });

  // 改訂4・正誤表 §4.3：状態の2軸分離と不成立契約（方式A）。
  const hasCompletion = requireKey(errors, ir, "completion_status");
  if (hasCompletion && !COMPLETION_STATUSES.includes(ir.completion_status)) {
    errors.push(
      makeError("completion_status", "enum", `completion_status は次のいずれかでなければならない: ${COMPLETION_STATUSES.join(" / ")}`),
    );
  }
  const hasCertainty = requireKey(errors, ir, "basis_certainty");
  if (hasCertainty && ir.basis_certainty !== null && !BASIS_CERTAINTIES.includes(ir.basis_certainty)) {
    errors.push(
      makeError("basis_certainty", "enum", `basis_certainty は null または次のいずれかでなければならない: ${BASIS_CERTAINTIES.join(" / ")}`),
    );
  }
  if (hasCompletion && hasCertainty) {
    if (ir.completion_status === "not_established" && ir.basis_certainty !== null) {
      errors.push(
        makeError(
          "basis_certainty",
          "cross",
          "不成立時（completion_status = not_established）の basis_certainty は null でなければならない（方式A）",
        ),
      );
    }
    if (ir.completion_status === "completed" && ir.basis_certainty === null) {
      errors.push(
        makeError("basis_certainty", "cross", "成立時（completion_status = completed）の basis_certainty は null を許さない"),
      );
    }
  }

  return result(errors);
}
