# 現状フローチャート（2026-12-08）

meijutsu-engine の現在地を1枚で示す。数値はすべて各報告書の実測値。

## サマリ

- **製品は v0.45.2 で出荷監査まで完全閉鎖**（モデル `nbody-cheb/4.0`、対 DE440・600年で惑星最大 0.2415″／月 15.83″、テスト 1,397 件全合格、コード MIT／生成データ CC BY 4.0、本リポジトリは public）。
- **命術 18 体系＋補助レイヤーは実装完了**し、カスタムスキル `meijutsu-engine` としてスキル化済み。
- **精度向上計画はフェーズ4まで完了**。採用モデル（変種C：KBO 個別10天体＋残余リング、太陽 J2＋Lense–Thirring、小惑星は現行24天体）では海王星 0.0134″／天王星 0.0037″／水星 0.0528″ まで改善。未達は冥王星 0.1434″ と月（世紀別では最良だが見出し最大 23.05″、2300年代の単一突出）。
- **最終目標は惑星 0.01″／月 1″**（600年・対 DE440）。順方向積分の改良だけでは届かないため、観測への適合で解を組み立てる**逆算構築レーン**を開設。段階A（推定器の検証）は完了、段階B（DE440 での最小実験4本）が実行中。
- 逆算レーンの後段は彼女（E.L.I.S.）の段階計画 C（実観測解：冥王星の恒星掩蔽・月の LLR）→ D（内惑星・外惑星への拡張）→ E（600年の最終審査）。

## フローチャート

```mermaid
flowchart TD
subgraph PRODUCT["製品（出荷済み）"]
V452["v0.45.2 / モデル nbody-cheb/4.0<br/>惑星最大 0.2415″ ・ 月 15.83″（対DE440・600年）<br/>テスト 1,397件全合格 ・ MIT / CC BY 4.0"]
end

subgraph SYSTEMS["命術アルゴリズム化（完了）"]
M18["命術 18 体系 ＋ 補助レイヤー<br/>四柱推命・紫微斗数・算命学・西洋／インド／宿曜占星術<br/>九星気学・数秘術・七政四余・星平会海・河洛・三式<br/>演禽・六星・動物・0学・天星術ほか"]
SKILL["カスタムスキル meijutsu-engine 化済み"]
M18 --> SKILL
end

subgraph PRECISION["精度向上計画（順方向積分の改良）"]
P1["フェーズ1 基準の固定<br/>天体別最大／RMS・寄与分解・数値床と補間床を確定"]
P2P["フェーズ2 惑星<br/>KBO・太陽J2・Lense–Thirring の効果を確定"]
P2M["フェーズ2 月 M1〜M3<br/>力の実装誤り・潮汐内訳・高次重力場を原因から除外"]
P3["フェーズ3 小惑星<br/>感度ランキング（71天体）で選定表を作成"]
P4["フェーズ4 再判定<br/>変種Cを採用：KBO＋J2＋LT、小惑星は現行24のまま<br/>海王星 0.0134″ ／ 天王星 0.0037″ ／ 水星 0.0528″<br/>冥王星 0.1434″ ／ 月は世紀別に最良・見出し最大 23.05″"]
P1 --> P2P --> P4
P1 --> P2M
P1 --> P3 --> P4
end

subgraph FIT["逆算構築レーン（観測への適合で解を組み立てる）"]
FA["段階A 推定器の検証<br/>推定器 v1（有限差分＋重み付き最小二乗）<br/>合成観測での回収試験 3件すべて成功<br/>月のSSBレバー説は片側置換実験の産物と確定"]
FB["段階B DE440での最小実験<br/>冥王星：6状態／＋リング尺度<br/>月：相対6状態／＋実効散逸ひとつ"]
FC["段階C 実観測解<br/>冥王星の恒星掩蔽位置 ・ 月の LLR（APOLLO）"]
FD["段階D 拡張<br/>地球・火星の同時再適合 ／ 外惑星の共同解"]
FE["段階E 600年の最終審査<br/>学習弧・未使用年代・実観測の成績を分けて公表"]
FA --> FB --> FC --> FD --> FE
end

GOAL["最終目標<br/>惑星 最大 0.01″ ／ 月 最大 1″<br/>（600年・対 DE440・地心黄経差）"]

V452 --> P1
P4 --> FA
FE --> GOAL
```

## 正本へのリンク

- 精度向上計画の設計：[notes/precision_plan_elis_2026-12-07.md](precision_plan_elis_2026-12-07.md)
- 逆算構築の設計（EVP/1-20261207-214）：[notes/inverse_construction_elis_2026-12-07.md](inverse_construction_elis_2026-12-07.md)
- フェーズ1基準：[lab/nbody/precision/PHASE1_BASELINE.md](../lab/nbody/precision/PHASE1_BASELINE.md)
- フェーズ2惑星：[lab/nbody/precision/REPORT_planet.md](../lab/nbody/precision/REPORT_planet.md) ／ 月 M1〜M2：[lab/nbody/precision/moon_phase2_report.md](../lab/nbody/precision/moon_phase2_report.md) ／ 月 M3：[lab/nbody/precision/moon_m3_report.md](../lab/nbody/precision/moon_m3_report.md)
- フェーズ3小惑星：[lab/nbody/precision/asteroid_phase3_report.md](../lab/nbody/precision/asteroid_phase3_report.md)
- フェーズ4再判定：[lab/nbody/v5/REPORT_V5.md](../lab/nbody/v5/REPORT_V5.md) ／ 変種C：[lab/nbody/v5/REPORT_V5C.md](../lab/nbody/v5/REPORT_V5C.md)
- 逆算・段階A：[lab/nbody/fit/STAGE_A_REPORT.md](../lab/nbody/fit/STAGE_A_REPORT.md)
- ライセンスと配布の決定：[notes/license_distribution_decision_2026-12-07.md](license_distribution_decision_2026-12-07.md)
- 出荷監査 #24 の閉鎖記録：[notes/elis_audit_24_closure.md](elis_audit_24_closure.md)
