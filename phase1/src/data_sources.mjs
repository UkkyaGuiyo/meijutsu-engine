// Phase 1 正本データ（phase1/data/content/）の読み込み基盤。
// 移行後の正本データはここを経由して読む。凍結正本（site/、reading/）は読まない。
import { readFileSync } from "node:fs";
import path from "node:path";
import { fileURLToPath } from "node:url";

const contentDir = path.resolve(path.dirname(fileURLToPath(import.meta.url)), "..", "data", "content");

const cache = new Map();
function loadJson(name) {
  if (!cache.has(name)) {
    cache.set(name, JSON.parse(readFileSync(path.join(contentDir, name), "utf8")));
  }
  return cache.get(name);
}

export function loadContentData() {
  return loadJson("content_data.json");
}

export function loadSiteDefinitions() {
  return loadJson("site_definitions.json");
}

export function loadRuleCatalog() {
  return loadJson("interpretation_rules.json");
}
