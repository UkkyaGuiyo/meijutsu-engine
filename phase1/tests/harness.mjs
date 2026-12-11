// 試験ハーネス：検証環境の確認項目をまとめて実行する入口。
// 凍結正本の照合、第1段階の動作確認、第2段階（P1-04〜P1-06）の照合、
// 第3段階（P1-07〜P1-09）の照合を実行する。
// 回帰試験・日英一致試験の正式な組み込みは P1-12 で行う。
import { spawnSync } from "node:child_process";
import path from "node:path";
import { fileURLToPath } from "node:url";

const here = path.dirname(fileURLToPath(import.meta.url));
const targets = [
  "frozen_check.mjs",
  "smoke.mjs",
  "stage2_content.mjs",
  "stage2_calc.mjs",
  "stage2_monpu.mjs",
  "stage3_permission.mjs",
  "stage3_narrative.mjs",
  "stage3_report_ja.mjs",
  "stage4_en.mjs",
  "stage4_ui.mjs",
  "regression.mjs",
  "bilingual.mjs",
  "fix460.mjs",
  "fix461.mjs",
  "fix462.mjs",
  "fix463.mjs",
  "fix464.mjs",
];
let failed = 0;
for (const t of targets) {
  const r = spawnSync(process.execPath, [path.join(here, t)], { stdio: "inherit" });
  if (r.status !== 0) failed += 1;
}
if (failed > 0) {
  console.error(`harness: ${failed} 件の確認が失敗しました`);
  process.exit(1);
}
console.log("harness: 全ての確認が合格しました");
