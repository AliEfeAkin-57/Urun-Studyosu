"""Yerel kurulum testi: yapay bir ürün, 2 yöntem ve 3 ışık yönü. CSV'ye girmez."""

import cv2
import h4
import numpy as np
from maskeleme import maskele


def kontrol():
    im = np.full((400, 500, 3), 240, np.uint8)
    cv2.rectangle(im, (191, 85), (304, 330), (32, 73, 169), -1)
    sec = {"rect": [0.3, 0.1, 0.7, 0.92], "points": [[0.50, 0.50]]}
    for y in ("GrabCut", "HSV"):
        for tip, yon in zip(("Gradyan", "Düz", "Dokulu"), ("on", "sag", "sol")):
            r = {}
            out = h4.uret(
                im,
                sec,
                y,
                True,
                False,
                (15, 100, 100),
                tip,
                "#FAF0DC",
                "#A88C64",
                yon,
                "Ürünü Keşfet",
                "Detayları inceleyin.",
                100,
                r,
            )
            assert out["reklam"].shape == im.shape and out["metin"].any()
            assert r["kutu_cakisma_px"] == r["yazi_cakisma_px"] == r["koruma_cakisma_px"] == 0
            print(y, tip, yon, "OK")
    sec["points"] = [[0.34, 0.16]]
    mask = maskele(im, sec, "HSV", False, True)[:, :, 3]
    assert mask[150, 220] and not mask[70, 170]
    print("Ters HSV: OK")


def adaptif_kontrol():
    """Bir taşma örneğiyle ölçek ve ışık yönlerini dene; dosya yazma."""
    im = np.full((500, 500, 3), 240, np.uint8)
    cv2.rectangle(im, (9, 11), (490, 493), (32, 73, 169), -1)
    sec = {"rect": [0, 0, 1, 1], "points": [[0.5, 0.5]]}
    for yon in ("on", "sol", "sag"):
        r = {}
        out = h4.uret(
            im,
            sec,
            "HSV",
            True,
            False,
            (15, 100, 100),
            "Gradyan",
            "#FAF0DC",
            "#A88C64",
            yon,
            "Ürünü Keşfet",
            "Detayları inceleyin.",
            100,
            r,
            adaptif=True,
        )
        assert r["ilk_risk"] == 1 and r["kirpilma_riski"] == 0
        assert r["yazi_cakisma_px"] == 0 and 0 < r["olcek"] < 1
        assert out["reklam"].shape == im.shape and out["metin"].any()
        assert np.array_equal(out["maske"], out["urun"][:, :, 3])
        assert out["maske"].sum() > out["yerlesmis_urun"][:, :, 3].sum()
        print("Adaptif", yon, "OK")


if __name__ == "__main__":
    kontrol()
    adaptif_kontrol()
