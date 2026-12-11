// P1-11 結果画面（検証環境）：言語別ページの HTML シェルを生成する純関数。
// 正本：設計書 v2 §11（5層構成）、§10.4（言語別 URL と hreflang）、
// 正誤表 §5（統合人物像中心の構成は紋譜命術の結果画面に適用する）。
// 出生情報は URL に含めない（フォームは JavaScript で処理し、送信しない）。
// 非送信の保証（設計書 v2 §14.2、R461-3）: 入力欄とボタンは初期状態で無効であり、
// JavaScript がイベント登録を完了した後にだけ有効化される。入力欄には標準の
// フォーム送信用の name を持たせない。したがって、JavaScript が読み込まれない・
// 初期化に失敗した状態では、出生情報がフォーム送信されることはない。
export function escapeHtml(s) {
  return String(s)
    .replaceAll("&", "&amp;")
    .replaceAll("<", "&lt;")
    .replaceAll(">", "&gt;")
    .replaceAll('"', "&quot;");
}

/**
 * @param lang "ja" | "en"
 * @param text ui.json の当該言語の UI テキスト
 * @param assetBase 資産への相対パス（ja は "./assets/"、en は "../assets/"）
 */
export function renderPage(lang, text, assetBase) {
  const otherHref = text.language_switch_href;
  return `<!doctype html>
<html lang="${escapeHtml(text.html_lang)}">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>${escapeHtml(text.page_title)}</title>
<meta name="description" content="${escapeHtml(text.description)}">
<link rel="alternate" hreflang="ja" href="/">
<link rel="alternate" hreflang="en" href="/en/">
<link rel="alternate" hreflang="x-default" href="/">
<style>
  :root { color-scheme: light; }
  body { font-family: system-ui, sans-serif; margin: 0; color: #222; background: #faf8f4; }
  header, main, footer { max-width: 880px; margin: 0 auto; padding: 1rem 1.25rem; }
  header { display: flex; justify-content: space-between; align-items: baseline; border-bottom: 1px solid #ddd; }
  .brand { font-size: 1.4rem; font-weight: 700; letter-spacing: .08em; }
  .brand-note { color: #666; font-size: .85rem; margin-left: .5rem; }
  h1 { font-size: 1.6rem; }
  form { background: #fff; border: 1px solid #ddd; border-radius: 8px; padding: 1rem; }
  .notice { color: #555; font-size: .85rem; }
  section.layer { background: #fff; border: 1px solid #ddd; border-radius: 8px; padding: 1rem; margin: 1rem 0; }
  table { border-collapse: collapse; width: 100%; }
  th, td { border-bottom: 1px solid #eee; text-align: left; padding: .35rem .5rem; vertical-align: top; }
  .chips span { display: inline-block; border: 1px solid #bbb; border-radius: 999px; padding: .1rem .6rem; margin: .15rem; font-size: .85rem; }
  details { margin: .5rem 0; }
  footer { color: #666; font-size: .8rem; }
  button { font-size: 1rem; padding: .5rem 1.2rem; }
  input[type="date"] { font-size: 1rem; padding: .4rem; }
  .crest { text-align: center; }
</style>
</head>
<body>
<header>
  <div><span class="brand">${escapeHtml(text.brand)}</span><span class="brand-note">${escapeHtml(text.brand_note)}</span></div>
  <nav><a href="${escapeHtml(otherHref)}">${escapeHtml(text.language_switch_label)}</a></nav>
</header>
<main>
  <h1>${escapeHtml(text.hero_heading)}</h1>
  <p>${escapeHtml(text.hero_body)}</p>
  <form id="birth-form" method="post" action="#">
    <h2>${escapeHtml(text.form_heading)}</h2>
    <p>${escapeHtml(text.form_note)}</p>
    <label for="birth-date">${escapeHtml(text.birth_date_label)}</label>
    <input id="birth-date" type="date" required disabled>
    <button id="birth-submit" type="submit" disabled>${escapeHtml(text.submit)}</button>
    <p class="notice">${escapeHtml(text.strict_notice)}</p>
    <p class="notice">${escapeHtml(text.privacy_note)}</p>
  </form>
  <div id="result" aria-live="polite">
    <p>${escapeHtml(text.empty_result)}</p>
  </div>
</main>
<footer><p>${escapeHtml(text.footer)}</p></footer>
<script type="module" src="${escapeHtml(assetBase)}app.mjs"></script>
</body>
</html>
`;
}
