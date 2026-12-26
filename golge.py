"""H2: Ürünün tabanında koyu temas, gerisinde yumuşak silüet gölgesi."""

import cv2
import numpy as np


def tabani_bul(alfa):
    """Gölgeyi en büyük bağlı parçaya göre hesapla. Ürün maskesine dokunma."""
    ikili = (alfa > 0.5).astype(np.uint8)
    sayi, etiket, olcum, _ = cv2.connectedComponentsWithStats(ikili, connectivity=8)
    if sayi < 2:
        raise ValueError("Ürünün alfa maskesi boş.")
    # Etiket 0 arka plan olduğundan 1'den başlayarak alanı en büyük parçayı seç.
    ana = 1 + int(np.argmax(olcum[1:, cv2.CC_STAT_AREA]))
    maske = (etiket == ana).astype(np.float32)
    x, y, en, boy, _ = map(int, olcum[ana])
    if en < 3 or boy < 3:
        raise ValueError("Ürün maskesi çok küçük.")

    # Tek satır yerine son %4,5'lik bant, yuvarlak tabanlarda daha kararlıdır.
    taban = y + boy - 1
    bant = max(2, round(0.045 * boy))
    bolge = maske[taban - bant + 1 : taban + 1, x : x + en]
    dolu = np.flatnonzero(np.any(bolge > 0, axis=0))
    temas_eni = int(dolu[-1] - dolu[0] + 1)
    return maske, x, taban, en, boy, temas_eni


def isik_etkisi(yon, en, boy):
    """Yandan gelen ışıkta gölge daha uzun ve ters yöne eğiktir."""
    if yon == "on":
        return float(np.clip(0.15 * boy, 0.06 * en, 0.18 * en)), 0.0
    if yon not in ("sag", "sol"):
        raise ValueError("Işık yönü on, sag veya sol olmalı.")
    uzunluk = float(np.clip(0.19 * boy, 0.075 * en, 0.24 * en))
    kayma = min(0.25 * en, 0.18 * boy)
    if yon == "sag":
        kayma = -kayma
    return uzunluk, kayma


def yumusat(maske, sx, sy, koyuluk):
    yumusak = cv2.GaussianBlur(maske, (0, 0), sigmaX=sx, sigmaY=sy, borderType=cv2.BORDER_CONSTANT)
    return np.clip(yumusak * koyuluk, 0, 1)


def siluet_golgesi(maske, alfa, taban, boy, uzunluk, kayma):
    """Taban sabit kalsın; tepe noktası zemine uzarken soluklaşsın."""
    h, w = maske.shape
    sikisma = uzunluk / (boy - 1)
    egim = kayma / (boy - 1)
    # Her pikseli tabana uzaklığıyla orantılı ötele (afin dönüşüm).
    matris = np.array([[1, -egim, egim * taban], [0, -sikisma, taban * (1 + sikisma)]], dtype=np.float32)
    satirlar = np.arange(h, dtype=np.float32)
    yukseklik = np.clip((taban - satirlar) / (boy - 1), 0, 1)
    kaynak = maske * alfa * (1.0 - 0.60 * yukseklik[:, None])
    return cv2.warpAffine(kaynak, matris, (w, h), flags=cv2.INTER_LINEAR, borderMode=cv2.BORDER_CONSTANT)


def temas_golgesi(maske, x, taban, en, boy, temas_eni, oran):
    """Her sütunda zemine en yakın pikseli bul. Uzaklaştıkça temas zayıflar."""
    sutunlar = maske[:, x : x + en] > 0
    dolu = np.any(sutunlar, axis=0)
    en_alt = maske.shape[0] - 1 - np.argmax(sutunlar[::-1], axis=0)
    mesafe = taban - en_alt
    agirlik = np.exp(-0.5 * (mesafe / max(1.0, 0.025 * boy)) ** 2)

    sx = max(0.65, temas_eni * 0.035)
    sy = max(0.65, en * (0.008 + 0.005 * (1 - oran)))
    kalinlik = max(1, round(sy * 2))
    temas = np.zeros_like(maske)
    konumlar = np.arange(x, x + en)[dolu]
    temas[max(0, taban - kalinlik) : taban + kalinlik + 1, konumlar] = agirlik[dolu]
    return yumusat(temas, sx, sy, 0.29 + 0.08 * oran)


def golgelendir(urun, zemin, yon):
    """BGR sahne, gölge yoğunluğu ve yeniden yerleştirme için gereken ölçüler."""
    h, w = urun.shape[:2]
    alfa = urun[:, :, 3].astype(np.float32) / 255
    maske, x, taban, en, boy, temas_eni = tabani_bul(alfa)
    oran = temas_eni / en
    uzunluk, kayma = isik_etkisi(yon, en, boy)
    sx = max(1.0, en * (0.028 + 0.018 * (1 - oran)))
    sy = max(0.8, uzunluk * 0.20)
    siluet = siluet_golgesi(maske, alfa, taban, boy, uzunluk, kayma)
    yayilan = yumusat(siluet, sx, sy, 0.16 + 0.065 * oran)
    temas = temas_golgesi(maske, x, taban, en, boy, temas_eni, oran)

    # Önce zemini koyulaştır, sonra ürünü kendi alfa kanalı ile üzerine koy.
    golge = 1 - (1 - yayilan) * (1 - temas)
    zemin = zemin.astype(np.float32) * (1 - golge[:, :, None])
    agirlik = alfa[:, :, None]
    sahne = urun[:, :, :3] * agirlik + zemin * (1 - agirlik)
    sahne = np.clip(np.rint(sahne), 0, 255).astype(np.uint8)

    # Üç standart sapma taşma için yaklaşık bir sınırdır, kesin kırpılma kanıtı değil.
    alt_risk = h - 1 - taban < uzunluk + 3 * sy
    sol_risk = x + kayma - 3 * sx < 0
    sag_risk = x + en - 1 + kayma + 3 * sx >= w
    bilgi = dict(
        width=en,
        height=boy,
        projection_px=round(uzunluk, 2),
        lateral_px=round(kayma, 2),
        spread_sigma_x=round(sx, 2),
        spread_sigma_y=round(sy, 2),
        crop_warning=int(alt_risk or sol_risk or sag_risk),
    )
    return sahne, golge, bilgi
