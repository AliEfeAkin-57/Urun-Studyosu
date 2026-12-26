"""Uygulamanın işlem sırası. Okumaya uret() fonksiyonundan başlayabilirsin."""

from hashlib import sha256
from io import BytesIO
from time import perf_counter

import cv2
import numpy as np
from arka_plan import zemin
from golge import golgelendir
from maskeleme import maskele
from metin import metni_ekle, yazi_maskesi
from negatif_alan import alan_bul, kutuyu_goster
from olcekleme import baslik_hedefi, yerlestir
from PIL import Image, ImageOps


def oku(data):
    """Yönü düzelt, uzun kenarı sınırla ve aynı fotoğrafı tekrar saymamak için kimlik üret."""
    with Image.open(BytesIO(data)) as im:
        if im.width * im.height > 40_000_000 or min(im.size) < 128 or max(im.size) > 5 * min(im.size):
            raise ValueError(
                "Kısa kenar en az 128 px, çözünürlük en çok 40 MP, kenar oranı en çok 5:1 olmalı."
            )
        im = ImageOps.exif_transpose(im)
        im.thumbnail((2048, 2048), Image.Resampling.LANCZOS)
        if "A" in im.getbands() or "transparency" in im.info:
            katman = im.convert("RGBA")
            im = Image.new("RGB", katman.size, "white")
            im.paste(katman, mask=katman.getchannel("A"))
        resim = cv2.cvtColor(np.asarray(im.convert("RGB")), cv2.COLOR_RGB2BGR)
    kimlik = sha256(str(resim.shape).encode() + resim.tobytes()).hexdigest()
    return resim, kimlik


def yaziyi_hazirla(kutu, geometri, tuval, baslik, aciklama, oran):
    """Küçük ürünün yanında aşırı büyük başlık çıkmasın. Yazıyı iç kutuya ortala."""
    w, h = kutu["genislik"], kutu["yukseklik"]
    uzun_kenar = max(geometri["width"], geometri["height"])
    sinir = min(0.42 * uzun_kenar, 0.25 * min(tuval))
    ic_boy = min(h, max(36, round(sinir * oran / 100)))
    yazi = yazi_maskesi(w, ic_boy, baslik, aciklama)
    if yazi is None:
        return None
    murekkep, boyut = yazi
    tam = np.zeros((h, w), np.uint8)
    ofset = (h - ic_boy) // 2
    tam[ofset : ofset + ic_boy] = murekkep
    return tam, boyut


def kompozisyon(urun, arka_plan, yon, baslik, aciklama, oran, kayit):
    """Bir yerleşimde gölgeyi ve yazıyı üret. Metin sığmazsa ikinci denemeye izin ver."""
    t = perf_counter()
    sahne, golge, geometri = golgelendir(urun, arka_plan, yon)
    kayit["golge_sn"] += perf_counter() - t
    golge = np.rint(golge * 255).astype(np.uint8)
    bilgi = dict(kirpilma_riski=geometri["crop_warning"], baslik_px=0)

    t = perf_counter()
    kutu, engel, koruma = alan_bul(urun, golge, sahne)
    kayit["alan_sn"] += perf_counter() - t
    if not kutu:
        return None, bilgi, geometri

    t = perf_counter()
    yazi = yaziyi_hazirla(kutu, geometri, urun.shape[:2], baslik, aciklama, oran)
    if yazi is None:
        kayit["yazi_sn"] += perf_counter() - t
        return None, bilgi, geometri
    murekkep, boyut = yazi
    reklam, metin, kontrol = metni_ekle(sahne, kutu, murekkep, engel, koruma)
    kayit["yazi_sn"] += perf_counter() - t
    bilgi.update(kontrol)
    bilgi.update(
        x=kutu["x"],
        y=kutu["y"],
        kutu_w=kutu["genislik"],
        kutu_h=kutu["yukseklik"],
        puan=kutu["toplam_puan"],
        baslik_px=boyut,
    )
    sonuc = dict(
        reklam=reklam,
        zemin=arka_plan,
        golge=golge,
        sahne=sahne,
        alan=kutuyu_goster(sahne, kutu),
        metin=metin,
    )
    return sonuc, bilgi, geometri


def daha_iyi(ilk, yeni):
    """Öncelik: yazının sığması, düşük gölge riski, ardından büyük başlık."""
    if yeni["baslik_px"] == 0:
        return False
    if ilk["baslik_px"] == 0:
        return True
    if yeni["kirpilma_riski"] != ilk["kirpilma_riski"]:
        return yeni["kirpilma_riski"] < ilk["kirpilma_riski"]
    return yeni["baslik_px"] > ilk["baslik_px"]


def uret(
    im, sec, yontem, temiz, ters, tol, tip, renk, alt, yon, baslik, aciklama, oran, kayit, adaptif=False
):
    """Fotoğraf → ürün → zemin → ilk reklam → gerekirse alternatif reklam."""
    kayit.update(
        adaptif=int(adaptif),
        olcek=1.0,
        yerlesim_degisti=0,
        olcek_sn=0.0,
        golge_sn=0.0,
        alan_sn=0.0,
        yazi_sn=0.0,
    )
    t = perf_counter()
    urun = maskele(im, sec, yontem, temiz, ters, tol)
    kayit["maske_sn"] = round(perf_counter() - t, 4)
    boy, en = im.shape[:2]
    arka_plan = zemin(en, boy, tip, renk, alt)

    sonuc, bilgi, geometri = kompozisyon(urun, arka_plan, yon, baslik, aciklama, oran, kayit)
    hedef = baslik_hedefi(en, boy)
    kayit.update(
        ilk_risk=bilgi["kirpilma_riski"], ilk_baslik_px=bilgi["baslik_px"], hedef_baslik_px=hedef
    )

    # İkinci denemede maske yeniden çıkarılmaz. Yalnızca yerleşim değişir.
    if adaptif and (bilgi["kirpilma_riski"] or bilgi["baslik_px"] < hedef):
        t = perf_counter()
        aday, katsayi = yerlestir(urun, geometri)
        kayit["olcek_sn"] = perf_counter() - t
        yeni, yeni_bilgi, _ = kompozisyon(aday, arka_plan, yon, baslik, aciklama, oran, kayit)
        if daha_iyi(bilgi, yeni_bilgi):
            if sonuc is not None:
                yeni["ilk_reklam"] = sonuc["reklam"]
            yeni["yerlesmis_urun"] = aday
            sonuc, bilgi = yeni, yeni_bilgi
            kayit.update(olcek=round(katsayi, 5), yerlesim_degisti=1)

    for ad in ("olcek_sn", "golge_sn", "alan_sn", "yazi_sn"):
        kayit[ad] = round(kayit[ad], 4)
    kayit.update(bilgi)
    if sonuc is None:
        raise ValueError("Metin için uygun alan bulunamadı. Metni kısalt veya ürün seçimini kontrol et.")
    # H1 maskesi her zaman ilk koordinatlarda kalır; ölçeklenmiş haliyle karıştırma.
    sonuc["maske"] = urun[:, :, 3]
    sonuc["urun"] = urun
    return sonuc
