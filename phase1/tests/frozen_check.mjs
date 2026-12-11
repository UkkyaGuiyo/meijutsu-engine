// 凍結正本の保全確認：Phase 0 基準成果物マニフェストの記載値と、
// phase1/records/frozen_hashes.json の固定記録の双方と照合する。
// 凍結対象へは読み取りのみ行い、書き込まない。
import { createHash } from "node:crypto";
import { readFile } from "node:fs/promises";
import path from "node:path";
import { fileURLToPath } from "node:url";

const repoRoot = path.resolve(path.dirname(fileURLToPath(import.meta.url)), "..", "..");
const manifestPath = path.join(repoRoot, "notes/phase0-baseline/manifest.json");
const recordPath = path.join(repoRoot, "phase1/records/frozen_hashes.json");

async function sha256Of(relPath) {
  const buf = await readFile(path.join(repoRoot, relPath));
  return { size: buf.length, sha256: createHash("sha256").update(buf).digest("hex") };
}

export async function checkFrozen() {
  const failures = [];
  const manifest = JSON.parse(await readFile(manifestPath, "utf8"));
  const listed = [...manifest.target_files, ...manifest.artifacts];
  for (const entry of listed) {
    const actual = await sha256Of(entry.path);
    if (actual.size !== entry.size_bytes || actual.sha256 !== entry.sha256) {
      failures.push(`${entry.path}: 基準マニフェストと不一致 (size ${actual.size}/${entry.size_bytes}, sha256 ${actual.sha256})`);
    }
  }
  // マニフェスト自体は自己言及できないため、phase1 側の固定記録と照合する。
  let record = null;
  try {
    record = JSON.parse(await readFile(recordPath, "utf8"));
  } catch {
    failures.push("phase1/records/frozen_hashes.json が無い（固定記録が未作成）");
  }
  if (record) {
    for (const entry of record.files) {
      const actual = await sha256Of(entry.path);
      if (actual.size !== entry.size_bytes || actual.sha256 !== entry.sha256) {
        failures.push(`${entry.path}: 固定記録と不一致 (size ${actual.size}/${entry.size_bytes}, sha256 ${actual.sha256})`);
      }
    }
  }
  return failures;
}

if (import.meta.url === `file://${process.argv[1]}`) {
  const failures = await checkFrozen();
  if (failures.length > 0) {
    console.error("凍結正本の照合に失敗しました:");
    for (const f of failures) console.error(` - ${f}`);
    process.exit(1);
  }
  console.log("凍結正本の照合: 全件一致");
}
