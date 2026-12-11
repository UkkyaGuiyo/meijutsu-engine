#!/usr/bin/env node
/*
* 年月日紋譜 Phase 0 基準成果物 ― 再現スクリプト
*
* 現行サイト (site/index.html) の計算・統合・文章生成の処理を無変更で実行し、
* ゴールデンケース G1〜G7 の基準出力を再現する。
*
* 使い方:
* node reproduce_baseline.mjs 検証モード: expected/ と照合し、一致すれば終了コード 0
* node reproduce_baseline.mjs --write 生成モード: expected/ を再生成する
*
* 再現条件:
* - 基準日は 2026-12-11 (Asia/Tokyo) に固定する。
* - サイトの「いま」供給点 tokyoNow() へ渡る現在日時は 2026-12-11T12:00:00+09:00 に固定する
* (Date の無引数生成と Date.now() を固定値へ差し替える。サイト側の関数は一切変更しない)。
* - DOM 依存部のみスタブに置換し、計算・生成関数はサイトのスクリプトをそのまま評価する。
*/
process.env.TZ = "Asia/Tokyo";
import fs from "node:fs";
import path from "node:path";
import url from "node:url";

const HERE = path.dirname(url.fileURLToPath(import.meta.url));
const ROOT = path.resolve(HERE, "..", "..");
const SITE = path.join(ROOT, "site", "index.html");
const FIXTURES_DIR = path.join(HERE, "fixtures");
const EXPECTED_DIR = path.join(HERE, "expected");

export const REFERENCE = {
date: "2026-12-11",
timezone: "Asia/Tokyo",
now_supplied: "2026-12-11T12:00:00+09:00"
};

const FIXED_MS = new Date(REFERENCE.now_supplied).getTime();
const RealDate = Date;
class FixedDate extends RealDate {
constructor(...args) { if (args.length === 0) super(FIXED_MS); else super(...args);}
static now() { return FIXED_MS;}
}
globalThis.Date = FixedDate;

/* DOM スタブ（フォーム初期化が触る最小限のみ） */
function makeEl() {
return {
value: "", textContent: "", innerHTML: "",
classList: { add() {}, remove() {}},
addEventListener() {}, appendChild() {}, scrollIntoView() {}
};
}
const els = {};
globalThis.document = {
getElementById(id) { return els[id] || (els[id] = makeEl());},
createElement() { return makeEl();},
querySelectorAll() { return [];}
};

/* サイトの第1スクリプトを取り出して評価し、内部関数への参照を得る（関数本体は無変更） */
const html = fs.readFileSync(SITE, "utf8");
const s0 = html.indexOf("<script>") + "<script>".length;
const s1 = html.indexOf("</script>", s0);
if (s0 < "<script>".length || s1 < 0) throw new Error("main script block not found in site/index.html");
const src = html.slice(s0, s1);
const api = eval(src + "\n;({ computeChart, buildReading, fullAge, tokyoNow, detectConflicts, resolveConflict, sortAttrs, CONTENT, AGE_STAGES});");

function classifyResolution(sentence) {
if (sentence === null) return "G_undefined";
if (sentence.startsWith("判断の段階では")) return "D_stage_separation";
if (sentence.startsWith("普段は")) return "C_condition_switch";
if (sentence.startsWith("同じ場面で")) return "F_priority";
return "UNKNOWN_PATTERN";
}

export function runCase(fx) {
const { year, month, day} = fx.birth;
const now = api.tokyoNow();
const chart = api.computeChart(year, month, day);
const age = api.fullAge(year, month, day, now);
const r = api.buildReading(year, month, day, chart, age);

const sorted = api.sortAttrs(r.counts, Object.keys(r.counts));
const conflicts = api.detectConflicts(r.counts).map((cf, idx) => {
const sentence = api.resolveConflict(cf, r.counts);
return {
axis_code: cf.axis_code, a: cf.a, b: cf.b,
resolution_type: classifyResolution(sentence),
resolution_text: sentence,
attempted_in_chapter1: idx < 2,
included_in_chapter1: sentence!== null && idx < 2
};
});
/* 悩み選定の競合分岐フラグは buildReading の戻り値に含まれないため、
サイト実装と同一条件（競合の両極がともに count>=2）を counts から再導出する */
const concernIsConflict = r.concernCode!== null &&
conflicts.some(cf => r.counts[cf.a].count >= 2 && r.counts[cf.b].count >= 2);

const counts = {};
for (const code of Object.keys(r.counts).sort()) {
counts[code] = { count: r.counts[code].count, sources: r.counts[code].sources.slice()};
}
const totalChars = r.chapters.reduce((s, ch) => s + ch.body.reduce((a, p) => a + p.length, 0), 0);

return {
case_id: fx.case_id,
input: { year, month, day},
reference: {...REFERENCE},
age,
age_stage: { id: r.curStage.id, name: r.curStage.name},
life_path: {
result: chart.lp.result, total: chart.lp.total,
steps: { month: chart.lp.ms, day: chart.lp.ds, year: chart.lp.ys, final: chart.lp.fs}
},
solar_longitude_deg: chart.lon,
sun_sign: { key: chart.signKey, name_ja: r.signJa},
day_pillar: chart.dayPillar,
day_stem: chart.dayStem,
month_branch: chart.monthBranch,
twelve_stage: { key: chart.stageKey, name_ja: chart.stageName},
elements: [
{ role: "life_path", key: String(chart.lp.result), attributes: r.lpData.attributes.slice()},
{ role: "sun_sign", key: chart.signKey, attributes: r.sunData.attributes.slice()},
{ role: "twelve_stage", key: chart.stageKey, attributes: r.stageData.attributes.slice()}
],
attribute_counts: counts,
sorted_attributes: sorted,
core: r.core,
second: sorted.length > 1? sorted[1]: r.core,
reinforced: r.reinforced.slice(),
conflicts,
concern: {
code: r.concernCode,
is_conflict_driven: concernIsConflict,
mode: r.concernCode!== null? "attribute": "stage_fallback"
},
chapters: r.chapters.map(ch => ({ no: ch.no, title: ch.title, paragraphs: ch.body.slice()})),
total_chars_body: totalChars
};
}

export function renderReading(result) {
const parts = result.chapters.map(ch =>
"" + ch.title + "\n" + ch.paragraphs.join("\n\n"));
return parts.join("\n\n") + "\n";
}

function main() {
const write = process.argv.includes("--write");
const fixtureFiles = fs.readdirSync(FIXTURES_DIR).filter(f => f.endsWith(".json")).sort();
let failures = 0;
for (const f of fixtureFiles) {
const fx = JSON.parse(fs.readFileSync(path.join(FIXTURES_DIR, f), "utf8"));
const result = runCase(fx);
const resultJson = JSON.stringify(result, null, 2) + "\n";
const reading = renderReading(result);
const rp = path.join(EXPECTED_DIR, fx.case_id + ".result.json");
const tp = path.join(EXPECTED_DIR, fx.case_id + ".reading.txt");
if (write) {
fs.writeFileSync(rp, resultJson);
fs.writeFileSync(tp, reading);
console.log(fx.case_id + ": written");
} else {
const okR = fs.existsSync(rp) && fs.readFileSync(rp, "utf8") === resultJson;
const okT = fs.existsSync(tp) && fs.readFileSync(tp, "utf8") === reading;
console.log(fx.case_id + ": result=" + (okR? "MATCH": "MISMATCH") + " reading=" + (okT? "MATCH": "MISMATCH"));
if (!okR ||!okT) failures++;
}
}
if (!write) {
console.log(failures === 0? "ALL MATCH": failures + " case(s) MISMATCH");
process.exit(failures === 0? 0: 1);
}
}

if (process.argv[1] && path.resolve(process.argv[1]) === url.fileURLToPath(import.meta.url)) main();
