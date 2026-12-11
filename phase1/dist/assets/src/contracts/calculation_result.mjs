// 02 CalculationResult の定義と検証（命術×計算要素ごとに1件）。
// 正本：設計補遺（初版）補遺4 §4.3、改訂補遺 改訂2 §2.5・改訂3 §3.5（必須 trace の型）、
// 設計書 v2 §8.1・§8.2（計算状態と value_kind）。
import {
  CALCULATION_STATUSES,
  VALUE_KINDS,
  checkEnum,
  checkRootObject,
  checkSchemaVersion,
  checkString,
  isPlainObject,
  makeError,
  requireKey,
  result,
} from "./common.mjs";

export const CALCULATION_ROLES = ["axis", "internal_dependency"];

// Phase 1 で値型が確定している計算要素（補遺4 §4.3 の値型定義）。
// ここに無い要素については、値の型は本検証器では検査しない（未確定のまま保持する）。
export const FEATURE_VALUE_SPECS = {
  life_path: { kind: "integer_set", values: [1, 2, 3, 4, 5, 6, 7, 8, 9, 11, 22] },
  sun_sign: { kind: "string" },
  twelve_stage: { kind: "string" },
  day_pillar: { kind: "string" },
  day_stem: { kind: "string" },
  month_branch: { kind: "string" },
  sun_longitude: { kind: "number_range", min: 0, maxExclusive: 360 },
};

function checkFeatureValue(errors, featureId, value) {
  const spec = FEATURE_VALUE_SPECS[featureId];
  if (!spec) return;
  if (spec.kind === "integer_set") {
    if (!Number.isInteger(value) || !spec.values.includes(value)) {
      errors.push(
        makeError("value", "value_type", `${featureId} の値は次のいずれかでなければならない: ${spec.values.join(" / ")}`),
      );
    }
  } else if (spec.kind === "string") {
    if (typeof value !== "string" || value.length === 0) {
      errors.push(makeError("value", "value_type", `${featureId} の値は空でない文字列（要素キー）でなければならない`));
    }
  } else if (spec.kind === "number_range") {
    if (typeof value !== "number" || !(value >= spec.min && value < spec.maxExclusive)) {
      errors.push(
        makeError("value", "value_type", `${featureId} の値は ${spec.min} 以上 ${spec.maxExclusive} 未満の数値でなければならない`),
      );
    }
  }
}

function checkIntegerArray(errors, v, path) {
  if (!Array.isArray(v) || v.some((x) => !Number.isInteger(x))) {
    errors.push(makeError(path, "type", `${path} は整数の配列でなければならない`));
  }
}

// 改訂補遺 改訂3 §3.5：Phase 1 で必須となる trace の型（存在する場合に型を検査する。
// 保持そのものの必須性は計算層（P1-05）の完了条件で扱う）。
function checkTrace(errors, featureId, trace) {
  if (trace === null || trace === undefined) return;
  if (featureId === "life_path") {
    if (!isPlainObject(trace)) {
      errors.push(makeError("trace", "type", "life_path の trace はオブジェクトでなければならない"));
      return;
    }
    checkIntegerArray(errors, trace.month_steps, "trace.month_steps");
    checkIntegerArray(errors, trace.day_steps, "trace.day_steps");
    checkIntegerArray(errors, trace.year_steps, "trace.year_steps");
    checkIntegerArray(errors, trace.final_steps, "trace.final_steps");
    if (!Number.isInteger(trace.total)) {
      errors.push(makeError("trace.total", "type", "trace.total は整数でなければならない"));
    }
  } else if (featureId === "sun_sign") {
    if (typeof trace !== "number" || !(trace >= 0 && trace < 360)) {
      errors.push(
        makeError("trace", "type", "sun_sign の trace は太陽黄経そのもの（0 以上 360 未満の数値）でなければならない"),
      );
    }
  } else if (!isPlainObject(trace)) {
    errors.push(makeError("trace", "type", "trace はオブジェクトまたは null でなければならない"));
  }
}

export function validateCalculationResult(cr) {
  const errors = [];
  if (!checkRootObject(errors, cr, "CalculationResult")) return result(errors);
  checkSchemaVersion(errors, cr);
  checkString(errors, cr, "source_system_id");
  checkString(errors, cr, "source_feature_id");
  checkEnum(errors, cr, "role", CALCULATION_ROLES);

  // value：null は value_kind = NONE の場合のみ許される。
  const hasValueKey = requireKey(errors, cr, "value");
  checkEnum(errors, cr, "calculation_status", CALCULATION_STATUSES);
  checkEnum(errors, cr, "value_kind", VALUE_KINDS);
  if (hasValueKey && "value_kind" in cr) {
    if (cr.value === null && cr.value_kind !== "NONE") {
      errors.push(
        makeError("value", "cross", "value が null なのは value_kind = NONE の場合のみ許される"),
      );
    }
    if (cr.value !== null && cr.value_kind === "NONE") {
      errors.push(makeError("value_kind", "cross", "value_kind = NONE の場合は value は null でなければならない"));
    }
    if (cr.value !== null && typeof cr.source_feature_id === "string") {
      checkFeatureValue(errors, cr.source_feature_id, cr.value);
    }
  }

  // method_ref（計算方式・流派設定への参照とエンジンの版。再現性の対象）
  if (requireKey(errors, cr, "method_ref")) {
    const mr = cr.method_ref;
    if (!isPlainObject(mr)) {
      errors.push(makeError("method_ref", "type", "method_ref はオブジェクトでなければならない"));
    } else {
      checkString(errors, mr, "method_id", "method_ref");
      checkString(errors, mr, "engine_version", "method_ref");
    }
  }

  // dependency_ids
  if (requireKey(errors, cr, "dependency_ids")) {
    const deps = cr.dependency_ids;
    if (!Array.isArray(deps)) {
      errors.push(makeError("dependency_ids", "type", "dependency_ids は配列でなければならない"));
    } else {
      deps.forEach((d, i) => {
        const p = `dependency_ids[${i}]`;
        if (!isPlainObject(d)) {
          errors.push(makeError(p, "type", "dependency_ids の要素はオブジェクトでなければならない"));
          return;
        }
        checkEnum(errors, d, "kind", ["feature", "rule"], p);
        checkString(errors, d, "id", p);
      });
    }
  }

  // trace（任意、null 許可）
  if ("trace" in cr) {
    checkTrace(errors, cr.source_feature_id, cr.trace);
  }

  return result(errors);
}
