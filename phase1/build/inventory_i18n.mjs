#!/usr/bin/env node
/*
 * P1-04 翻訳対象の棚卸しスクリプト。
 *
 * 翻訳対象（設計書 v2 §10.2）を、ID 対応つきの一覧として機械的に列挙し、
 * phase1/data/resources/translation_inventory.json を生成する。
 *
 * 列挙の方法:
 * - data: 移行後の正本データ（data/content/content_data.json と
 *   data/content/site_definitions.json）の文字列リーフを全て列挙する（1リーフ = 1項目）。
 * - code: 凍結正本 site/index.html のスクリプト部分から、データ定義
 *   （CONTENT／AGE_STAGES の JSON 埋め込み）を除いた残りのコードに含まれる
 *   日本語文字列リテラルを列挙する（連結断片単位。同文は1件として数え、
 *   データ側に同一文が既にあるものは重複として除く）。
 * - ui: 同じ HTML のマークアップ部分（script／style を除く）のテキスト行を列挙する
 *   （同文は1件として数え、既出のものは除く）。
 *
 * 使い方:
 *   node build/inventory_i18n.mjs          生成
 *   node build/inventory_i18n.mjs --check  再列挙して生成物と一致するか照合する
 */
import fs from "node:fs";
import path from "node:path";
import { fileURLToPath } from "node:url";
import { canonical } from "./migrate_content.mjs";

const here = path.dirname(fileURLToPath(import.meta.url));
const phase1Root = path.resolve(here, "..");
const repoRoot = path.resolve(phase1Root, "..");
const OUT = path.join(phase1Root, "data", "resources", "translation_inventory.json");

const HAS_JA = /[぀-ヿ㐀-鿿ｦ-ﾝ]/;

function walkStrings(obj, base, out) {
  if (typeof obj === "string") {
    out.push({ id: base, text: obj });
    return;
  }
  if (Array.isArray(obj)) {
    obj.forEach((v, i) => walkStrings(v, `${base}[${i}]`, out));
    return;
  }
  if (obj && typeof obj === "object") {
    for (const k of Object.keys(obj)) walkStrings(obj[k], base ? `${base}.${k}` : k, out);
  }
}

function categoryOf(id) {
  if (id.startsWith("content.element_texts.")) return "element_text";
  if (id.startsWith("content.attributes.")) return "attribute";
  if (id.startsWith("content.assembly.")) return "assembly";
  if (id.startsWith("content.age_stages.stages")) return "age_stage";
  if (id.startsWith("content.age_stages.stage_narratives")) return "stage_narrative";
  if (id.startsWith("content.age_stages.attribute_concerns")) return "attribute_concern";
  if (id.startsWith("content.age_stages.")) return "age_stage_meta";
  if (id.startsWith("content.meta.")) return "meta";
  if (id.startsWith("defs.attr_phrase.")) return "attr_phrase";
  if (id.startsWith("defs.condition_text.")) return "condition_text";
  if (id.startsWith("defs.role_label.")) return "role_label";
  if (id.startsWith("defs.calculation_constants.sign_ja.")) return "sign_name";
  if (id.startsWith("defs.")) return "site_definition";
  return "other";
}

export function buildInventory() {
  const content = JSON.parse(fs.readFileSync(path.join(phase1Root, "data", "content", "content_data.json"), "utf8"));
  const defs = JSON.parse(fs.readFileSync(path.join(phase1Root, "data", "content", "site_definitions.json"), "utf8"));

  const items = [];
  const dataLeaves = [];
  walkStrings(content, "content", dataLeaves);
  walkStrings(defs, "defs", dataLeaves);
  // site_definitions の purpose／source 等の管理文は翻訳対象ではないため除く。
  const dataItems = dataLeaves.filter(
    (it) =>
      HAS_JA.test(it.text) &&
      !it.id.startsWith("defs.purpose") &&
      !it.id.startsWith("defs.source") &&
      !it.id.startsWith("defs.version"),
  );
  for (const it of dataItems) items.push({ id: it.id, category: categoryOf(it.id), text: it.text });

  const seenTexts = new Set(items.map((it) => it.text));

  // --- code: スクリプト部分（データ定義を除く）の日本語文字列リテラル ---
  const html = fs.readFileSync(path.join(repoRoot, "site", "index.html"), "utf8");
  const s0 = html.indexOf("<script>") + "<script>".length;
  const s1 = html.indexOf("</script>", s0);
  const script = html.slice(s0, s1);
  const blobStart = script.indexOf("var CONTENT =");
  const blobEnd = script.indexOf("var ATTR_PHRASE =");
  const codePart = script.slice(0, blobStart) + script.slice(blobEnd);
  const literalRe = /"((?:[^"\\]|\\.)*)"|'((?:[^'\\]|\\.)*)'/g;
  let m;
  let codeIdx = 0;
  while ((m = literalRe.exec(codePart)) !== null) {
    const raw = m[1] !== undefined ? m[1] : m[2];
    let text;
    try {
      text = JSON.parse(`"${raw.replace(/"/g, '\\"')}"`);
    } catch {
      text = raw;
    }
    if (!HAS_JA.test(text)) continue;
    if (seenTexts.has(text)) continue;
    seenTexts.add(text);
    codeIdx += 1;
    items.push({ id: `code.literal[${codeIdx}]`, category: "code_text", text });
  }

  // --- ui: マークアップ部分のテキスト行 ---
  const markup = html
    .replace(/<script[\s\S]*?<\/script>/g, "")
    .replace(/<style[\s\S]*?<\/style>/g, "")
    .replace(/<[^>]+>/g, "\n")
    .split("\n")
    .map((l) => l.trim())
    .filter((l) => l.length > 0 && HAS_JA.test(l));
  let uiIdx = 0;
  for (const line of markup) {
    if (seenTexts.has(line)) continue;
    seenTexts.add(line);
    uiIdx += 1;
    items.push({ id: `ui.line[${uiIdx}]`, category: "ui_text", text: line });
  }

  const counts = {};
  for (const it of items) counts[it.category] = (counts[it.category] || 0) + 1;
  return {
    purpose:
      "翻訳対象の一覧（設計書 v2 §10.2）。P1-10（言語層・英語と用語辞書）が消費する棚卸しであり、翻訳そのものは含まない。",
    method:
      "data は正本データの文字列リーフのうち日本語を含むものを全数列挙（1リーフ = 1項目）。識別子・属性コード等の言語非依存の文字列は翻訳対象に含めない。code は凍結正本のスクリプト（データ定義を除く）の日本語文字列リテラルを連結断片単位で列挙し、同文は1件、データ側と同一文のものは重複として除いた。ui はマークアップのテキスト行を同条件で列挙した。",
    exclusions: [
      "data/content/interpretation_rules.json の basis 等の管理文（同一文の繰り返しであり、利用者向け文章ではない）は翻訳対象に含めない。",
      "site_definitions.json の purpose／source 等の管理文は翻訳対象に含めない。",
      "年齢区分×属性の論理上の組み合わせ（設計書 v2 §10.2 の言う480項目規模）は、実データでは属性単位の表（16属性×3項目 = 48項目）として存在するため、実在する項目のみを数える（限定訂正記録兼追加設計補遺 §3）。",
    ],
    total: items.length,
    counts_by_category: counts,
    items,
  };
}

function main() {
  const check = process.argv.includes("--check");
  const inventory = buildInventory();
  if (check) {
    if (!fs.existsSync(OUT)) {
      console.error("translation_inventory.json が無い");
      process.exit(1);
    }
    const actual = JSON.parse(fs.readFileSync(OUT, "utf8"));
    if (canonical(actual) !== canonical(inventory)) {
      console.error("翻訳対象一覧が再列挙した内容と一致しません");
      process.exit(1);
    }
    console.log(`翻訳対象一覧の照合: 一致（全 ${inventory.total} 件）`);
    return;
  }
  fs.mkdirSync(path.dirname(OUT), { recursive: true });
  fs.writeFileSync(OUT, JSON.stringify(inventory, null, 2) + "\n");
  console.log(`翻訳対象: 全 ${inventory.total} 件`);
  for (const [k, v] of Object.entries(inventory.counts_by_category).sort()) console.log(` - ${k}: ${v}`);
}

if (process.argv[1] && path.resolve(process.argv[1]) === fileURLToPath(import.meta.url)) main();
