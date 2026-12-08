"""meijutsu-engine: 命術のアルゴリズム化パッケージ。

現在は四柱推命の Phase 1 (暦計算) / Phase 2 (命式展開) /
Phase 3 (運勢周期: 大運・流年・流月・流日) /
Phase 4 第1段階 (神煞モジュール: 検出のみ) /
Phase 5 (L3 子平理論エンジン v1: 旺衰・格局・用神の候補列挙と干支関係の検出) /
Phase 6 (L4 v1: 構造化レポート生成。占断の文章は生成しない) を実装。
加えて Phase 7 として紫微斗数 (農暦・基本命盤・輔星 Core・生年四化)、
Phase 8 として紫微斗数の時間軸 (大限・流年・流月・層別四化)、
Phase 9 として紫微斗数の事実抽出 (三方四正)・格局判定・飛化、
Phase 10 として紫微斗数の構造化レポート生成を
ziwei サブパッケージに実装。
加えて Phase 11 として算命学 (陰占・陽占・天中殺・異常干支) を
sanmei サブパッケージに実装。
加えて Phase 12 として算命学の位相法 (宿命内の干支関係の検出) と
時間軸 (大運・後天運・運天中殺) を sanmei サブパッケージに実装。
加えて Phase 13 として算命学の構造化レポート生成を
sanmei サブパッケージに実装。
加えて Phase 14 として西洋占星術 (天体位置・ハウス・アスペクト・
ディグニティ) を western サブパッケージに実装。
加えて Phase 15 として西洋占星術の時間軸 (トランジット・
セカンダリープログレッション・ソーラーアーク・ソーラーリターン・
年次プロフェクション) とディグニティ拡張 (トリプリシティ・ターム・
フェイス・太陽との関係) を western サブパッケージに実装。
加えて Phase 16 として西洋占星術の構造化レポート生成を
western サブパッケージに実装。
加えて Phase 17 としてインド占星術 (サイデリアル位置・ラーシ・
ナクシャトラ・分割図・ヴァルゴッタマ) を vedic サブパッケージに実装
(西洋占星術と同じく western サブパッケージ経由でのみ公開する)。
加えて Phase 18 としてインド占星術のヴィムショッタリ・ダシャー・
惑星の基礎状態・ドリシュティ・代表的ヨーガ・チャラカラカを
vedic サブパッケージに実装。
加えて Phase 19 としてインド占星術の構造化レポート生成を
vedic サブパッケージに実装 (vedic.report モジュール経由でのみ公開する)。
加えて Phase 20 として宿曜占星術 (日本式旧暦の天文学的再構成・
二十七宿・三九の秘法・六害宿・七曜吉凶日・凌犯期間・月位置方式) を
sukuyo サブパッケージに実装。
加えて Phase 22 として九星気学の計算コア (本命星・月命星・日命星・
時命星・飛泊盤・陽遁陰遁・置閏) を kyusei サブパッケージに実装。
加えて Phase 23 として九星気学の傾斜宮 (同星特例の 3 プロファイル
分離) と方位の吉凶判定 (五黄殺・暗剣殺・破・本命殺・本命的殺・
月命殺・定位対冲・五行関係・最大吉方/小吉方・同会吉方) を kyusei
サブパッケージに実装 (いずれも kyusei サブパッケージ経由でのみ
公開する。構造化レポートは次フェーズ)。
加えて Phase 25 として数秘術 (数字根と還元の基盤・ライフパス・
バースデー・名前の数・ピナクル・チャレンジ・パーソナルサイクル・
旧暦入力の変換) を numerology サブパッケージに実装
(numerology サブパッケージ経由でのみ公開する。構造化レポートは
次フェーズ)。
加えて Phase 27 として七政四余の計算コア (七政・四余の黄経、
十二宮 (中気分宮)、二十八宿の入宿度、命宮・身宮・命度) を
shichisei サブパッケージに実装 (shichisei サブパッケージ経由でのみ
公開する)。
加えて Phase 28 として七政四余の判断規則 (宮主・度主・命主・身主・
入垣・升殿・廟旺・五行関係・星同士の関係抽出) と構造化レポートへの
統合を shichisei サブパッケージに実装 (shichisei サブパッケージ
経由でのみ公開する)。
加えて Phase 29 として星平会海の統合レイヤー (安命法・天盤通加・
地盤通関・人盤虚実・暗蔵 (30 日分割)・星平間の照合・構造化
レポート) を seihei サブパッケージに実装 (seihei サブパッケージ
経由でのみ公開する)。星盤と子平盤は合算・スコア化せず並列に
保持し、身宮・量天尺・十干変曜の対応表など確定できない項目は
未確定・未転記のまま保持する。
加えて Phase 30 として河洛命理 (河洛理数) の基本命盤と判断材料
(四柱の数への変換・天数地数・還元・五数寄宮・先天卦・元堂・後天卦・
五命・元気・化工・五行関係) を karaku サブパッケージに実装し、
Phase 31 として河洛式の大運 (元堂から爻を辿る時間軸。配列順は
1988 年の実務書系の説明に基づき原典照合は未了) と構造化レポートを
追加した (karaku サブパッケージ経由でのみ公開する)。
加えて Phase 32 として奇門遁甲 (時家転盤: 局数決定 (拆補法)・地盤・
値符/値使による九星の回転・八神の配置と、『奇門旨帰』系の命理
レイヤー) を qimen サブパッケージに実装 (qimen サブパッケージ
経由でのみ公開する)。三式は統合せず、太乙は別モジュールで
後続とする。置閏法・飛盤は未実装として明示する。
加えて Phase 33 として大六壬の盤計算エンジン (月将 (中気で交代)・
天地盤・四課・三伝 (九宗門)・十二天将) を liuren サブパッケージに
実装 (liuren サブパッケージ経由でのみ公開する)。六壬推命は稀少な
専門体系であり、推命レイヤー (二十四格・二十六局・命宮の起法等) は
典籍別プロファイルとして後続・未実装として明示する。涉害は孟仲季の
簡易規則で実装し、完全な深さ計算は残件とする。
加えて Phase 34 として太乙神数 (太乙人道命法) の枠組みを taiyi
サブパッケージに実装 (taiyi サブパッケージ経由でのみ公開する)。
人道命法は『古今図書集成』697・698 巻に収録された専用の出生命理
体系として古典的根拠があるが、数値計算に必要な正本テーブル
(祖数・歳実数・節数) と七十二局表は未確定のため、確定できる部分
(十六神・太乙九宮・十二宮名・命宮の進行方向・人道命法の剰余計算の
算術) だけを実装し、盤の生成は未確定を理由付きで返す。通常の
太乙四計 (360 周期) とは型を分けて混用しない。
加えて Phase 36 として演禽命理を enkin サブパッケージに実装
(enkin サブパッケージ経由でのみ公開する)。対象は『演禽通纂』系の
出生命理であり、占事式の『禽星易見』は混入させない。確定できる
部分 (二十八宿・禽星と三十六禽の定数、三元旬頭表、合宿、身宮、
寿宮 (「前」「後」の解釈注記付き)、流星、主星・胎星の数え順の
列挙) を実装し、三元の暦年割当て・主星・胎星の最終決定・命宮・
命星・身星・寿星・年星・日星・時星は未確定として理由付きで返す。
加えて Phase 37 として六星占術 (細木数子氏が体系化した近現代の
占術。星数 (出生日の六十干支番号 / 運命数を入力とする 2 方式)・
星人・空亡・極性・霊合星人・年運) を rokusei サブパッケージに
実装 (rokusei サブパッケージ経由でのみ公開する)。計算規則
(事実としての手順) のみを扱い、解釈文は収録しない。月運・日運・
宿命大殺界は規則が未確定のため対象外として明示する。
加えて Phase 38 として動物占い (四柱推命の十二運星を動物に
置き換えた現代の体系。60 分類コード・基本動物・アニマルカラー・
4 グループ / 3 グループ・10 自然要素グループ) を doubutsu
サブパッケージに実装 (doubutsu サブパッケージ経由でのみ公開
する)。計算規則のみを扱い、解釈文は収録しない。60 分類の
修飾語付きキャラクター名称は、2018 年の東京地裁判決で編集
著作物と認められた経緯があるため収録しない。アニマルカラーと
10 自然要素グループは推定規則 (高確度) として明示し、5 アニマル・
相性・運勢の計算式は未確定のため対象外として明示する。
加えて Phase 39 として 0学占い (御射山宇彦氏が 1940 年に確立
したと公式が説明する体系。運命数・六王星・陰陽 (西暦年の偶奇)・
12 支配星・0学星座・12 運命期・年運) を zerogaku サブパッケージ
に実装 (zerogaku サブパッケージ経由でのみ公開する)。計算規則
(事実としての手順) のみを扱い、解釈文は収録しない。運命数は、
生年月交叉数表の交叉数が与えられれば公式手順を正本とし、
与えられなければ JDN 仮説で算出して根拠が仮説であることを必ず
明示する (交叉数表の全データは未取得)。年運は基準年 (0地点の
年) が公式の掲載例から逆算できる 5 星についてのみ計算し、
残り 7 星は判定不能とする。月運・日運の基準データ、生まれの
性、0王星、運命相性、大運、0学星座の年界は未確定のため対象外
として明示する。
加えて Phase 40 として天星術 (星ひとみ氏の体系。六星占術
(細木数子氏) とは別体系。天星ナンバー・12 天星・3 グループ
(月・地球・太陽)) を tensei サブパッケージに実装 (tensei
サブパッケージ経由でのみ公開する)。計算規則 (事実としての
手順) のみを扱い、解釈文は収録しない。天星ナンバーは、
運命数早見表の運命数が与えられれば公式手順を正本とし、
与えられなければ 60 日周期の簡略式で算出して根拠が推論で
あることを必ず明示する (簡略式は公開表の値から導いた推論
であり、公式の規則として確認されたものではない)。天星
リズム (12 運気) の計算規則は未確認のため対象外とし、
12 天星タイプから運気を導出しない。地星・人星という分類は
根拠がないため扱わない。
加えて Phase 41 として補助レイヤー (誕生日占い・血液型占い)
を auxiliary サブパッケージに実装 (auxiliary サブパッケージ
経由でのみ公開する)。E.L.I.S. 調査 #18 の裁定により、誕生日
占いと血液型占いは 17 の計算体系 (命術) と同格の体系として
は追加せず、補助機能として提供する。Birthday Catalog
(出典別 366 日対応表の枠組み。対応表データそのものは収録
しない)、Birthday Composite (既存の数秘術・西洋占星術の
計算結果の集約)、Blood Type Catalog (ABO 分類の記録・参照。
血液型と性格の関連は心理学の大規模調査で支持されていない
ことを必ず明記する)、Historical Reference (古川竹二の
団体気質指数。個人判定に使わない歴史的指標)。解釈文は
収録しない。
仕様: notes/elis_spec_01_shichusuimei_summary.md / notes/elis_research_02_ziwei.md /
notes/elis_research_03_sanmeigaku.md / notes/elis_research_04_western_astrology.md /
notes/elis_research_05_vedic_astrology.md / notes/elis_research_06_sukuyo.md /
notes/elis_research_07_kyusei.md / notes/elis_research_08_numerology.md /
notes/elis_research_09_shichisei.md / notes/elis_research_10_seihei.md /
notes/elis_research_11_karaku.md / notes/elis_research_12_sanshiki.md /
notes/elis_research_13_enkin.md / notes/elis_research_14_rokusei.md /
notes/elis_research_15_doubutsu.md / notes/elis_research_16_zerogaku.md /
notes/elis_research_17_tenseijutsu.md / notes/elis_research_18_birthday_blood.md
"""
from .chart import Chart, Pillar, build_chart, enumerate_time_candidates
from .config import MeijutsuConfig
from .cycles import (
    DaYun,
    LuckPillar,
    build_da_yun,
    flow_day_pillar,
    flow_month_pillar,
    flow_pillars,
    flow_year_pillar,
    luck_direction,
)
from .derived import ten_god
from .sanmei import (
    BodyChart,
    FlowLuck,
    FollowerStar,
    FollowerStarPlacement,
    MainStarPlacement,
    PhaseRelation,
    SanmeiChart,
    SanmeiDaYun,
    SanmeiFlowPillar,
    SanmeiLuckPillar,
    SanmeiPillar,
    TenchusatsuResult,
    abnormal_category,
    annual_flow_pillar,
    build_flow_luck,
    build_sanmei_chart,
    build_sanmei_da_yun,
    daily_flow_pillar,
    detect_phases,
    detect_sanmei_phases,
    detect_tenchusatsu,
    follower_star,
    luck_start_age,
    luck_tenchusatsu_hit,
    main_star,
    monthly_flow_pillar,
    select_hidden_stem,
    tenchusatsu_branches,
)
from .shensha import ShenshaHit, detect_shensha, shensha_report
from .ziwei import (
    AnnualLayer,
    DaXianPeriod,
    DaXianResult,
    FeiHuaRecord,
    LunarConversionUnavailable,
    MonthlyLayer,
    PatternExclusion,
    PatternResult,
    RelatedPalace,
    SanFangSiZheng,
    SihuaEvent,
    ZiweiChart,
    ZiweiPartial,
    ZiweiTimeUnknownError,
    annual_sihua_events,
    build_annual_layer,
    build_da_xian,
    build_feihua,
    build_monthly_layer,
    build_ziwei_chart,
    build_ziwei_partial,
    check_jun_chen_qing_hui,
    check_sha_po_lang,
    check_zi_fu_tong_gong,
    da_xian_direction,
    da_xian_periods,
    da_xian_sihua_events,
    detect_patterns,
    dou_jun_branch,
    enumerate_ziwei_candidates,
    natal_sihua_events,
    pattern_exclusions,
    san_fang_si_zheng,
    san_fang_si_zheng_by_palace,
)
from .theory import (
    PatternCandidate,
    Relation,
    StrengthAnalysis,
    YojinCandidates,
    analyze_strength,
    detect_relations,
    pattern_candidates,
    seasonal_state,
    theory_report,
    yojin_candidates,
)

__all__ = [
    "Chart",
    "Pillar",
    "build_chart",
    "enumerate_time_candidates",
    "MeijutsuConfig",
    "ten_god",
    "DaYun",
    "LuckPillar",
    "build_da_yun",
    "luck_direction",
    "flow_year_pillar",
    "flow_month_pillar",
    "flow_day_pillar",
    "flow_pillars",
    "ShenshaHit",
    "detect_shensha",
    "shensha_report",
    "StrengthAnalysis",
    "PatternCandidate",
    "YojinCandidates",
    "Relation",
    "analyze_strength",
    "pattern_candidates",
    "yojin_candidates",
    "detect_relations",
    "seasonal_state",
    "theory_report",
    "build_report",
    "generate_report",
    "build_markdown_report",
    "build_ziwei_report",
    "generate_ziwei_report",
    "build_ziwei_markdown_report",
    "build_sanmei_report",
    "generate_sanmei_report",
    "build_sanmei_markdown_report",
    "build_western_report",
    "generate_western_report",
    "build_western_markdown_report",
    "build_western_time_unknown_report",
    "generate_western_time_unknown_report",
    "ZiweiChart",
    "ZiweiPartial",
    "ZiweiTimeUnknownError",
    "LunarConversionUnavailable",
    "build_ziwei_chart",
    "build_ziwei_partial",
    "enumerate_ziwei_candidates",
    "DaXianPeriod",
    "DaXianResult",
    "AnnualLayer",
    "MonthlyLayer",
    "SihuaEvent",
    "da_xian_direction",
    "da_xian_periods",
    "build_da_xian",
    "build_annual_layer",
    "build_monthly_layer",
    "dou_jun_branch",
    "natal_sihua_events",
    "da_xian_sihua_events",
    "annual_sihua_events",
    "SanFangSiZheng",
    "RelatedPalace",
    "PatternResult",
    "PatternExclusion",
    "FeiHuaRecord",
    "san_fang_si_zheng",
    "san_fang_si_zheng_by_palace",
    "check_zi_fu_tong_gong",
    "check_sha_po_lang",
    "check_jun_chen_qing_hui",
    "detect_patterns",
    "pattern_exclusions",
    "build_feihua",
    "SanmeiChart",
    "SanmeiPillar",
    "BodyChart",
    "MainStarPlacement",
    "FollowerStarPlacement",
    "FollowerStar",
    "TenchusatsuResult",
    "build_sanmei_chart",
    "select_hidden_stem",
    "main_star",
    "follower_star",
    "tenchusatsu_branches",
    "abnormal_category",
    "detect_tenchusatsu",
    "PhaseRelation",
    "detect_phases",
    "detect_sanmei_phases",
    "SanmeiFlowPillar",
    "SanmeiLuckPillar",
    "SanmeiDaYun",
    "FlowLuck",
    "luck_start_age",
    "build_sanmei_da_yun",
    "luck_tenchusatsu_hit",
    "annual_flow_pillar",
    "monthly_flow_pillar",
    "daily_flow_pillar",
    "build_flow_luck",
]
__version__ = "0.45.2"


def __getattr__(name: str):
    # report は遅延 import する (python -m meijutsu_engine.report 実行時に
    # パッケージ初期化で report が sys.modules に入ると RuntimeWarning が
    # 出るため、トップレベルでは eager に import しない)
    if name in ("build_report", "generate_report", "build_markdown_report"):
        from . import report as _report

        return getattr(_report, name)
    if name in (
        "build_ziwei_report",
        "generate_ziwei_report",
        "build_ziwei_markdown_report",
    ):
        from .ziwei import report as _ziwei_report

        return getattr(_ziwei_report, name)
    if name in (
        "build_sanmei_report",
        "generate_sanmei_report",
        "build_sanmei_markdown_report",
    ):
        from .sanmei import report as _sanmei_report

        return getattr(_sanmei_report, name)
    if name in (
        "build_western_report",
        "generate_western_report",
        "build_western_markdown_report",
        "build_western_time_unknown_report",
        "generate_western_time_unknown_report",
    ):
        from .western import report as _western_report

        return getattr(_western_report, name)
    raise AttributeError(f"module {__name__!r} has no attribute {name!r}")
