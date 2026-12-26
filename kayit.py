"""Yalnızca kullanıcı test kaydını açtığında yerel dosya yazar."""

import csv
import json
from datetime import datetime
from pathlib import Path
from uuid import uuid4

ROOT = Path(__file__).resolve().parent / "h4_sonuclari"
CSV = ROOT / "h4_raporu.csv"
FIELDS = (
    "deneme zaman dosya fotograf_id yontem arka_plan isik durum hata maske_sn golge_sn alan_sn "
    "yazi_sn toplam_sn x y kutu_w kutu_h puan baslik_px kutu_cakisma_px yazi_cakisma_px "
    "koruma_cakisma_px kontrast_oran kirpilma_riski "
    "adaptif olcek yerlesim_degisti olcek_sn ilk_risk ilk_baslik_px hedef_baslik_px"
).split()


def yaz(row, ayar, images):
    row["deneme"] = uuid4().hex[:14]
    row["zaman"] = datetime.now().isoformat(timespec="seconds")
    folder = ROOT / row["deneme"]
    folder.mkdir(parents=True, exist_ok=False)
    (folder / "deneme.json").write_text(
        json.dumps(dict(sonuc=row, ayar=ayar), ensure_ascii=False, indent=2), encoding="utf-8"
    )
    for name, buf in images.items():
        (folder / (name + ".png")).write_bytes(buf)
    with CSV.open("a", encoding="utf-8-sig", newline="") as f:
        wr = csv.DictWriter(f, fieldnames=FIELDS, delimiter=";")
        if f.tell() == 0:
            wr.writeheader()
        # Excel'de bir metnin formül olarak yorumlanmasını engelle.
        guvenli = row.copy()
        for alan, deger in row.items():
            if isinstance(deger, str) and deger.lstrip().startswith(("=", "-", "+", "@")):
                guvenli[alan] = "'" + deger
        wr.writerow(guvenli)


def say():
    """Bir fotoğrafla farklı denemeler yapmak fotoğraf sayısını artırmaz."""
    with CSV.open(encoding="utf-8-sig", newline="") as f:
        rows = list(csv.DictReader(f, delimiter=";"))
    fotograflar = {r["fotograf_id"] for r in rows}
    cikti_alinanlar = {r["fotograf_id"] for r in rows if r["durum"] == "basarili"}
    return len(rows), len(fotograflar), len(cikti_alinanlar)
