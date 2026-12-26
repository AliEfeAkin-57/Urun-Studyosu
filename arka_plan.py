"""H1: Renkleri OpenCV sırasına çevirip ürünle aynı boyda bir zemin hazırla."""

import numpy as np


def bgr(kod):
    kirmizi, yesil, mavi = bytes.fromhex(kod[1:])
    return mavi, yesil, kirmizi


def zemin(w, h, tip, renk, alt):
    ust_renk = bgr(renk)
    if tip == "Gradyan":
        # Üst satırda oran 0, alt satırda 1. Her satır tek renktir.
        oran = np.linspace(0, 1, h, dtype=np.float32).reshape(h, 1, 1)
        satir = (1 - oran) * np.array(ust_renk, dtype=np.float32)
        satir += oran * np.array(bgr(alt), dtype=np.float32)
        return np.repeat(satir, w, axis=1).astype(np.uint8)
    if tip == "Dokulu":
        # Aynı ayarlarla tekrar üretildiğinde doku değişmesin.
        ureteci = np.random.default_rng(42)
        gurultu = ureteci.normal(0, 5, (h, w, 1)).astype(np.float32)
        doku = np.full((h, w, 3), ust_renk, dtype=np.float32) + gurultu
        return np.clip(doku, 0, 255).astype(np.uint8)
    return np.full((h, w, 3), ust_renk, dtype=np.uint8)
