// 第3段階 P1-08 の確認：文章計画の分離。
// - 基準7ケースで、章構成（役割と順序）が現行の鑑定書の構成と一致すること
// - 計画が契約検証を通過し、自然言語の文章を含まないこと
// - 参照する証拠が全て採用根拠へ解決できること
// - 悩みの選定（属性／フォールバック）が基準と一致し、派生値がデータとして保持されること
// - 不成立の結果からは計画が生成されないこと
import { readFileSync, readdirSync } from "node:fs";
import path from "node:path";
import { fileURLToPath } from "node:url";
import { validateNarrativePlan } from "../src/contracts/index.mjs";
import { computeMonpuBasic } from "../src/monpu/basic.mjs";
import { buildNarrativePlan } from "../src/narrative/index.mjs";

const here = path.dirname(fileURLToPath(import.meta.url));
const repoRoot = path.resolve(here, "..", "..");
const fixturesDir = path.join(repoRoot, "notes", "phase0-baseline", "fixtures");
const expectedDir = path.join(repoRoot, "notes", "phase0-baseline", "expected");

let passed = 0;
const failures = [];
function check(name, cond) {
  if (cond) passed += 1;
  else failures.push(name);
}
function eq(a, b) {
  return JSON.stringify(a) === JSON.stringify(b);
}

function birthInputFor(fx) {
  return {
    schema_version: "1.0",
    birth_date: { year: fx.birth.year, month: fx.birth.month, day: fx.birth.day },
    birth_time: null,
    birth_place: null,
    calendar: "gregorian",
    timezone: "Asia/Tokyo",
    reference_datetime: fx.reference.now_supplied,
    requested_system_id: "monpu",
    mode: "basic",
    calculation_mode: "compat",
    selected_systems: ["numerology", "western", "four_pillars"],
    rule_set_id: "monpu.basic.v1",
  };
}

// 基準成果物の章題から、文章計画の役割への対応を引く。
function roleOfTitle(title) {
  if (title === "あなたを形作るもの") return "intro";
  if (title === "あなたは、どんな人なのか") return "persona";
  if (title.startsWith("あなたの過去")) return "past";
  if (title.startsWith("あなたの現在")) return "present";
  if (title.startsWith("あなたの未来")) return "future";
  if (title === "あなたが向き合うべき悩み" || title === "今の時期に大切なこと") return "concern";
  if (title === "その悩みを乗り越える方法" || title === "その課題への向き合い方") return "remedy";
  if (title === "あなたへの最後の言葉") return "closing";
  return null;
}

const ID_LIKE = /^[A-Za-z0-9_.\-:]+$/;
function argsAreLanguageFree(args) {
  return Object.values(args).every((v) => {
    if (typeof v === "number" || typeof v === "boolean") return true;
    if (typeof v === "string") return ID_LIKE.test(v);
    if (v && typeof v === "object") return "ref_kind" in v && "ref_id" in v && "field" in v;
    return false;
  });
}

const fixtureFiles = readdirSync(fixturesDir).filter((f) => f.endsWith(".json")).sort();
for (const f of fixtureFiles) {
  const fx = JSON.parse(readFileSync(path.join(fixturesDir, f), "utf8"));
  const exp = JSON.parse(readFileSync(path.join(expectedDir, `${fx.case_id}.result.json`), "utf8"));
  const tag = fx.case_id;
  const input = birthInputFor(fx);
  const out = computeMonpuBasic(input);
  const built = buildNarrativePlan(out, input);

  check(`${tag}: 文章計画が生成される`, built.ok === true);
  if (!built.ok) continue;
  const plan = built.plan;

  check(`${tag}: NarrativePlan が契約検証を通過`, validateNarrativePlan(plan).ok);
  check(
    `${tag}: 章構成（役割と順序）が基準の鑑定書と一致`,
    eq(
      plan.chapters.map((c) => c.role),
      exp.chapters.map((c) => roleOfTitle(c.title)),
    ) && eq(plan.chapters.map((c) => c.order), exp.chapters.map((_, i) => i + 1)),
  );
  check(
    `${tag}: テンプレート引数に自然言語の文章を含まない`,
    plan.chapters.every((c) => argsAreLanguageFree(c.template_args)),
  );
  check(
    `${tag}: 参照する証拠が全て採用根拠へ解決できる`,
    plan.chapters.every((c) => c.evidence_ids.every((id) => out.integration_result.adopted_evidence_ids.includes(id))),
  );
  check(
    `${tag}: 悩みの選定が基準と一致`,
    plan.selected_concern_attribute_id === exp.concern.code &&
      plan.chapters.find((c) => c.role === "concern").template_args.variant === exp.concern.mode,
  );
  check(
    `${tag}: 寄与命術と派生値（年齢・区分）がデータとして保持される`,
    eq(plan.contributing_systems, ["numerology", "western", "four_pillars"]) &&
      plan.chapters.find((c) => c.role === "intro").template_args.age_years === exp.age &&
      plan.chapters.find((c) => c.role === "intro").template_args.age_stage_id === exp.age_stage.id,
  );
}

/* ===== 負例：不成立の結果からは計画を生成しない ===== */
{
  const fx = JSON.parse(readFileSync(path.join(fixturesDir, "G1.json"), "utf8"));
  const input = birthInputFor(fx);
  const out = computeMonpuBasic(input, {
    featurePermissions: { life_path: true, sun_sign: false, twelve_stage: true },
  });
  const built = buildNarrativePlan(out, input);
  check(
    "負例(不成立): 文章計画は生成されない",
    out.established === false && built.ok === false && built.errors.some((e) => e.code === "not_established"),
  );
}

if (failures.length > 0) {
  console.error(`stage3_narrative: ${failures.length} 件の失敗`);
  for (const f of failures) console.error(` - ${f}`);
  process.exit(1);
}
console.log(`stage3_narrative: ${passed} 件すべて合格`);
