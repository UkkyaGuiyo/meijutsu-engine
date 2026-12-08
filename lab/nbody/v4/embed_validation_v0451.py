"""v0.45.1 是正: 検証サマリをデータセットの meta.json へ埋め込む。

監査 #24 フォローアップで E.L.I.S. が発見した不具合 (C-3 FAIL) への
対応。従来、誤差予算の DE440 差成分は data/planets_vX.validation.json
から読んでいたが、この JSON は ZIP にも wheel にも含まれず、配布条件
では成分が欠落して error_budget が過少申告になっていた (彼女の実測:
v4 の月で JSON なし 0.780763 秒角 / あり 15.800808 秒角)。

彼女の推奨方式 (方式3) を採用し、検証サマリ (天体ごとの DE440 最大
黄経差) を meta.json の "validation_max_abs_dlon_arcsec" として
埋め込む。本スクリプトは既存 ZIP を外科的に書き換える:

- .npy エントリ (係数ペイロード) と LICENSE-DATA.txt / SOURCES.md は
  バイト単位で同一に保つ (係数の再計算はしない)。
- meta.json は JSON として読み、キーを 1 つ追加して再直列化する
  (直列化形式は datafile.write_data_file と同じ indent=1)。
- 書き換え前後で全 .npy エントリの SHA-256 を比較し、同一性を
  検証する。

使い方: python embed_validation_v0451.py
出力: data/planets_v3.zip と data/planets_v4.zip を上書きし、
      lab/nbody/v4/embed_validation_v0451.json に記録を残す。
"""
import hashlib
import json
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
DATA_DIR = ROOT / "src" / "meijutsu_engine" / "astronomy" / "ephemeris" / "data"
OUT = Path(__file__).resolve().parent
TARGETS = ("planets_v3.zip", "planets_v4.zip")
META_KEY = "validation_max_abs_dlon_arcsec"


def entry_hashes(zf):
    return {info.filename: hashlib.sha256(zf.read(info.filename)).hexdigest()
            for info in zf.infolist()}


def main():
    record = {}
    for name in TARGETS:
        zip_path = DATA_DIR / name
        validation_path = DATA_DIR / name.replace(".zip", ".validation.json")
        validation = json.loads(validation_path.read_text(encoding="utf-8"))
        flat = {api: float(e["max_abs_dlon_arcsec"])
                for api, e in validation["bodies"].items()}

        with zipfile.ZipFile(zip_path) as zf:
            before = entry_hashes(zf)
            entries = [(info.filename, zf.read(info.filename))
                       for info in zf.infolist()]
        old_size = zip_path.stat().st_size
        old_sha = hashlib.sha256(zip_path.read_bytes()).hexdigest()

        new_entries = []
        for fname, blob in entries:
            if fname == "meta.json":
                meta = json.loads(blob.decode("utf-8"))
                if META_KEY in meta:
                    raise SystemExit(f"{name}: meta.json に既に "
                                     f"{META_KEY} がある (二重適用の防止)")
                meta[META_KEY] = flat
                blob = json.dumps(meta, ensure_ascii=False,
                                  indent=1).encode("utf-8")
            new_entries.append((fname, blob))

        tmp_path = zip_path.with_suffix(".zip.tmp")
        with zipfile.ZipFile(tmp_path, "w", zipfile.ZIP_DEFLATED) as zf:
            for fname, blob in new_entries:
                zf.writestr(fname, blob)
        with zipfile.ZipFile(tmp_path) as zf:
            after = entry_hashes(zf)
        npy_before = {k: v for k, v in before.items()
                      if k.endswith(".npy")}
        npy_after = {k: v for k, v in after.items() if k.endswith(".npy")}
        assert npy_before == npy_after, f"{name}: .npy ペイロードが変化した"
        others = ("LICENSE-DATA.txt", "SOURCES.md")
        for fname in others:
            assert before[fname] == after[fname], f"{name}: {fname} が変化した"
        tmp_path.replace(zip_path)
        new_size = zip_path.stat().st_size
        new_sha = hashlib.sha256(zip_path.read_bytes()).hexdigest()
        record[name] = {
            "old_size_bytes": old_size, "old_sha256": old_sha,
            "new_size_bytes": new_size, "new_sha256": new_sha,
            "npy_entries_identical": npy_before == npy_after,
            "npy_entry_count": len(npy_before),
            "embedded": flat,
        }
        print(f"{name}: {old_size} -> {new_size} bytes, "
              f"sha256 {old_sha[:12]}... -> {new_sha[:12]}..., "
              f".npy {len(npy_before)} 件同一を確認", flush=True)
    (OUT / "embed_validation_v0451.json").write_text(
        json.dumps(record, ensure_ascii=False, indent=1))
    print("wrote embed_validation_v0451.json", flush=True)


if __name__ == "__main__":
    main()
