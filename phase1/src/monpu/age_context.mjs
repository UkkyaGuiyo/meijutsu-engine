// M10 年齢文脈：満年齢の計算と年齢区分の判定。
// 現行サイト実装（fullAge／stageForAge）の忠実な移植。
// 基準日時は BirthInput の reference_datetime（オフセット付き ISO 8601）から取り、
// Asia/Tokyo の暦日として解釈する（M01.1 の供給点に相当）。
import { loadContentData } from "../data_sources.mjs";

export function isLeap(y) {
  return y % 4 === 0 && (y % 100 !== 0 || y % 400 === 0);
}

// 時刻の瞬間を Asia/Tokyo の暦（年・月・日）へ変換する。
export function tokyoDateParts(instant) {
  const dtf = new Intl.DateTimeFormat("en-US", {
    timeZone: "Asia/Tokyo",
    year: "numeric",
    month: "numeric",
    day: "numeric",
  });
  const parts = {};
  for (const p of dtf.formatToParts(instant)) {
    if (p.type === "year" || p.type === "month" || p.type === "day") parts[p.type] = Number(p.value);
  }
  return parts;
}

// M10.1 満年齢。2月29日生まれは、非閏年では3月1日を年齢更新日として扱う。
export function fullAge(birth, referenceParts) {
  let age = referenceParts.year - birth.year;
  let bm = birth.month;
  let bd = birth.day;
  if (birth.month === 2 && birth.day === 29 && !isLeap(referenceParts.year)) {
    bm = 3;
    bd = 1;
  }
  if (referenceParts.month < bm || (referenceParts.month === bm && referenceParts.day < bd)) age -= 1;
  return age;
}

// M10.2 年齢区分：満年齢が age_min 以上 age_max 以下（null は上限なし）の最初の区分。
export function stageForAge(age, stages) {
  for (let i = 0; i < stages.length; i++) {
    const s = stages[i];
    if (age >= s.age_min && (s.age_max === null || age <= s.age_max)) return { stage: s, idx: i };
  }
  return { stage: stages[stages.length - 1], idx: stages.length - 1 };
}

// 生年月日と基準日時（ISO 8601）から、年齢文脈一式を導く。
export function deriveAgeContext(birth, referenceDatetime) {
  const instant = new Date(referenceDatetime);
  if (Number.isNaN(instant.getTime())) {
    throw new Error(`reference_datetime を解釈できません: ${referenceDatetime}`);
  }
  const parts = tokyoDateParts(instant);
  const age = fullAge(birth, parts);
  const stages = loadContentData().age_stages.stages;
  const { stage, idx } = stageForAge(age, stages);
  return {
    age_years: age,
    age_stage_id: stage.id,
    age_stage: stage,
    age_stage_index: idx,
    past_stages: stages.slice(0, idx),
    next_stage: idx + 1 < stages.length ? stages[idx + 1] : null,
    is_minor: age <= 17,
    reference_parts: parts,
  };
}
