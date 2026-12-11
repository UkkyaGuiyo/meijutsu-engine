// 03 InterpretationEvidence の定義と検証（計算要素×解釈規則ごとに1件）。
// 正本：設計補遺（初版）補遺4 §4.4、改訂補遺 改訂3 §3.6（規則 ID の付番単位）。
import {
  checkRootObject,
  checkSchemaVersion,
  checkString,
  isPlainObject,
  makeError,
  requireKey,
  result,
} from "./common.mjs";

export function validateInterpretationEvidence(ev) {
  const errors = [];
  if (!checkRootObject(errors, ev, "InterpretationEvidence")) return result(errors);
  checkSchemaVersion(errors, ev);
  checkString(errors, ev, "evidence_id");
  checkString(errors, ev, "source_system_id");
  checkString(errors, ev, "source_feature_id");
  checkString(errors, ev, "interpretation_rule_id");
  // null は「その規則は意味属性を出力しない」を意味する。
  checkString(errors, ev, "semantic_attribute_id", "", { nullable: true });
  // Phase 1 では意味領域の規則を有効化しないため常に null（「未割当て」）。
  checkString(errors, ev, "semantic_domain_id", "", { nullable: true });

  // applicability_conditions（空配列は「無条件に適用される」）
  if (requireKey(errors, ev, "applicability_conditions")) {
    const conds = ev.applicability_conditions;
    if (!Array.isArray(conds)) {
      errors.push(makeError("applicability_conditions", "type", "applicability_conditions は配列でなければならない"));
    } else {
      conds.forEach((c, i) => {
        const p = `applicability_conditions[${i}]`;
        if (!isPlainObject(c)) {
          errors.push(makeError(p, "type", "applicability_conditions の要素はオブジェクトでなければならない"));
          return;
        }
        checkString(errors, c, "condition_id", p);
      });
    }
  }

  // dependency_ids：本契約では kind = "feature" のみを用い、根拠となる CalculationResult を指す。
  if (requireKey(errors, ev, "dependency_ids")) {
    const deps = ev.dependency_ids;
    if (!Array.isArray(deps)) {
      errors.push(makeError("dependency_ids", "type", "dependency_ids は配列でなければならない"));
    } else {
      deps.forEach((d, i) => {
        const p = `dependency_ids[${i}]`;
        if (!isPlainObject(d)) {
          errors.push(makeError(p, "type", "dependency_ids の要素はオブジェクトでなければならない"));
          return;
        }
        if (d.kind !== "feature") {
          errors.push(makeError(`${p}.kind`, "enum", 'InterpretationEvidence の dependency_ids は kind = "feature" のみを用いる'));
        }
        checkString(errors, d, "id", p);
      });
    }
  }

  // source_reference：出典名と版を持つ構造化データ。未確認を推測で埋めない。
  if (requireKey(errors, ev, "source_reference")) {
    const sr = ev.source_reference;
    if (!isPlainObject(sr)) {
      errors.push(makeError("source_reference", "type", "source_reference はオブジェクトでなければならない"));
    } else {
      checkString(errors, sr, "source_name", "source_reference");
      // edition の null は「版が未確認」、locator の null は「箇所の特定なし」。
      checkString(errors, sr, "edition", "source_reference", { nullable: true });
      checkString(errors, sr, "locator", "source_reference", { nullable: true });
    }
  }

  return result(errors);
}
