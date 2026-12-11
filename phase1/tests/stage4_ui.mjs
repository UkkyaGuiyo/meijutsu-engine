// 第4段階 P1-11 の確認：結果画面と URL（検証環境）。
// - ビルドが成功し、混入検査の記録が合格であること
// - 日本語（ルート）と英語（/en/）のページが生成され、hreflang が相互参照すること
// - 言語切替リンクと厳密モード未実装の明示があること
// - バンドル（dist/assets）の実装で実際に鑑定書が生成できること（ブラウザと同じモジュール）
// - ローカル配信で両ページが 200 を返すこと
import { spawn, spawnSync } from "node:child_process";
import { existsSync, readFileSync } from "node:fs";
import path from "node:path";
import { fileURLToPath, pathToFileURL } from "node:url";

const here = path.dirname(fileURLToPath(import.meta.url));
const phase1Root = path.resolve(here, "..");

let passed = 0;
const failures = [];
function check(name, cond, detail = "") {
  if (cond) passed += 1;
  else failures.push(detail ? `${name} :: ${detail}` : name);
}

/* ===== ビルド ===== */
{
  const r = spawnSync(process.execPath, [path.join(phase1Root, "build", "build.mjs")], { encoding: "utf8" });
  check("ビルドが成功する", r.status === 0, (r.stderr || "").slice(0, 400));
  const record = JSON.parse(readFileSync(path.join(phase1Root, "records", "build_contamination_check.json"), "utf8"));
  check("混入検査の記録が合格（検出0件）", record.ok === true && record.findings.length === 0);
  check("混入検査の対象に日英ページが含まれる", record.files_checked.includes("index.html") && record.files_checked.includes("en/index.html"));
}

/* ===== ページ ===== */
const jaHtml = readFileSync(path.join(phase1Root, "dist", "index.html"), "utf8");
const enHtml = readFileSync(path.join(phase1Root, "dist", "en", "index.html"), "utf8");
check("日本語ページがルートに生成される", jaHtml.includes('<html lang="ja">') && jaHtml.includes('src="./assets/app.mjs"'));
check("英語ページが /en/ に生成される", enHtml.includes('<html lang="en">') && enHtml.includes('src="../assets/app.mjs"'));
for (const [name, html] of [["ja", jaHtml], ["en", enHtml]]) {
  check(
    `${name}: hreflang が日英と x-default を相互参照する`,
    html.includes('hreflang="ja" href="/"') && html.includes('hreflang="en" href="/en/"') && html.includes('hreflang="x-default" href="/"'),
  );
}
check("言語切替リンクがある（ja→en、en→ja）", jaHtml.includes('href="./en/"') && enHtml.includes('href="../"'));
check(
  "厳密モード未実装が表示上も明示される",
  jaHtml.includes("厳密モードは未実装") && enHtml.includes("Strict mode is not implemented"),
);
check(
  "フォームは POST で、出生情報を URL に載せない形になっている",
  jaHtml.includes('method="post"') && enHtml.includes('method="post"') && !jaHtml.includes("?birth") && !enHtml.includes("?birth"),
);

/* ===== バンドルでの実生成（ブラウザと同じモジュール） ===== */
{
  const basic = await import(pathToFileURL(path.join(phase1Root, "dist", "assets", "src", "monpu", "basic.mjs")).href);
  const narrative = await import(pathToFileURL(path.join(phase1Root, "dist", "assets", "src", "narrative", "index.mjs")).href);
  const reportJa = await import(pathToFileURL(path.join(phase1Root, "dist", "assets", "src", "report", "ja.mjs")).href);
  const reportEn = await import(pathToFileURL(path.join(phase1Root, "dist", "assets", "src", "report", "en.mjs")).href);
  const fx = JSON.parse(readFileSync(path.join(phase1Root, "..", "notes", "phase0-baseline", "fixtures", "G1.json"), "utf8"));
  const input = {
    schema_version: "1.0",
    birth_date: fx.birth,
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
  const out = basic.computeMonpuBasic(input);
  const built = narrative.buildNarrativePlan(out, input);
  check("バンドルで基本式が成立し文章計画が生成できる", out.established === true && built.ok === true);
  if (built.ok) {
    const ja = reportJa.generateJapaneseReport(built.plan, out);
    const en = reportEn.generateEnglishReport(built.plan, out);
    const expected = readFileSync(path.join(phase1Root, "..", "notes", "phase0-baseline", "expected", "G1.reading.txt"), "utf8");
    check("バンドルの日本語本文が基準と完全一致", ja.body === expected);
    check("バンドルの英語本文が生成できる", en.language === "en" && en.chapters.length === ja.chapters.length);
  }
}

/* ===== ローカル配信 ===== */
{
  const port = 41741;
  const child = spawn(process.execPath, [path.join(phase1Root, "build", "serve.mjs"), String(port)], { stdio: "ignore" });
  try {
    let okJa = false;
    let okEn = false;
    for (let i = 0; i < 30 && !(okJa && okEn); i += 1) {
      try {
        const rJa = await fetch(`http://127.0.0.1:${port}/`);
        okJa = rJa.status === 200 && (await rJa.text()).includes('<html lang="ja">');
        const rEn = await fetch(`http://127.0.0.1:${port}/en/`);
        okEn = rEn.status === 200 && (await rEn.text()).includes('<html lang="en">');
      } catch {
        await new Promise((r) => setTimeout(r, 100));
      }
    }
    check("ローカル配信で日英ページが 200 を返す", okJa && okEn);
  } finally {
    child.kill("SIGTERM");
  }
}

if (failures.length > 0) {
  console.error(`stage4_ui: ${failures.length} 件の失敗`);
  for (const f of failures) console.error(` - ${f}`);
  process.exit(1);
}
console.log(`stage4_ui: ${passed} 件すべて合格`);
