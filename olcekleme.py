"""Ürünü kesmeden, aynı boyutlu tuvalde gölgeye ve metne yer açar."""

import cv2
import numpy as np


def baslik_hedefi(en, boy):
    # Tasarım hedefi; bilimsel bir okunabilirlik sınırı değildir.
    return max(12, round(0.04 * min(en, boy)))


def yerlestir(urun, golge):
    """İkinci yerleşimi H2'nin ölçtüğü gölge boyutlarından hesapla."""
    boy, en = urun.shape[:2]
    x, y, w, h = cv2.boundingRect(urun[:, :, 3])
    # Yanlara yayılan bulanıklığı ve yönlü gölgenin kaymasını hesaba kat.
    yayilma = 3 * golge["spread_sigma_x"]
    kayma = golge["lateral_px"]
    sol = yayilma + max(0, -kayma)
    sag = yayilma + max(0, kayma)
    alt = golge["projection_px"] + 3 * golge["spread_sigma_y"]

    # Üstte H3 için metin şeridi, çevrede yuvarlama ve kenar payı.
    pay = max(5, round(0.015 * min(en, boy)))
    ust = round(0.17 * boy)
    yatay = (en - 2 * pay) / (w + sol + sag)
    dikey = (boy - ust - pay) / (h + alt)
    oran = min(1.0, yatay, dikey)  # Küçük ürünü büyütme.
    yeni_w = max(1, round(w * oran))
    yeni_h = max(1, round(h * oran))

    # Ürün ve gölgeden oluşan grubun merkezi kullanılabilir alanın ortasıdır.
    yeni_x = round((en - yeni_w + (sol - sag) * oran) / 2)
    yeni_y = ust + round((boy - ust - pay - yeni_h - alt * oran) / 2)
    parca = urun[y : y + h, x : x + w]
    if (w, h) != (yeni_w, yeni_h):
        # H1'de saydam pikseller siyahtır. Alan ortalaması sonrası rengi
        # alfa değerine bölerek kenarlarda siyah çizgi oluşmasını önle.
        parca = cv2.resize(parca, (yeni_w, yeni_h), interpolation=cv2.INTER_AREA)
        alfa = parca[:, :, 3:4].astype(np.float32) / 255
        renk = parca[:, :, :3] / np.maximum(alfa, 1 / 255)
        parca[:, :, :3] = np.clip(np.rint(renk), 0, 255).astype(np.uint8)
    tuval = np.zeros_like(urun)
    tuval[yeni_y : yeni_y + yeni_h, yeni_x : yeni_x + yeni_w] = parca
    return tuval, oran
