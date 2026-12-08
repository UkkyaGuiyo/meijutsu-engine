"""分割図 (ヴァルガ) の計算 (Phase 17)。

サイデリアル黄経を分割規則で変換する純粋関数群。ヴァルガは新しい
天文位置を計算するものではなく、同じ黄経を異なる分割規則で変換する
(E.L.I.S. 調査 #05 §3-1)。

境界の扱い:
- 区画番号 p = floor(d / (30/N)) (d はサイン内黄経)。境界は左閉右開で、
  区画境界ちょうどの場合は次の区画に所属する (同 §3-3)。
- 浮動小数点誤差で境界を誤判定しないよう、内部では黄経を秒角
  (整数) に換算してから判定する (同 §4-3 の推奨)。換算時の丸めは
  最大 0.5 秒角で、天文位置の精度に対して無視できる範囲に留まる。

実装する分割図は、E.L.I.S. 調査 #05 §3-3 で規則が確定した
D2・D3・D4・D7・D9・D10・D12・D16・D24・D27・D30。
D20・D40・D45・D60 は採用する BPHS の底本・訳本が未確定のため
実装しない (同 §3-3 / §11-2)。推測で埋めず、UnsupportedVargaError
で明示的に拒否する。
"""
from __future__ import annotations

from .constants import TRIMSAMSA_EVEN, TRIMSAMSA_ODD

# 1 サイン = 30 度 = 108000 秒角。黄道全体 = 1296000 秒角。
SIGN_ARCSEC = 30 * 3600
ZODIAC_ARCSEC = 360 * 3600

SUPPORTED_DIVISIONS = (2, 3, 4, 7, 9, 10, 12, 16, 24, 27, 30)
# 底本未確定のため未実装の分割図 (明示的に拒否する)
UNSUPPORTED_DIVISIONS = (20, 40, 45, 60)

DIVISION_NAMES = {
    2: "hora",
    3: "drekkana",
    4: "chaturthamsha",
    7: "saptamsha",
    9: "navamsha",
    10: "dashamsha",
    12: "dvadasamsha",
    16: "shodashamsha",
    24: "chaturvimshamsha",
    27: "saptavimshamsha",
    30: "trimshamsha",
}


class UnsupportedVargaError(ValueError):
    """底本未確定のため未実装の分割図が指定された場合の明示エラー。"""


def longitude_to_arcsec(longitude: float) -> int:
    """黄経 (度) を黄道全体の秒角 (0 .. 1295999 の整数) に換算する。

    境界判定を浮動小数点誤差から守るための内部表現 (最大 0.5 秒角の丸め)。
    """
    return int(round((longitude % 360.0) * 3600.0)) % ZODIAC_ARCSEC


def normalize_division(division: int | str) -> int:
    """分割図の指定 (9 / "D9" / "d9" / "9") を分割数に正規化する。"""
    if isinstance(division, str):
        text = division.strip().upper()
        if text.startswith("D"):
            text = text[1:]
        try:
            division = int(text)
        except ValueError:
            raise ValueError(f"unknown varga division: {division!r}") from None
    if isinstance(division, bool) or not isinstance(division, int):
        raise ValueError(f"unknown varga division: {division!r}")
    if division in UNSUPPORTED_DIVISIONS:
        raise UnsupportedVargaError(
            f"D{division} は未実装です (採用する BPHS の底本・訳本が未確定のため、"
            "開始サイン等の規則を推測で埋めません。E.L.I.S. 調査 #05 §11-2)"
        )
    if division not in SUPPORTED_DIVISIONS:
        raise ValueError(f"unknown varga division: {division!r}")
    return division


def _trimsamsa(sign_index: int, degree_arcsec: int) -> int:
    """D30 (トリムシャムシャ): 不均等分割。支配惑星のサインへ対応させる。"""
    table = TRIMSAMSA_ODD if sign_index % 2 == 0 else TRIMSAMSA_EVEN
    for start, end, target in table:
        if start <= degree_arcsec < end:
            return target
    raise AssertionError("trimsamsa table does not cover the sign")  # pragma: no cover


def varga_sign(longitude: float, division: int | str) -> int:
    """黄経が分割図 division で所属するサインのインデックス (0..11) を返す純粋関数。

    規則 (E.L.I.S. 調査 #05 §3-3、パラシャラ方式):
    - D2: 奇数サインは前半 = 獅子 (太陽 Hora)・後半 = 蟹 (月 Hora)、
      偶数サインはその逆
    - D3: 自サイン・5 番目・9 番目
    - D4: 自サイン・4 番目・7 番目・10 番目
    - D7: 奇数サインは自サインから、偶数サインは 7 番目のサインから順
    - D9: 可動サインは自サインから、固定サインは 9 番目から、
      柔軟サインは 5 番目から順
    - D10: 奇数サインは自サインから、偶数サインは 9 番目から順
    - D12: 自サインから順
    - D16: 可動サインは牡羊から、固定サインは獅子から、
      柔軟サインは射手から順
    - D24: 奇数サインは獅子から、偶数サインは蟹から順
    - D27: 火サインは牡羊から、地サインは蟹から、風サインは天秤から、
      水サインは山羊から順
    - D30: 不均等分割 (constants.TRIMSAMSA_ODD / TRIMSAMSA_EVEN)
    ここで「奇数サイン」は牡羊座を第 1 サインとする数え方
    (インデックス偶数 = 奇数サイン)。
    """
    n = normalize_division(division)
    total = longitude_to_arcsec(longitude)
    sign = total // SIGN_ARCSEC
    d = total - sign * SIGN_ARCSEC  # サイン内秒角 (0..107999)
    if n == 30:
        return _trimsamsa(sign, d)
    p = (d * n) // SIGN_ARCSEC  # 区画番号 (境界は左閉右開)
    is_odd_sign = sign % 2 == 0
    modality = sign % 3  # 0=可動 / 1=固定 / 2=柔軟
    element = sign % 4   # 0=火 / 1=地 / 2=風 / 3=水

    if n == 2:
        # 太陽 Hora = 獅子 (4)、月 Hora = 蟹 (3)
        if is_odd_sign:
            return 4 if p == 0 else 3
        return 3 if p == 0 else 4
    if n == 3:
        return (sign + 4 * p) % 12
    if n == 4:
        return (sign + 3 * p) % 12
    if n == 7:
        start = sign if is_odd_sign else (sign + 6) % 12
        return (start + p) % 12
    if n == 9:
        if modality == 0:
            start = sign
        elif modality == 1:
            start = (sign + 8) % 12
        else:
            start = (sign + 4) % 12
        return (start + p) % 12
    if n == 10:
        start = sign if is_odd_sign else (sign + 8) % 12
        return (start + p) % 12
    if n == 12:
        return (sign + p) % 12
    if n == 16:
        start = (0, 4, 8)[modality]  # 可動=牡羊 / 固定=獅子 / 柔軟=射手
        return (start + p) % 12
    if n == 24:
        start = 4 if is_odd_sign else 3  # 奇数=獅子 / 偶数=蟹
        return (start + p) % 12
    if n == 27:
        start = (0, 3, 6, 9)[element]  # 火=牡羊 / 地=蟹 / 風=天秤 / 水=山羊
        return (start + p) % 12
    raise AssertionError(f"unhandled division: {n}")  # pragma: no cover


def is_vargottama(longitude: float) -> bool:
    """ヴァルゴッタマ判定: D1 と D9 で同じサインに所属するか (同 §3-4)。"""
    sign = longitude_to_arcsec(longitude) // SIGN_ARCSEC
    return varga_sign(longitude, 9) == sign
