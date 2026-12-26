"""H1: Ürünü arka plandan ayır. Maskede beyaz ürün, siyah arka plandır."""

import cv2
import numpy as np


def piksel_kutusu(dikdortgen, en, boy):
    """Ekrandaki 0–1 arası konumları fotoğrafın piksel koordinatlarına dönüştür."""
    sol, ust, sag, alt = dikdortgen
    x1, x2 = round(float(sol) * en), round(float(sag) * en)
    y1, y2 = round(float(ust) * boy), round(float(alt) * boy)
    iceride = 0 <= x1 < x2 <= en and 0 <= y1 < y2 <= boy
    if not iceride or min(x2 - x1, y2 - y1) < 8:
        raise ValueError("Ürünün tamamını içeren daha geniş bir alan çiz.")
    return x1, y1, x2, y2


def grabcut_maskesi(resim, kutu):
    """Hız için küçük görüntüde etiketle, maskeyi özgün boyuta geri taşı."""
    boy, en = resim.shape[:2]
    oran = min(1000 / en, 700 / boy, 1.0)
    w, h = int(en * oran), int(boy * oran)
    kucuk = cv2.resize(resim, (w, h), interpolation=cv2.INTER_AREA)
    x1, y1, x2, y2 = kutu
    x, y = round(x1 * w / en), round(y1 * h / boy)
    genislik = round(x2 * w / en) - x
    yukseklik = round(y2 * h / boy) - y
    if min(genislik, yukseklik) < 3 or w * h - genislik * yukseklik < 10:
        raise ValueError("Kutuyu ürünün çevresine çiz; kutunun dışında biraz arka plan bırak.")

    # GrabCut dışarıyı kesin arka plan sayar. İki renk modelini 5 tur günceller.
    etiket = np.zeros((h, w), np.uint8)
    arka_model = np.zeros((1, 65), np.float64)
    urun_model = np.zeros((1, 65), np.float64)
    cv2.grabCut(
        kucuk, etiket, (x, y, genislik, yukseklik), arka_model, urun_model, 5, cv2.GC_INIT_WITH_RECT
    )
    kesin = etiket == cv2.GC_FGD
    muhtemel = etiket == cv2.GC_PR_FGD
    maske = np.where(kesin | muhtemel, 255, 0).astype(np.uint8)
    # En yakın komşu kullanılırsa 0 ve 255 arasına gri değerler girmez.
    return cv2.resize(maske, (en, boy), interpolation=cv2.INTER_NEAREST)


def hsv_maskesi(resim, kutu, noktalar, tolerans, ters):
    """Sadece seçilen bölgeyi tara. Örneklerden birine uyan piksel yeterlidir."""
    boy, en = resim.shape[:2]
    x1, y1, x2, y2 = kutu
    bolge = cv2.cvtColor(resim[y1:y2, x1:x2], cv2.COLOR_BGR2HSV)
    # Çıkarma sırasında negatif farklar uint8'de taşmasın.
    ton, doygunluk, parlaklik = cv2.split(bolge.astype(np.int16))
    h_tol, s_tol, v_tol = tolerans
    maske = np.zeros(ton.shape, np.uint8)
    ornek_var = False

    for px, py in noktalar:
        x, y = int(px * en) - x1, int(py * boy) - y1
        if not (0 <= x < x2 - x1 and 0 <= y < y2 - y1):
            continue
        ornek_var = True
        # Tek bir gürültülü piksel yerine en çok 5×5 komşuluğun medyanını al.
        parca = bolge[max(0, y - 2) : y + 3, max(0, x - 2) : x + 3]
        h, s, v = np.median(parca.reshape(-1, 3), axis=0).astype(int).tolist()
        # OpenCV'de ton daireseldir: 179 ile 0 arasındaki uzaklık 1'dir.
        fark = np.abs(ton - h)
        yakin_ton = np.minimum(fark, 180 - fark) <= h_tol
        yakin_doygunluk = np.abs(doygunluk - s) <= s_tol
        yakin_parlaklik = np.abs(parlaklik - v) <= v_tol
        maske[yakin_ton & yakin_doygunluk & yakin_parlaklik] = 255

    if not ornek_var:
        raise ValueError("Dikdörtgenin içine tıklayarak en az bir renk örneği seç.")
    if ters:
        return cv2.bitwise_not(maske)
    return maske


def temizle(ham, boyut, doldur):
    """Kapama küçük boşlukları azaltır. Dış kontur doldurma isteğe bağlıdır."""
    cekirdek = np.ones((boyut, boyut), np.uint8)
    maske = cv2.morphologyEx(ham, cv2.MORPH_CLOSE, cekirdek)
    if not doldur:
        return maske
    konturlar, _ = cv2.findContours(maske.copy(), cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
    if not konturlar:
        return maske
    # Sepet gibi ürünlerde gerçek delikler de kapanabileceği için bu adım kapatılabilir.
    en_buyuk = max(konturlar, key=cv2.contourArea)
    sonuc = np.zeros_like(maske)
    cv2.drawContours(sonuc, [en_buyuk], -1, 255, thickness=cv2.FILLED)
    return sonuc


def maskele(im, sec, yontem, temiz=True, ters=False, tol=(15, 100, 100)):
    """Arka planı tamamen saydam olan dört kanallı (BGRA) bir ürün döndür."""
    boy, en = im.shape[:2]
    kutu = piksel_kutusu(sec["rect"], en, boy)
    if yontem == "GrabCut":
        ham = grabcut_maskesi(im, kutu)
        maske = temizle(ham, 5, temiz)
    elif yontem == "HSV":
        ham = hsv_maskesi(im, kutu, sec["points"], tol, ters)
        x1, y1, x2, y2 = kutu
        maske = np.zeros((boy, en), np.uint8)
        maske[y1:y2, x1:x2] = temizle(ham, 3, temiz)
    else:
        raise ValueError("Yöntem seçimi geçersiz.")
    if np.count_nonzero(maske) < 20 or np.all(maske):
        raise ValueError("Ürün ayrılamadı. Kutuyu yeniden çiz veya renk örneklerini değiştir.")
    urun = cv2.cvtColor(im, cv2.COLOR_BGR2BGRA)
    urun[:, :, 3] = maske
    urun[maske == 0] = 0
    return urun
