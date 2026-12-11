// 監査提出物マニフェストの生成：対象ファイルの相対パス・サイズ・SHA-256 を記録する。
// 対象：phase1/ ツリー全ファイル、実装計画書、各段階の実施記録、提出パッケージ文書
// （マニフェスト自身は除く）。生成結果は notes/phase1-audit-package/submission_manifest.json。
import { createHash } from "node:crypto";
import fs from "node:fs";
import path from "node:path";
import { fileURLToPath } from "node:url";

const here = path.dirname(fileURLToPath(import.meta.url));
const phase1Root = path.resolve(here, "..");
const repoRoot = path.resolve(phase1Root, "..");
const pkgDir = path.join(repoRoot, "notes", "phase1-audit-package");
const manifestPath = path.join(pkgDir, "submission_manifest.json");

function listFiles(dir, base) {
  const out = [];
  for (const entry of fs.readdirSync(dir, { withFileTypes: true }).sort((a, b) => a.name.localeCompare(b.name))) {
    const p = path.join(dir, entry.name);
    if (entry.isDirectory()) out.push(...listFiles(p, base));
    else out.push(path.relative(base, p));
  }
  return out;
}

const targets = [];
targets.push(...listFiles(phase1Root, repoRoot).map((rel) => ({ rel, abs: path.join(repoRoot, rel) })));
for (const name of [
  "nenmon_phase1_implementation_plan.md",
  "nenmon_phase1_stage1_results.md",
  "nenmon_phase1_stage2_results.md",
  "nenmon_phase1_stage3_results.md",
  "nenmon_phase1_stage4_results.md",
]) {
  const abs = path.join(repoRoot, "notes", name);
  targets.push({ rel: path.relative(repoRoot, abs), abs });
}
for (const rel of listFiles(pkgDir, repoRoot)) {
  if (path.join(repoRoot, rel) === manifestPath) continue;
  targets.push({ rel, abs: path.join(repoRoot, rel) });
}

const files = targets
  .map(({ rel, abs }) => {
    const buf = fs.readFileSync(abs);
    return { path: rel, size_bytes: buf.length, sha256: createHash("sha256").update(buf).digest("hex") };
  })
  .sort((a, b) => a.path.localeCompare(b.path));

const manifest = {
  generated_at: "2026-12-11",
  scope: "Phase 1 implementation audit package: phase1/ tree, implementation plan, stage records 1-4, audit package documents (this manifest excluded)",
  file_count: files.length,
  total_size_bytes: files.reduce((s, f) => s + f.size_bytes, 0),
  files,
};
fs.writeFileSync(manifestPath, JSON.stringify(manifest, null, 2) + "\n");
console.log(`manifest: ${files.length} ファイル、合計 ${manifest.total_size_bytes} バイトを ${path.relative(repoRoot, manifestPath)} に記録しました`);
