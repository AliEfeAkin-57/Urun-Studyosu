"""H3: Ürün ve gölgenin kaplamadığı bölgelerden yazı için en uygun kutuyu seç."""

import cv2
import numpy as np

GENISLIKLER = (0.18, 0.22, 0.27, 0.32, 0.38, 0.45, 0.52, 0.60)
YUKSEKLIKLER = (0.07, 0.09, 0.12, 0.15, 0.19, 0.23, 0.28)
KONTRAST_HEDEFI = 4.5


def parlaklik(bgr):
    """sRGB değerlerini doğrusallaştır. OpenCV kanal sırası mavi, yeşil, kırmızıdır."""
    renk = np.arange(256, dtype=np.float32) / 255
    tablo = np.where(renk <= 0.04045, renk / 12.92, ((renk + 0.055) / 1.055) ** 2.4)
    return 0.0722 * tablo[bgr[..., 0]] + 0.7152 * tablo[bgr[..., 1]] + 0.2126 * tablo[bgr[..., 2]]


def engeller(urun, golge):
    """Yazı, çok soluk gölgeye bile değmesin. Kısa kenarın %1,5'i kadar pay ekle."""
    engel = ((urun[:, :, 3] >= 1) | (golge >= 1)).astype(np.uint8)
    if engel.all():
        mesafe = np.zeros_like(engel, dtype=np.float32)
    else:
        mesafe = cv2.distanceTransform(1 - engel, cv2.DIST_L2, cv2.DIST_MASK_PRECISE)
    pay = max(2, round(0.015 * min(engel.shape)))
    return engel, mesafe <= pay, mesafe


def toplam_tablosu(maske):
    """İntegral görüntü: her hücre, sol üstünden kendisine kadarki toplamı tutar."""
    return cv2.integral(maske.astype(np.uint8), sdepth=cv2.CV_32S)


def say(tablo, kutu):
    """Dört köşe kullanarak kutudaki işaretli pikselleri yeniden taramadan say."""
    x, y, w, h = kutu
    return int(tablo[y + h, x + w]) - int(tablo[y, x + w]) - int(tablo[y + h, x]) + int(tablo[y, x])


def konumlar(bas, son, adim):
    if son < bas:
        return []
    # Adım tam bölmese bile en sağ ve en alt konumu dene.
    return sorted(set(range(bas, son + 1, adim)) | {son})


def adaylar(en, boy):
    """H3'te kullanılan ızgarayı soldan sağa, yukarıdan aşağıya tara."""
    pay = max(2, round(0.025 * min(en, boy)))
    for w in sorted({round(en * f) for f in GENISLIKLER}):
        for h in sorted({round(boy * f) for f in YUKSEKLIKLER}):
            if w < 32 or h < 20 or not 1.4 <= w / h <= 5.0:
                continue
            for y in konumlar(pay, boy - pay - h, pay):
                for x in konumlar(pay, en - pay - w, pay):
                    yield x, y, w, h


def puanla(kutu, mesafe, kenarlar, siyah, beyaz):
    """Beş ölçütü birleştir. Bu değer maske doğruluğu veya kullanıcı puanı değildir."""
    boy, en = mesafe.shape
    x, y, w, h = kutu
    alan = w * h
    siyah_oran = say(siyah, kutu) / alan
    beyaz_oran = say(beyaz, kutu) / alan
    renk = "siyah" if siyah_oran >= beyaz_oran else "beyaz"
    kontrast = max(siyah_oran, beyaz_oran)

    boyut = min(1.0, w / (0.42 * en)) * min(1.0, h / (0.16 * boy))
    oran = max(0.0, 1 - abs(np.log((w / h) / 2.5)) / np.log(2.5))
    merkez = float(mesafe[y + h // 2, x + w // 2])
    hedef = max(1.0, 0.20 * min(en, boy))
    uzaklik = max(0.0, 1 - abs(merkez - hedef) / (2 * hedef))
    sadelik = 1 - min(1.0, (say(kenarlar, kutu) / alan) / 0.15)
    puan = 0.20 * boyut + 0.15 * oran + 0.20 * uzaklik + 0.20 * sadelik + 0.25 * kontrast
    return round(float(puan), 6), renk


def alan_bul(urun, golge, sahne):
    engel, koruma, mesafe = engeller(urun, golge)
    yasak = toplam_tablosu(koruma)
    gri = cv2.cvtColor(sahne, cv2.COLOR_BGR2GRAY)
    kenarlar = toplam_tablosu(cv2.Canny(gri, 80, 160) > 0)
    isik = parlaklik(sahne)
    siyah = toplam_tablosu((isik + 0.05) / 0.05 >= KONTRAST_HEDEFI)
    beyaz = toplam_tablosu(1.05 / (isik + 0.05) >= KONTRAST_HEDEFI)

    boy, en = engel.shape
    secilen = None
    en_iyi = (-1, 0)
    for kutu in adaylar(en, boy):
        if say(yasak, kutu) > 0:
            continue
        puan, renk = puanla(kutu, mesafe, kenarlar, siyah, beyaz)
        x, y, w, h = kutu
        # Puanlar eşitse geniş alan, o da eşitse ilk bulunan kutu kazanır.
        if (puan, w * h) > en_iyi:
            en_iyi = (puan, w * h)
            secilen = dict(x=x, y=y, genislik=w, yukseklik=h, metin_rengi=renk, toplam_puan=puan)
    return secilen, engel, koruma


def kutuyu_goster(sahne, kutu):
    """Yeşil kutuyu yalnızca tanı görüntüsüne çiz; reklama ekleme."""
    kopya = sahne.copy()
    x, y = kutu["x"], kutu["y"]
    son = x + kutu["genislik"] - 1, y + kutu["yukseklik"] - 1
    kalinlik = max(2, round(min(sahne.shape[:2]) * 0.003))
    cv2.rectangle(kopya, (x, y), son, (12, 136, 67), kalinlik)
    return kopya
