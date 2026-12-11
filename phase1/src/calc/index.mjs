// P1-05 計算アダプター（三軸）。
//
// 現行三軸の計算（ライフパス、太陽サイン、十二運、および内部依存要素の
// 日柱・日干・月支・太陽黄経）を、CalculationResult 契約で返す形へ移行したもの。
// 計算式は基本式独立仕様書 v1 の M01・M02（現行サイト実装の書き起こし）に
// 忠実に移植し、定数は正本データ（data/content/site_definitions.json）から読む。
//
// 状態と値の由来の付与（M02 の値の由来に基づく）:
// - life_path／day_pillar／day_stem: 暦日から一意に決まる → CONFIRMED／EXACT
// - sun_sign／sun_longitude／month_branch／twelve_stage: 出生日正午の代表点による
//   → CONDITIONAL／REPRESENTATIVE（十二運は月支の REPRESENTATIVE を引き継ぐ）
// - 入力（年・月・日）が欠けた要素は、推測で補完せず value = null／
//   value_kind = NONE／calculation_status = INDETERMINATE として返す。
import { validateCalculationResult } from "../contracts/index.mjs";
import { loadSiteDefinitions } from "../data_sources.mjs";

const defs = loadSiteDefinitions();
const C = defs.calculation_constants;
const STEMS = C.stems;
const BRANCHES = C.branches;
const CHOSEI_START = C.chosei_start;
const STAGE_KEYS = C.stage_keys;
const SIGN_KEYS = C.sign_keys;
const MASTERS = C.masters;

const ENGINE_VERSION = "phase1-compat-1.0";

export const AXIS_FEATURE_IDS = ["life_path", "sun_sign", "twelve_stage"];
export const INTERNAL_FEATURE_IDS = ["day_pillar", "day_stem", "month_branch", "sun_longitude"];
export const ALL_FEATURE_IDS = [
  "life_path",
  "sun_sign",
  "twelve_stage",
  "day_pillar",
  "day_stem",
  "month_branch",
  "sun_longitude",
];

const FEATURE_SYSTEM = {
  life_path: "numerology",
  sun_sign: "western",
  sun_longitude: "western",
  twelve_stage: "four_pillars",
  day_pillar: "four_pillars",
  day_stem: "four_pillars",
  month_branch: "four_pillars",
};

const METHOD_IDS = {
  life_path: "numerology.life_path.individual_reduction",
  sun_sign: "western.sun_sign.noon_representative",
  sun_longitude: "western.sun_longitude.meeus_low_precision",
  twelve_stage: "four_pillars.twelve_stage.chosei_cycle",
  day_pillar: "four_pillars.day_pillar.jdn_cycle",
  day_stem: "four_pillars.day_stem.jdn_cycle",
  month_branch: "four_pillars.month_branch.solar_longitude_sections",
};

/* ===== 基礎計算（M02。現行サイト実装の忠実な移植） ===== */

function digitSum(n) {
  let s = 0;
  while (n > 0) {
    s += n % 10;
    n = Math.floor(n / 10);
  }
  return s;
}

function reduceKeep(n, steps) {
  steps.push(n);
  while (n > 9 && MASTERS.indexOf(n) === -1) {
    n = digitSum(n);
    steps.push(n);
  }
  return n;
}

// M02.1 ライフパス：個別還元方式。
export function computeLifePath(year, month, day) {
  const ms = [];
  const ds = [];
  const ys = [];
  const fs = [];
  const mc = reduceKeep(month, ms);
  const dc = reduceKeep(day, ds);
  const yc = reduceKeep(year, ys);
  const total = mc + dc + yc;
  const result = reduceKeep(total, fs);
  return { result, mc, dc, yc, ms, ds, ys, total, fs };
}

// M02.3 日柱のユリウス通日。
export function jdn(year, month, day) {
  const a = Math.floor((14 - month) / 12);
  const y = year + 4800 - a;
  const m = month + 12 * a - 3;
  return day + Math.floor((153 * m + 2) / 5) + 365 * y + Math.floor(y / 4) - Math.floor(y / 100) + Math.floor(y / 400) - 32045;
}

// M02.2 太陽の視黄経（Meeus の低精度式）。
export function solarLongitude(jd) {
  const n = jd - 2451545.0;
  const L0 = (((280.46646 + 0.98564736 * n) % 360) + 360) % 360;
  const g = ((357.52911 + 0.98560028 * n) * Math.PI) / 180;
  const lam = L0 + 1.9148 * Math.sin(g) + 0.0200 * Math.sin(2 * g) + 0.0003 * Math.sin(3 * g);
  return ((lam % 360) + 360) % 360;
}

// 出生日正午（JST）= 03:00 UTC のユリウス日。
export function jdNoonJST(year, month, day) {
  return Date.UTC(year, month - 1, day, 3, 0) / 86400000 + 2440587.5;
}

// M02.4 月支 index：黄経315°から30°ごとに節で区切る。
export function monthBranchIndex(lon) {
  const k = Math.floor(((((lon - 315) % 360) + 360) % 360) / 30);
  return (2 + k) % 12;
}

// M02.5 十二運 index：陽干は順行、陰干は逆行。
export function twelveStageIndex(dayStemIdx, branchIdx) {
  const start = CHOSEI_START[dayStemIdx];
  const yang = dayStemIdx % 2 === 0;
  return yang ? (((branchIdx - start) % 12) + 12) % 12 : (((start - branchIdx) % 12) + 12) % 12;
}

// 三軸と内部依存要素の生の計算値（現行 computeChart 相当＋中間値）。
export function computeChartRaw(year, month, day) {
  const lp = computeLifePath(year, month, day);
  const jd = jdNoonJST(year, month, day);
  const lon = solarLongitude(jd);
  const signKey = SIGN_KEYS[Math.floor(lon / 30)];
  const j = jdn(year, month, day);
  const dayIdx = (((j + 49) % 60) + 60) % 60;
  const dayStemIdx = dayIdx % 10;
  const dayBranchIdx = dayIdx % 12;
  const mBranchIdx = monthBranchIndex(lon);
  const stageIdx = twelveStageIndex(dayStemIdx, mBranchIdx);
  return {
    lp,
    jd,
    lon,
    signKey,
    jdn: j,
    dayIdx,
    dayStemIdx,
    dayBranchIdx,
    dayPillar: STEMS[dayStemIdx] + BRANCHES[dayBranchIdx],
    dayStem: STEMS[dayStemIdx],
    monthBranch: BRANCHES[mBranchIdx],
    monthBranchIdx: mBranchIdx,
    stageKey: STAGE_KEYS[stageIdx],
    stageIdx,
  };
}

/* ===== CalculationResult への接続 ===== */

function makeResult(featureId, fields) {
  const cr = {
    schema_version: "1.0",
    source_system_id: FEATURE_SYSTEM[featureId],
    source_feature_id: featureId,
    role: AXIS_FEATURE_IDS.includes(featureId) ? "axis" : "internal_dependency",
    method_ref: { method_id: METHOD_IDS[featureId], engine_version: ENGINE_VERSION },
    ...fields,
  };
  const v = validateCalculationResult(cr);
  if (!v.ok) {
    throw new Error(`CalculationResult の自己検証に失敗 (${featureId}): ${JSON.stringify(v.errors)}`);
  }
  return cr;
}

function noneResult(featureId) {
  return makeResult(featureId, {
    value: null,
    calculation_status: "INDETERMINATE",
    value_kind: "NONE",
    dependency_ids: [],
    trace: null,
  });
}

/**
 * 生年月日から7要素の CalculationResult を生成する。
 * birth は {year, month, day}。いずれかが整数でない（欠落）場合は、
 * その値に依存する要素を NONE として返す（推測で補完しない）。
 * 年・月・日のいずれが欠けても三軸すべてが暦日に依存するため、
 * 欠落時は7要素すべてが NONE になる。
 */
export function computeCalculationResults(birth) {
  const { year, month, day } = birth ?? {};
  if (![year, month, day].every((v) => Number.isInteger(v))) {
    return ALL_FEATURE_IDS.map((id) => noneResult(id));
  }
  const raw = computeChartRaw(year, month, day);
  const dep = (featureId) => ({ kind: "feature", id: `${FEATURE_SYSTEM[featureId]}:${featureId}` });
  return [
    makeResult("life_path", {
      value: raw.lp.result,
      calculation_status: "CONFIRMED",
      value_kind: "EXACT",
      dependency_ids: [],
      trace: {
        month_steps: raw.lp.ms,
        day_steps: raw.lp.ds,
        year_steps: raw.lp.ys,
        final_steps: raw.lp.fs,
        total: raw.lp.total,
      },
    }),
    makeResult("sun_sign", {
      value: raw.signKey,
      calculation_status: "CONDITIONAL",
      value_kind: "REPRESENTATIVE",
      dependency_ids: [dep("sun_longitude")],
      trace: raw.lon,
    }),
    makeResult("twelve_stage", {
      value: raw.stageKey,
      calculation_status: "CONDITIONAL",
      value_kind: "REPRESENTATIVE",
      dependency_ids: [dep("day_stem"), dep("month_branch")],
      trace: {
        stem_index: raw.dayStemIdx,
        branch_index: raw.monthBranchIdx,
        chosei_start_index: CHOSEI_START[raw.dayStemIdx],
        direction: raw.dayStemIdx % 2 === 0 ? "forward" : "reverse",
        stage_index: raw.stageIdx,
      },
    }),
    makeResult("day_pillar", {
      value: raw.dayPillar,
      calculation_status: "CONFIRMED",
      value_kind: "EXACT",
      dependency_ids: [],
      trace: { jdn: raw.jdn, day_index: raw.dayIdx },
    }),
    makeResult("day_stem", {
      value: raw.dayStem,
      calculation_status: "CONFIRMED",
      value_kind: "EXACT",
      dependency_ids: [dep("day_pillar")],
      trace: { day_index: raw.dayIdx, stem_index: raw.dayStemIdx },
    }),
    makeResult("month_branch", {
      value: raw.monthBranch,
      calculation_status: "CONDITIONAL",
      value_kind: "REPRESENTATIVE",
      dependency_ids: [dep("sun_longitude")],
      trace: {
        solar_longitude_deg: raw.lon,
        section_index: Math.floor(((((raw.lon - 315) % 360) + 360) % 360) / 30),
        branch_index: raw.monthBranchIdx,
      },
    }),
    makeResult("sun_longitude", {
      value: raw.lon,
      calculation_status: "CONDITIONAL",
      value_kind: "REPRESENTATIVE",
      dependency_ids: [],
      trace: { julian_day: raw.jd },
    }),
  ];
}
