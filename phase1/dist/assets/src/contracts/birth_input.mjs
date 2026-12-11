// 01 BirthInput の定義と検証。
// 正本：設計補遺（初版）補遺4 §4.2、改訂補遺 改訂2（requested_system_id／mode／calculation_mode／
// selected_systems／rule_set_id の差し替えと、Phase 1 で有効な入力の確定 §2.3）。
import {
  checkEnum,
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

export const BIRTH_INPUT_MODES = ["basic", "detailed", "custom"];
export const CALCULATION_MODES = ["compat", "strict"];
export const CALENDARS = ["gregorian"];

const TIME_PATTERN = /^([01][0-9]|2[0-3]):[0-5][0-9]$/;
const ISO_OFFSET_PATTERN =
  /^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}(:\d{2})?(\.\d+)?(Z|[+-]\d{2}:\d{2})$/;

export function validateBirthInput(input) {
  const errors = [];
  if (!checkRootObject(errors, input, "BirthInput")) return result(errors);
  checkSchemaVersion(errors, input);

  // birth_date（年・月・日のいずれかが欠けた場合は計算を行わない）
  if (requireKey(errors, input, "birth_date")) {
    const bd = input.birth_date;
    if (!isPlainObject(bd)) {
      errors.push(makeError("birth_date", "type", "birth_date はオブジェクトでなければならない"));
    } else {
      // 現行の入力範囲は 1900〜2100（棚卸し記録 v2 §2、補遺4 §4.2 の注記）。
      checkInteger(errors, bd, "year", "birth_date", { min: 1900, max: 2100 });
      checkInteger(errors, bd, "month", "birth_date", { min: 1, max: 12 });
      checkInteger(errors, bd, "day", "birth_date", { min: 1, max: 31 });
      // 暦上の実在日であること（R461-4）: 範囲内でも存在しない日（2月30日等）は拒否する。
      if (
        [bd.year, bd.month, bd.day].every(Number.isInteger) &&
        bd.month >= 1 &&
        bd.month <= 12 &&
        bd.day >= 1 &&
        bd.day <= 31
      ) {
        const leap = (bd.year % 4 === 0 && bd.year % 100 !== 0) || bd.year % 400 === 0;
        const daysInMonth = [31, leap ? 29 : 28, 31, 30, 31, 30, 31, 31, 30, 31, 30, 31][bd.month - 1];
        if (bd.day > daysInMonth) {
          errors.push(
            makeError(
              "birth_date.day",
              "invalid_date",
              `${bd.year}年${bd.month}月${bd.day}日は暦上に存在しない日である`,
            ),
          );
        }
      }
    }
  }

  // birth_time（任意、null は「不明」。推測で補完しない）
  if ("birth_time" in input && input.birth_time !== null) {
    if (typeof input.birth_time !== "string" || !TIME_PATTERN.test(input.birth_time)) {
      errors.push(makeError("birth_time", "type", 'birth_time は "HH:MM" 形式の文字列でなければならない'));
    }
  }

  // birth_place（任意、null は「不明」）
  if ("birth_place" in input && input.birth_place !== null) {
    const bp = input.birth_place;
    if (!isPlainObject(bp)) {
      errors.push(makeError("birth_place", "type", "birth_place はオブジェクトでなければならない"));
    } else {
      checkString(errors, bp, "name", "birth_place");
      if (requireKey(errors, bp, "latitude") && typeof bp.latitude !== "number") {
        errors.push(makeError("birth_place.latitude", "type", "latitude は数値でなければならない"));
      }
      if (requireKey(errors, bp, "longitude") && typeof bp.longitude !== "number") {
        errors.push(makeError("birth_place.longitude", "type", "longitude は数値でなければならない"));
      }
    }
  }

  checkEnum(errors, input, "calendar", CALENDARS);
  checkString(errors, input, "timezone");

  if (requireKey(errors, input, "reference_datetime")) {
    const v = input.reference_datetime;
    if (typeof v !== "string" || !ISO_OFFSET_PATTERN.test(v) || Number.isNaN(Date.parse(v))) {
      errors.push(
        makeError("reference_datetime", "type", "reference_datetime はオフセット付き ISO 8601 文字列でなければならない"),
      );
    }
  }

  // 改訂補遺 改訂2 §2.2 の項目群。
  checkString(errors, input, "requested_system_id");
  checkEnum(errors, input, "mode", BIRTH_INPUT_MODES);
  checkEnum(errors, input, "calculation_mode", CALCULATION_MODES);
  checkStringArray(errors, input, "selected_systems");
  checkString(errors, input, "rule_set_id", "", { nullable: true });

  return result(errors);
}

// Phase 1（基本モード・互換モード）で有効な入力かを判定する。
// 正本：改訂補遺 改訂2 §2.3。有効な組み合わせ以外は未対応として拒否する。
export function validateBirthInputPhase1(input, options = {}) {
  const base = validateBirthInput(input);
  if (!base.ok) return base;
  const errors = [...base.errors];
  const monpuSystemId = options.monpuSystemId ?? "monpu";
  const axisSystemIds = options.axisSystemIds ?? ["numerology", "western", "four_pillars"];
  const basicRuleSetId = options.basicRuleSetId ?? "monpu.basic.v1";

  // タイムゾーンは Phase 1 の確定値 Asia/Tokyo に限定する（R461-4）。
  // 計算エンジンは日本時間の正午を基準としており、他のタイムゾーンは未対応である。
  if (input.timezone !== "Asia/Tokyo") {
    errors.push(
      makeError("timezone", "phase1_scope", 'Phase 1 で有効な timezone は確定値 "Asia/Tokyo" のみ'),
    );
  }
  if (input.requested_system_id !== monpuSystemId) {
    errors.push(
      makeError(
        "requested_system_id",
        "phase1_scope",
        "Phase 1 で有効な鑑定対象は紋譜命術のみ（個別命術の鑑定は Phase 2A で有効化する）",
      ),
    );
  }
  if (input.mode !== "basic") {
    errors.push(makeError("mode", "phase1_scope", 'Phase 1 で有効な mode は "basic" のみ'));
  }
  if (input.calculation_mode !== "compat") {
    errors.push(
      makeError("calculation_mode", "phase1_scope", 'Phase 1 で有効な calculation_mode は "compat" のみ（"strict" は未実装）'),
    );
  }
  if (input.rule_set_id !== basicRuleSetId) {
    errors.push(
      makeError("rule_set_id", "phase1_scope", `Phase 1 の基本式の rule_set_id は ${basicRuleSetId} に固定する`),
    );
  }
  if (input.selected_systems.includes(monpuSystemId)) {
    errors.push(
      makeError("selected_systems", "self_reference", "紋譜命術自身を構成命術に含めることはできない（改訂補遺 改訂5）"),
    );
  }
  const selected = new Set(input.selected_systems);
  const expected = new Set(axisSystemIds);
  if (selected.size !== expected.size || [...expected].some((id) => !selected.has(id))) {
    errors.push(
      makeError(
        "selected_systems",
        "phase1_scope",
        "Phase 1 の基本式の構成命術は現行三命術の集合に固定され、部分集合・追加は拒否する",
      ),
    );
  }
  return result(errors);
}
