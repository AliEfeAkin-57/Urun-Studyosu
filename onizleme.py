"""Hesaplama yapmaz; sonuçları, uyarıları ve indirme düğmelerini gösterir."""

from io import BytesIO
from pathlib import Path

import kayit
import streamlit as st
from PIL import Image


def yerlesim_bilgisi(satir, veriler, adaptif):
    """Yalnız farklı bir yerleşim seçildiyse ilk sonucu da göster."""
    if satir["yerlesim_degisti"]:
        st.caption(f"Ürün ölçeği: %{100 * satir['olcek']:.1f} · Başlık: {satir['baslik_px']} px")
        if "ilk_reklam" in veriler:
            with st.expander("İlk yerleşimle karşılaştır"):
                for k, label, size, risk in [
                    ("ilk_reklam", "İlk", satir["ilk_baslik_px"], satir["ilk_risk"]),
                    ("reklam", "Adaptif", satir["baslik_px"], satir["kirpilma_riski"]),
                ]:
                    st.image(
                        veriler[k],
                        caption=f"{label} · Başlık: {size} px · Gölge riski: {'var' if risk else 'yok'}",
                    )
    elif adaptif:
        st.caption(f"İlk yerleşim korundu · Başlık: {satir['baslik_px']} px")
    if satir["baslik_px"] < satir["hedef_baslik_px"]:
        st.warning("Başlık hedef boyutun altında. Metni kısaltmayı veya boyut sınırını artırmayı dene.")
    if satir["kirpilma_riski"]:
        st.warning("Gölge kenarda kesilebilir. Önizlemede ürün tabanını kontrol et.")
    if satir["kontrast_oran"] < 0.95:
        st.warning("Yazı kontrastı düşük olabilir. Zemin renklerini gözden geçir.")


def onizleme(dosya, satir, veriler, w, h, adaptif):
    """Ekrana küçük önizleme koy, indirmede tam boy PNG ver."""
    view = Image.open(BytesIO(veriler["reklam"]))
    view.thumbnail((840, 440))
    st.image(view)
    st.download_button(
        "Reklamı indir (PNG)",
        veriler["reklam"],
        Path(dosya).stem + "_reklam.png",
        "image/png",
        type="primary",
    )
    st.caption(
        f"{w} × {h} px · {satir['toplam_sn']:.2f} sn · Metin çakışması: {satir['yazi_cakisma_px']} px"
    )
    yerlesim_bilgisi(satir, veriler, adaptif)


def asamalari_goster(satir, veriler):
    """Maske, gölge, seçilen alan ve sonuç ölçümlerini göster."""
    with st.expander("İşlem aşamalarını göster"):
        labels = {
            "maske": "Ürün maskesi",
            "urun": "Şeffaf ürün",
            "zemin": "Arka plan",
            "golge": "Gölge maskesi",
            "sahne": "Gölgeli ürün",
            "alan": "Seçilen alan",
            "metin": "Yazı maskesi",
        }
        if "yerlesmis_urun" in veriler:
            labels["yerlesmis_urun"] = "Yerleşim sonrası şeffaf ürün"
        for j, (k, label) in enumerate(labels.items()):
            if j % 3 == 0:
                cols = st.columns(3)
            with cols[j % 3]:
                st.write(label)
                st.image(veriler[k])
                st.download_button("PNG indir", veriler[k], k + ".png", "image/png", key="dl_" + k)
        st.json(satir)


def rapor_goster(panel):
    """Tekrarlı denemeleri farklı fotoğraf sayısından ayır."""
    if kayit.CSV.exists():
        with panel:
            try:
                n, distinct, success = kayit.say()
                st.caption(
                    f"{n} deneme · {distinct} farklı fotoğraf · {success} farklı fotoğrafta çıktı"
                )
                st.download_button(
                    "Test raporunu indir", kayit.CSV.read_bytes(), "h4_raporu.csv", "text/csv"
                )
            except OSError:
                st.warning("Rapor okunamadı. CSV açıksa kapat.")
