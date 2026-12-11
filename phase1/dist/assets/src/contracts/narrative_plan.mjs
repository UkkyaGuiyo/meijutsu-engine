// 05 NarrativePlan の定義と検証。
// NarrativePlan は言語非依存の計画であり、自然言語の文章を直接埋め込まない（改訂補遺 改訂3 §3.4）。
// 正本：設計補遺（初版）補遺4 §4.6、改訂補遺 改訂3 §3.3（型付き参照の確定）。
import {
  checkRootObject,
  checkSchemaVersion,
  checkString,
  checkStringArray,
  isPlainObject,
  makeError,
  requireKey,
  result,
} from "./common.mjs";

export const CHAPTER_ROLES = [
  "intro",
  "persona",
  "past",
  "present",
  "future",
  "concern",
  "remedy",
  "closing",
];

export const REF_KINDS = [
  "integration_result",
  "interpretation_evidence",
  "calculation_result",
  "language_resource",
];

// 言語非依存のスカラー文字列（識別子・コード・区分 ID）に許す形式。
// 空白や文読点を含む文字列は文章とみなして拒否する。これが「自然言語の文章を
// 直接埋め込めない形」の機械的な担保である（改訂補遺 改訂3 §3.4）。
const ID_LIKE_PATTERN = /^[A-Za-z0-9_.\-:]+$/;

function checkTemplateArgValue(errors, value, path) {
  if (typeof value === "number" || typeof value === "boolean") return;
  if (typeof value === "string") {
    if (!ID_LIKE_PATTERN.test(value)) {
      errors.push(
        makeError(path, "natural_language_suspect", "template_args の文字列は識別子・コード等の言語非依存値に限る（文章は埋め込めない）"),
      );
    }
    return;
  }
  if (isPlainObject(value)) {
    // 型付き参照オブジェクト {ref_kind, ref_id, field}。
    const keys = Object.keys(value).sort();
    const expected = ["field", "ref_id", "ref_kind"];
    if (keys.length !== expected.length || keys.some((k, i) => k !== expected[i])) {
      errors.push(
        makeError(path, "type", "参照オブジェクトは {ref_kind, ref_id, field} の形でなければならない"),
      );
      return;
    }
    if (!REF_KINDS.includes(value.ref_kind)) {
      errors.push(makeError(`${path}.ref_kind`, "enum", `ref_kind は次のいずれかでなければならない: ${REF_KINDS.join(" / ")}`));
    }
    if (typeof value.ref_id !== "string" || value.ref_id.length === 0) {
      errors.push(makeError(`${path}.ref_id`, "type", "ref_id は空でない文字列でなければならない"));
    }
    if (typeof value.field !== "string" || value.field.length === 0) {
      errors.push(makeError(`${path}.field`, "type", "field は空でない文字列でなければならない"));
    }
    return;
  }
  errors.push(
    makeError(path, "type", "template_args の値は、言語非依存のスカラー値か型付き参照オブジェクトでなければならない"),
  );
}

export function validateNarrativePlan(plan) {
  const errors = [];
  if (!checkRootObject(errors, plan, "NarrativePlan")) return result(errors);
  checkSchemaVersion(errors, plan);
  checkString(errors, plan, "plan_id");

  if (requireKey(errors, plan, "chapters")) {
    const chapters = plan.chapters;
    if (!Array.isArray(chapters)) {
      errors.push(makeError("chapters", "type", "chapters は配列でなければならない"));
    } else {
      if (chapters.length === 0) {
        errors.push(makeError("chapters", "empty_not_allowed", "章が1つも無い文章計画は不正とする（空配列は拒否）"));
      }
      chapters.forEach((ch, i) => {
        const p = `chapters[${i}]`;
        if (!isPlainObject(ch)) {
          errors.push(makeError(p, "type", "chapters の要素はオブジェクトでなければならない"));
          return;
        }
        if (requireKey(errors, ch, "order", p) && !Number.isInteger(ch.order)) {
          errors.push(makeError(`${p}.order`, "type", "order は整数でなければならない"));
        }
        if (requireKey(errors, ch, "role", p) && !CHAPTER_ROLES.includes(ch.role)) {
          errors.push(makeError(`${p}.role`, "enum", `role は次のいずれかでなければならない: ${CHAPTER_ROLES.join(" / ")}`));
        }
        checkString(errors, ch, "template_id", p);
        checkStringArray(errors, ch, "evidence_ids", p);
        if (requireKey(errors, ch, "template_args", p)) {
          const args = ch.template_args;
          if (args !== null) {
            if (!isPlainObject(args)) {
              errors.push(makeError(`${p}.template_args`, "type", "template_args はオブジェクトまたは null でなければならない"));
            } else {
              for (const [k, v] of Object.entries(args)) {
                checkTemplateArgValue(errors, v, `${p}.template_args.${k}`);
              }
            }
          }
        }
      });
    }
  }

  checkStringArray(errors, plan, "contributing_systems");
  // null は「選定される属性が無い」を意味する。
  checkString(errors, plan, "selected_concern_attribute_id", "", { nullable: true });

  return result(errors);
}
