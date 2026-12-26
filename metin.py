"""H3: Türkçe metni taşmadan yerleştir; harf ve kutu çakışmasını ayrıca denetle."""

import numpy as np
from negatif_alan import KONTRAST_HEDEFI, parlaklik
from PIL import Image, ImageDraw, ImageFont


def yazi_tipleri():
    """Başlık kalın, alt metin normal. Öncelik eski sürümdeki gibi Arial."""
    for normal, kalin in [
        (r"C:\Windows\Fonts\arial.ttf", r"C:\Windows\Fonts\arialbd.ttf"),
        ("DejaVuSans.ttf", "DejaVuSans-Bold.ttf"),
        (
            "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
            "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
        ),
    ]:
        try:
            ImageFont.truetype(normal, 16)
            ImageFont.truetype(kalin, 16)
            return normal, kalin
        except OSError:
            continue
    raise ValueError("Türkçe karakter destekleyen Arial veya DejaVu Sans bulunamadı.")


def satirlara_ayir(metin, font, ciz, en):
    """Sözcük tek başına sığmıyorsa kesmek yerine daha küçük boyut denenecek."""
    satirlar = []
    for paragraf in metin.splitlines():
        satir = ""
        for kelime in paragraf.split():
            if ciz.textlength(kelime, font=font) > en:
                return None
            deneme = (satir + " " + kelime).strip()
            if ciz.textlength(deneme, font=font) <= en:
                satir = deneme
            else:
                satirlar.append(satir)
                satir = kelime
        if satir:
            satirlar.append(satir)
    return satirlar


def satirlari_olc(ciz, baslik, aciklama, fontlar, boyut, en):
    """Her satır için metni, yazı tipini, önceki boşluğu ve gerçek harf sınırını bul."""
    normal, kalin = fontlar
    alt_boyut = max(9, round(0.48 * boyut))
    baslik_font = ImageFont.truetype(kalin, boyut)
    alt_font = ImageFont.truetype(normal, alt_boyut)
    ust = satirlara_ayir(baslik, baslik_font, ciz, en)
    alt = satirlara_ayir(aciklama, alt_font, ciz, en)
    if not ust or alt is None:
        return []

    satirlar = []
    for i, yazi in enumerate(ust):
        bosluk = 0 if i == 0 else max(1, round(0.13 * boyut))
        sinir = ciz.textbbox((0, 0), yazi, font=baslik_font)
        satirlar.append((yazi, baslik_font, bosluk, sinir))
    for i, yazi in enumerate(alt):
        bosluk = max(2, round(0.25 * boyut)) if i == 0 else max(1, round(0.15 * alt_boyut))
        sinir = ciz.textbbox((0, 0), yazi, font=alt_font)
        satirlar.append((yazi, alt_font, bosluk, sinir))
    return satirlar


def yazi_maskesi(en, boy, baslik, aciklama):
    """Büyükten küçüğe dene. Harfleri kutunun merkezine çiz."""
    fontlar = yazi_tipleri()
    pay = max(2, round(0.08 * min(en, boy)))
    ic_en, ic_boy = en - 2 * pay, boy - 2 * pay
    if not baslik.strip():
        raise ValueError("Başlık boş olamaz.")
    if min(ic_en, ic_boy) < 1:
        return None
    for boyut in range(max(10, round(0.52 * ic_boy)), 9, -1):
        maske = Image.new("L", (en, boy), 0)
        ciz = ImageDraw.Draw(maske)
        satirlar = satirlari_olc(ciz, baslik.strip(), aciklama.strip(), fontlar, boyut, ic_en)
        if not satirlar:
            continue
        genislik = max(sag - sol for _, _, _, (sol, ust, sag, alt) in satirlar)
        yukseklik = sum(alt - ust + ara for _, _, ara, (sol, ust, sag, alt) in satirlar)
        if genislik > ic_en or yukseklik > ic_boy:
            continue
        y = (boy - yukseklik) // 2
        for yazi, font, ara, (sol, ust, sag, alt) in satirlar:
            x = (en - (sag - sol)) // 2
            y += ara
            ciz.text((x - sol, y - ust), yazi, font=font, fill=255)
            y += alt - ust
        piksel = np.array(maske, dtype=np.uint8)
        ys, xs = np.where(piksel > 0)
        if (
            xs.size
            and xs.min() >= pay
            and xs.max() < en - pay
            and ys.min() >= pay
            and ys.max() < boy - pay
        ):
            return piksel, boyut
    return None


def metni_ekle(sahne, kutu, murekkep, engel, koruma):
    """Siyah veya beyaz harfleri karıştır. Kontrastı çizim öncesi zeminde ölç."""
    x, y = kutu["x"], kutu["y"]
    w, h = kutu["genislik"], kutu["yukseklik"]
    bolge = np.s_[y : y + h, x : x + w]
    arka = sahne[bolge]
    renk = 0 if kutu["metin_rengi"] == "siyah" else 255
    alfa = murekkep.astype(np.float32)[:, :, None] / 255
    reklam = sahne.copy()
    reklam[bolge] = np.rint(arka * (1 - alfa) + renk * alfa).astype(np.uint8)
    metin = np.zeros(sahne.shape[:2], np.uint8)
    metin[bolge] = murekkep

    harfler = murekkep > 0
    isik = parlaklik(arka[harfler])
    kontrast = (isik + 0.05) / 0.05 if renk == 0 else 1.05 / (isik + 0.05)
    kontrol = dict(
        kutu_cakisma_px=int(np.count_nonzero(engel[bolge])),
        yazi_cakisma_px=int(np.count_nonzero(harfler & (engel[bolge] > 0))),
        koruma_cakisma_px=int(np.count_nonzero(koruma[bolge])),
        kontrast_oran=round(float(np.mean(kontrast >= KONTRAST_HEDEFI)), 6),
    )
    if kontrol["kutu_cakisma_px"] or kontrol["yazi_cakisma_px"] or kontrol["koruma_cakisma_px"]:
        raise ValueError("Son kontrolde çakışma bulundu.")
    return reklam, metin, kontrol
