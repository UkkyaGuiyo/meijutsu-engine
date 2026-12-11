#!/usr/bin/env node
/*
 * P1-04 正本データ移行スクリプト。
 *
 * 凍結正本（reading/content_data.json、site/index.html）から、Phase 1 系統の
 * 正本データ（phase1/data/content/）を生成する。凍結正本へは読み取りのみ行う。
 *
 * 生成物:
 * - data/content/content_data.json        凍結正本のバイト単位の複製
 * - data/content/site_definitions.json     サイト実装内にのみ存在した定義の正本化（U2-08）
 * - data/content/interpretation_rules.json 要素→属性の写像規則の目録（改訂補遺 改訂3 §3.6 の付番単位）
 *
 * 使い方:
 *   node build/migrate_content.mjs          生成（既存の生成物があれば上書きする）
 *   node build/migrate_content.mjs --check  生成物と正本の等価性を照合する（書き込まない）
 */
import { createHash } from "node:crypto";
import fs from "node:fs";
import path from "node:path";
import { fileURLToPath } from "node:url";

const here = path.dirname(fileURLToPath(import.meta.url));
const phase1Root = path.resolve(here, "..");
const repoRoot = path.resolve(phase1Root, "..");
const CONTENT_SRC = path.join(repoRoot, "reading", "content_data.json");
const SITE_SRC = path.join(repoRoot, "site", "index.html");
const OUT_DIR = path.join(phase1Root, "data", "content");

export const AXIS_FEATURES = [
  { feature_id: "life_path", system_id: "numerology" },
  { feature_id: "sun_sign", system_id: "western" },
  { feature_id: "twelve_stage", system_id: "four_pillars" },
];

export function sha256(buf) {
  return createHash("sha256").update(buf).digest("hex");
}

// キーを再帰的に整列した正準形で深い等価性を比較する。
export function canonical(v) {
  if (Array.isArray(v)) return `[${v.map(canonical).join(",")}]`;
  if (v && typeof v === "object") {
    return `{${Object.keys(v)
      .sort()
      .map((k) => `${JSON.stringify(k)}:${canonical(v[k])}`)
      .join(",")}}`;
  }
  return JSON.stringify(v);
}
export function deepEqual(a, b) {
  return canonical(a) === canonical(b);
}

/*
 * 凍結した site/index.html の第1スクリプトを、DOM スタブのもとで無変更に評価し、
 * 実装内定義への参照を得る（Phase 0 基準成果物の再現スクリプトと同じ手法）。
 */
export function extractSiteInternals() {
  const html = fs.readFileSync(SITE_SRC, "utf8");
  const s0 = html.indexOf("<script>") + "<script>".length;
  const s1 = html.indexOf("</script>", s0);
  if (s0 < "<script>".length || s1 < 0) throw new Error("main script block not found in site/index.html");
  const src = html.slice(s0, s1);

  const RealDate = Date;
  const FIXED_MS = new RealDate("2026-12-11T12:00:00+09:00").getTime();
  class FixedDate extends RealDate {
    constructor(...args) {
      if (args.length === 0) super(FIXED_MS);
      else super(...args);
    }
    static now() {
      return FIXED_MS;
    }
  }
  const prevDate = globalThis.Date;
  const prevDocument = globalThis.document;
  globalThis.Date = FixedDate;
  function makeEl() {
    return {
      value: "",
      textContent: "",
      innerHTML: "",
      classList: { add() {}, remove() {} },
      addEventListener() {},
      appendChild() {},
      scrollIntoView() {},
    };
  }
  const els = {};
  globalThis.document = {
    getElementById(id) {
      return els[id] || (els[id] = makeEl());
    },
    createElement() {
      return makeEl();
    },
    querySelectorAll() {
      return [];
    },
  };
  try {
    return eval(
      src +
        "\n;({ CONTENT, AGE_STAGES, ATTR_PHRASE, STAGE_RELEVANCE, ROLE_ORDER, ROLE_LABEL," +
        " JUDGE_SET, EXEC_SET, CONDITION_AXES, CONDITION_TEXT, STEMS, BRANCHES, CHOSEI_START," +
        " STAGE_KEYS, SIGN_KEYS, SIGN_JA, MASTERS, WEEKDAYS });",
    );
  } finally {
    globalThis.Date = prevDate;
    if (prevDocument === undefined) delete globalThis.document;
    else globalThis.document = prevDocument;
  }
}

function keySet(obj) {
  return Object.keys(obj).sort();
}

export function buildSiteDefinitions(site, siteSha256) {
  return {
    purpose:
      "サイト実装内にのみ存在した定義の正本。凍結正本 site/index.html の実装内定義を抽出し、Phase 1 系統の正本として一か所に定めたもの（U2-08）。値の変更は行っていない。",
    source: {
      file: "site/index.html",
      sha256: siteSha256,
      note: "抽出は移行スクリプト（build/migrate_content.mjs）が凍結正本を無変更で評価して行う。--check で再抽出と比較できる。",
    },
    version: "1.0",
    // M11.2 の選定順位に使う、年齢区分ごとの関連属性リスト（掲載順が意味を持つ）。
    stage_relevance: site.STAGE_RELEVANCE,
    // M08 の核の短い句（属性ごと）。
    attr_phrase: site.ATTR_PHRASE,
    // M04 の役割優先順位と、根拠表示に使う役割名。
    role_order: site.ROLE_ORDER,
    role_label: site.ROLE_LABEL,
    // M07.1 類型D の判定集合（サイト実装では {属性コード: 1} の写像。正本ではコードの配列として保持する）。
    judge_set: keySet(site.JUDGE_SET),
    exec_set: keySet(site.EXEC_SET),
    // M07.2 類型C の対象軸と条件文（条件文は8軸分すべて定義されているが、実装で使われるのは condition_axes の3軸分のみ）。
    condition_axes: keySet(site.CONDITION_AXES),
    condition_text: site.CONDITION_TEXT,
    // M02 の計算定数。
    calculation_constants: {
      stems: site.STEMS,
      branches: site.BRANCHES,
      chosei_start: site.CHOSEI_START,
      stage_keys: site.STAGE_KEYS,
      sign_keys: site.SIGN_KEYS,
      sign_ja: site.SIGN_JA,
      masters: site.MASTERS,
      weekdays: site.WEEKDAYS,
    },
  };
}

export function ruleIdFor(featureId, elementKey, attributeId) {
  return `attribute_map.${featureId}.${elementKey}.${attributeId}`;
}

export function buildRuleCatalog(content) {
  const rules = [];
  for (const { feature_id, system_id } of AXIS_FEATURES) {
    const elements = content.element_texts[feature_id];
    for (const elementKey of Object.keys(elements)) {
      for (const attributeId of elements[elementKey].attributes) {
        rules.push({
          rule_id: ruleIdFor(feature_id, elementKey, attributeId),
          source_system_id: system_id,
          source_feature_id: feature_id,
          element_key: elementKey,
          attribute_id: attributeId,
          publication_permission: "INTEGRATION_ALLOWED",
          integration_permission: "allowed",
          basis:
            "改訂補遺 改訂1 §1.3 の継承範囲（現行データの要素→属性の写像）。現行サイトで実際に使用されている写像のみを登録する。",
        });
      }
    }
  }
  return {
    purpose:
      "要素→属性の写像規則の目録。解釈規則 ID は「1つの計算要素が1つの意味属性を出力する写像の1件」を1単位として付番する（改訂補遺 改訂3 §3.6）。",
    rule_id_format: "attribute_map.<source_feature_id>.<element_key>.<attribute_id>",
    source: {
      file: "phase1/data/content/content_data.json",
      note: "element_texts の attributes 配列から機械生成する。掲載順は正本 JSON の配列順を維持する。",
    },
    version: "1.0",
    count: rules.length,
    rules,
  };
}

export function buildAll() {
  const contentBuf = fs.readFileSync(CONTENT_SRC);
  const content = JSON.parse(contentBuf.toString("utf8"));
  const siteBuf = fs.readFileSync(SITE_SRC);
  const site = extractSiteInternals();
  return {
    contentBuf,
    content,
    siteDefinitions: buildSiteDefinitions(site, sha256(siteBuf)),
    ruleCatalog: buildRuleCatalog(content),
    embeddedContent: site.CONTENT,
    embeddedAgeStages: site.AGE_STAGES,
  };
}

function writeJson(file, obj) {
  fs.writeFileSync(file, JSON.stringify(obj, null, 2) + "\n");
}

function main() {
  const check = process.argv.includes("--check");
  const { contentBuf, content, siteDefinitions, ruleCatalog, embeddedContent, embeddedAgeStages } = buildAll();

  // 埋め込みデータと正本 JSON の一致（Phase 0 で照合済みの事実の再確認）。
  // サイト側では CONTENT と AGE_STAGES が別変数であり、CONTENT は
  // content_data.json から age_stages を除いた部分と一致する。
  const { age_stages: _dropped, ...contentWithoutStages } = content;
  if (!deepEqual(embeddedContent, contentWithoutStages)) {
    console.error("サイト埋め込み CONTENT と reading/content_data.json（age_stages を除く）が一致しません");
    process.exit(1);
  }
  if (!deepEqual(embeddedAgeStages, content.age_stages)) {
    console.error("サイト埋め込み AGE_STAGES と reading/content_data.json の age_stages が一致しません");
    process.exit(1);
  }

  const contentOut = path.join(OUT_DIR, "content_data.json");
  const defsOut = path.join(OUT_DIR, "site_definitions.json");
  const rulesOut = path.join(OUT_DIR, "interpretation_rules.json");

  if (check) {
    const failures = [];
    if (!fs.existsSync(contentOut) || !fs.readFileSync(contentOut).equals(contentBuf)) {
      failures.push("content_data.json: 凍結正本とバイト単位で一致しない");
    }
    for (const [file, expected] of [
      [defsOut, siteDefinitions],
      [rulesOut, ruleCatalog],
    ]) {
      if (!fs.existsSync(file)) {
        failures.push(`${path.basename(file)}: 生成物が無い`);
        continue;
      }
      const actual = JSON.parse(fs.readFileSync(file, "utf8"));
      if (!deepEqual(actual, expected)) failures.push(`${path.basename(file)}: 正本から再生成した内容と一致しない`);
    }
    if (failures.length > 0) {
      console.error("正本データの照合に失敗しました:");
      for (const f of failures) console.error(` - ${f}`);
      process.exit(1);
    }
    console.log("正本データの照合: 全件一致");
    return;
  }

  fs.mkdirSync(OUT_DIR, { recursive: true });
  fs.copyFileSync(CONTENT_SRC, contentOut);
  writeJson(defsOut, siteDefinitions);
  writeJson(rulesOut, ruleCatalog);
  console.log(`content_data.json: ${contentBuf.length} B, sha256 ${sha256(contentBuf)}`);
  console.log(`site_definitions.json: ${fs.statSync(defsOut).size} B`);
  console.log(`interpretation_rules.json: ${fs.statSync(rulesOut).size} B, 規則 ${ruleCatalog.count} 件`);
}

if (process.argv[1] && path.resolve(process.argv[1]) === fileURLToPath(import.meta.url)) main();
