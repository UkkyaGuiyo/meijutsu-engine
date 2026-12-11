// 第2段階 P1-04 の確認：正本データの等価性と翻訳対象一覧の確定。
// - 移行後の正本データが、凍結正本から再生成した内容と一致すること
// - 写像規則の目録（116件）が正本データの属性写像と一致すること
// - 翻訳対象一覧が再列挙した内容と一致し、全数が確定していること
import { readFileSync } from "node:fs";
import path from "node:path";
import { fileURLToPath } from "node:url";
import { buildAll, canonical, deepEqual } from "../build/migrate_content.mjs";
import { buildInventory } from "../build/inventory_i18n.mjs";

const here = path.dirname(fileURLToPath(import.meta.url));
const phase1Root = path.resolve(here, "..");

let passed = 0;
const failures = [];
function check(name, cond) {
  if (cond) passed += 1;
  else failures.push(name);
}

// ---- 移行データの等価性 ----
const { contentBuf, content, siteDefinitions, ruleCatalog } = buildAll();
const migratedContent = readFileSync(path.join(phase1Root, "data", "content", "content_data.json"));
check("content_data.json は凍結正本とバイト単位で一致", migratedContent.equals(contentBuf));
const migratedDefs = JSON.parse(readFileSync(path.join(phase1Root, "data", "content", "site_definitions.json"), "utf8"));
check("site_definitions.json は再抽出した実装内定義と一致", deepEqual(migratedDefs, siteDefinitions));
const migratedRules = JSON.parse(readFileSync(path.join(phase1Root, "data", "content", "interpretation_rules.json"), "utf8"));
check("interpretation_rules.json は再生成した目録と一致", deepEqual(migratedRules, ruleCatalog));

// ---- 規則目録の整合性 ----
check("写像規則は116件", ruleCatalog.count === 116 && ruleCatalog.rules.length === 116);
let mappingEntries = 0;
for (const feature of ["life_path", "sun_sign", "twelve_stage"]) {
  for (const el of Object.values(content.element_texts[feature])) mappingEntries += el.attributes.length;
}
check("規則件数は35要素の属性写像の総数と一致", mappingEntries === 116);
check(
  "全規則が対象要素の属性リストに実在する",
  ruleCatalog.rules.every((r) => content.element_texts[r.source_feature_id][r.element_key].attributes.includes(r.attribute_id)),
);
check(
  "規則 ID に重複が無い",
  new Set(ruleCatalog.rules.map((r) => r.rule_id)).size === ruleCatalog.rules.length,
);
// 属性の掲載順：各要素の規則の並びが、正本 JSON の attributes 配列順と一致すること。
let orderOk = true;
for (const feature of ["life_path", "sun_sign", "twelve_stage"]) {
  for (const [key, el] of Object.entries(content.element_texts[feature])) {
    const seq = ruleCatalog.rules
      .filter((r) => r.source_feature_id === feature && r.element_key === key)
      .map((r) => r.attribute_id);
    if (JSON.stringify(seq) !== JSON.stringify(el.attributes)) orderOk = false;
  }
}
check("規則の並びは正本 JSON の属性配列順を維持", orderOk);

// ---- 登録簿への反映 ----
const registry = JSON.parse(readFileSync(path.join(phase1Root, "data", "registry.json"), "utf8"));
check(
  "登録簿の解釈規則は目録と同件数・同 ID",
  registry.interpretation_rules.length === ruleCatalog.rules.length &&
    registry.interpretation_rules.every((r, i) => r.rule_id === ruleCatalog.rules[i].rule_id),
);

// ---- 翻訳対象一覧 ----
const inventory = buildInventory();
const inventoryFile = JSON.parse(
  readFileSync(path.join(phase1Root, "data", "resources", "translation_inventory.json"), "utf8"),
);
check("翻訳対象一覧は再列挙した内容と一致", canonical(inventoryFile) === canonical(inventory));
check("翻訳対象の全数が確定している", inventoryFile.total === inventoryFile.items.length && inventoryFile.total > 0);
check(
  "翻訳対象の分類別件数の合計が全数と一致",
  Object.values(inventoryFile.counts_by_category).reduce((a, b) => a + b, 0) === inventoryFile.total,
);
check(
  "翻訳対象の ID に重複が無い",
  new Set(inventoryFile.items.map((it) => it.id)).size === inventoryFile.items.length,
);
check(
  "章題・注意文・UI 文が一覧に含まれる",
  inventoryFile.counts_by_category.code_text > 0 &&
    inventoryFile.counts_by_category.ui_text > 0 &&
    inventoryFile.counts_by_category.age_stage_meta > 0,
);

if (failures.length > 0) {
  console.error(`stage2_content: ${failures.length} 件の失敗`);
  for (const f of failures) console.error(` - ${f}`);
  process.exit(1);
}
console.log(`stage2_content: ${passed} 件すべて合格`);
