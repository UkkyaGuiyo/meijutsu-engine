// 06 LocalizedReport の定義と検証。完成した文章を持つ唯一の契約。
// 正本：設計補遺（初版）補遺4 §4.7、設計書 v2 §9.2・§10.3（日英一致試験の対応付け）。
import {
  checkEnum,
  checkInteger,
  checkRootObject,
  checkSchemaVersion,
  checkString,
  isPlainObject,
  makeError,
  requireKey,
  result,
} from "./common.mjs";

export const REPORT_LANGUAGES = ["ja", "en"];

export function validateLocalizedReport(report) {
  const errors = [];
  if (!checkRootObject(errors, report, "LocalizedReport")) return result(errors);
  checkSchemaVersion(errors, report);
  checkEnum(errors, report, "language", REPORT_LANGUAGES);
  checkString(errors, report, "plan_id");
  checkString(errors, report, "pair_id");

  if (requireKey(errors, report, "chapters")) {
    const chapters = report.chapters;
    if (!Array.isArray(chapters)) {
      errors.push(makeError("chapters", "type", "chapters は配列でなければならない"));
    } else {
      if (chapters.length === 0) {
        errors.push(makeError("chapters", "empty_not_allowed", "chapters は空配列を許さない"));
      }
      chapters.forEach((ch, i) => {
        const p = `chapters[${i}]`;
        if (!isPlainObject(ch)) {
          errors.push(makeError(p, "type", "chapters の要素はオブジェクトでなければならない"));
          return;
        }
        checkInteger(errors, ch, "chapter_no", p);
        checkString(errors, ch, "title", p, { nonEmpty: false });
        if (requireKey(errors, ch, "paragraphs", p)) {
          const ps = ch.paragraphs;
          if (!Array.isArray(ps) || ps.some((s) => typeof s !== "string")) {
            errors.push(makeError(`${p}.paragraphs`, "type", "paragraphs は文字列の配列でなければならない"));
          }
        }
      });
    }
  }

  // body は欠落時拒否、空文字列も不可。
  if (requireKey(errors, report, "body")) {
    if (typeof report.body !== "string" || report.body.length === 0) {
      errors.push(makeError("body", "type", "body は空でない文字列でなければならない"));
    }
  }

  if (requireKey(errors, report, "resource_versions")) {
    const rv = report.resource_versions;
    if (!isPlainObject(rv)) {
      errors.push(makeError("resource_versions", "type", "resource_versions はオブジェクトでなければならない"));
    } else {
      checkString(errors, rv, "text_resource_version", "resource_versions");
      checkString(errors, rv, "template_version", "resource_versions");
    }
  }

  checkInteger(errors, report, "total_chars_body", "", { min: 0 });

  return result(errors);
}
