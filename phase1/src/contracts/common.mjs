// データ契約の共通基盤：語彙、スキーマ版、検証ユーティリティ。
// 正本：正式設計書 v2 §8・§9、設計補遺（初版）補遺4 §4.1、改訂補遺、限定訂正記録兼追加設計補遺。
// 本ファイルは型と語彙の定義のみを持ち、計算は行わない。

export const SCHEMA_VERSION = "1.0";

// 受け手は未知のメジャー版を拒否する（補遺（初版）補遺4 §4.1）。
export const KNOWN_MAJOR_VERSIONS = ["1"];

// 設計書 v2 §8.1：計算状態（計算要素単位の5値）。
export const CALCULATION_STATUSES = [
  "CONFIRMED",
  "CONDITIONAL",
  "INDETERMINATE",
  "NOT_APPLICABLE",
  "ERROR",
];

// 設計書 v2 §8.2：値の由来。
export const VALUE_KINDS = ["EXACT", "REPRESENTATIVE", "CANDIDATE", "NONE"];

// 設計書 v2 §3.2・補遺（初版）補遺1 §1.1：公開状態の4値（この順序で大小を比較する）。
export const PUBLICATION_LEVELS = [
  "PRIVATE_ONLY",
  "CALCULATION_ONLY",
  "INTERPRETATION_ALLOWED",
  "INTEGRATION_ALLOWED",
];

export function isPlainObject(v) {
  return typeof v === "object" && v !== null && !Array.isArray(v);
}

export function makeError(path, code, message) {
  return { path, code, message };
}

export function result(errors) {
  return { ok: errors.length === 0, errors };
}

// 契約オブジェクト最上位の schema_version を検証する。
export function checkSchemaVersion(errors, obj, path = "") {
  const p = path ? `${path}.schema_version` : "schema_version";
  if (!("schema_version" in obj)) {
    errors.push(makeError(p, "missing", "schema_version は必須（欠落時拒否）"));
    return;
  }
  const v = obj.schema_version;
  if (typeof v !== "string" || v.length === 0) {
    errors.push(makeError(p, "type", "schema_version は空でない文字列でなければならない"));
    return;
  }
  const major = v.split(".")[0];
  if (!KNOWN_MAJOR_VERSIONS.includes(major)) {
    errors.push(makeError(p, "unknown_major_version", `未知のメジャー版: ${v}`));
  }
}

// 必須キーの存在を確認する。存在すれば true。
export function requireKey(errors, obj, key, path = "") {
  if (!(key in obj)) {
    errors.push(makeError(path ? `${path}.${key}` : key, "missing", `${key} は必須（欠落時拒否）`));
    return false;
  }
  return true;
}

export function checkString(errors, obj, key, path = "", { nullable = false, nonEmpty = true } = {}) {
  if (!requireKey(errors, obj, key, path)) return;
  const p = path ? `${path}.${key}` : key;
  const v = obj[key];
  if (v === null) {
    if (!nullable) errors.push(makeError(p, "null_not_allowed", `${key} は null を許さない`));
    return;
  }
  if (typeof v !== "string" || (nonEmpty && v.length === 0)) {
    errors.push(makeError(p, "type", `${key} は${nonEmpty ? "空でない" : ""}文字列でなければならない`));
  }
}

export function checkInteger(errors, obj, key, path = "", { nullable = false, min = null, max = null } = {}) {
  if (!requireKey(errors, obj, key, path)) return;
  const p = path ? `${path}.${key}` : key;
  const v = obj[key];
  if (v === null) {
    if (!nullable) errors.push(makeError(p, "null_not_allowed", `${key} は null を許さない`));
    return;
  }
  if (!Number.isInteger(v)) {
    errors.push(makeError(p, "type", `${key} は整数でなければならない`));
    return;
  }
  if (min !== null && v < min) errors.push(makeError(p, "range", `${key} は ${min} 以上でなければならない`));
  if (max !== null && v > max) errors.push(makeError(p, "range", `${key} は ${max} 以下でなければならない`));
}

export function checkNumber(errors, obj, key, path = "", { nullable = false, min = null, maxExclusive = null } = {}) {
  if (!requireKey(errors, obj, key, path)) return;
  const p = path ? `${path}.${key}` : key;
  const v = obj[key];
  if (v === null) {
    if (!nullable) errors.push(makeError(p, "null_not_allowed", `${key} は null を許さない`));
    return;
  }
  if (typeof v !== "number" || !Number.isFinite(v)) {
    errors.push(makeError(p, "type", `${key} は有限の数値でなければならない`));
    return;
  }
  if (min !== null && v < min) errors.push(makeError(p, "range", `${key} は ${min} 以上でなければならない`));
  if (maxExclusive !== null && v >= maxExclusive) {
    errors.push(makeError(p, "range", `${key} は ${maxExclusive} 未満でなければならない`));
  }
}

export function checkEnum(errors, obj, key, values, path = "", { nullable = false } = {}) {
  if (!requireKey(errors, obj, key, path)) return;
  const p = path ? `${path}.${key}` : key;
  const v = obj[key];
  if (v === null) {
    if (!nullable) errors.push(makeError(p, "null_not_allowed", `${key} は null を許さない`));
    return;
  }
  if (!values.includes(v)) {
    errors.push(makeError(p, "enum", `${key} は次のいずれかでなければならない: ${values.join(" / ")}`));
  }
}

export function checkBoolean(errors, obj, key, path = "") {
  if (!requireKey(errors, obj, key, path)) return;
  const p = path ? `${path}.${key}` : key;
  if (typeof obj[key] !== "boolean") {
    errors.push(makeError(p, "type", `${key} は真偽値でなければならない`));
  }
}

// 文字列配列（空配列可）。重複は不正とする。
export function checkStringArray(errors, obj, key, path = "", { allowEmpty = true } = {}) {
  if (!requireKey(errors, obj, key, path)) return;
  const p = path ? `${path}.${key}` : key;
  const v = obj[key];
  if (!Array.isArray(v)) {
    errors.push(makeError(p, "type", `${key} は配列でなければならない`));
    return;
  }
  if (!allowEmpty && v.length === 0) {
    errors.push(makeError(p, "empty_not_allowed", `${key} は空配列を許さない`));
  }
  const seen = new Set();
  v.forEach((item, i) => {
    if (typeof item !== "string" || item.length === 0) {
      errors.push(makeError(`${p}[${i}]`, "type", `${key} の要素は空でない文字列でなければならない`));
    } else if (seen.has(item)) {
      errors.push(makeError(`${p}[${i}]`, "duplicate", `${key} に重複がある: ${item}`));
    }
    seen.add(item);
  });
}

export function checkRootObject(errors, value, contractName) {
  if (!isPlainObject(value)) {
    errors.push(makeError("", "type", `${contractName} はオブジェクトでなければならない`));
    return false;
  }
  return true;
}
