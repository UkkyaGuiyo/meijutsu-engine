# IMCCE への問い合わせ文（下書き・未送信）

宛先: IMCCE（Institut de mécanique céleste et de calcul des éphémérides）／LTE
件名: Request for clarification on commercial use of VSOP87 and ELP coefficient data
状態: 下書き（未送信）。送信はカケル氏の承認を得てから。
背景: E.L.I.S. のリサーチ #19 で、VSOP87・ELP の係数データの商用再配布権が未確認と判定されたための確認依頼。

---

Dear Sir or Madam,

I am developing an open-source astrology calculation library ("meijutsu-engine", https://github.com/UkkyaGuiyo/meijutsu-engine) in Japan, and I plan to use it in the future as the calculation backend of an advertising-supported web service.

At present, the library relies on Swiss Ephemeris for planetary and lunar positions. In order to become independent of that library's licensing terms, I am implementing the astronomical calculations myself, based on published analytical theories — principally VSOP87 for the planets and ELP/MPP02 for the Moon.

I understand that the theories themselves are published in the scientific literature. However, I could not determine from your published terms of use whether the coefficient data (the numerical series coefficients distributed via your servers, e.g. the VSOP87 and ELP data files) may be used in my case. I would therefore be grateful for clarification on the following points:

1. May I incorporate the VSOP87 and ELP coefficient data into my software's source code and distribute it as part of that software?
2. May the software containing the coefficient data be used as the backend of a commercial (advertising-supported) web service?
3. If such use is permitted, what attribution or acknowledgement wording do you require, and where should it appear?
4. If a permission request or a fee applies, please let me know the procedure and conditions.

The software itself is and will remain my own implementation; no part of your software would be used. The only element in question is the numerical coefficient data of the published theories.

Thank you very much for your time. I would be happy to provide any further information you may need.

Yours faithfully,
[Name]
[Contact email]

---

## 送信前の確認事項（当機メモ）
- 送信者名と連絡先メールアドレスを確定すること（本人の判断）。
- 宛先の正確な連絡先（IMCCE の公式問い合わせ窓口）を確認すること。
- フランス語版が必要かどうかは、英語で返信が得られない場合に検討する。
