"""Streamlit ekranı. Görüntü işleme için h4.uret çağrılır."""

import base64
import json
from pathlib import Path
from time import perf_counter

import cv2
import h4
import kayit
import streamlit as st
import streamlit.components.v1 as components
from onizleme import asamalari_goster, onizleme, rapor_goster
from PIL import Image

st.set_page_config(page_title="Ürün Stüdyosu", layout="wide")
secim = components.declare_component("urun_secimi", path=str(Path(__file__).resolve().parent / "secim"))


def png(a):
    ok, veriler = cv2.imencode(".png", a, [cv2.IMWRITE_PNG_COMPRESSION, 3])
    if not ok:
        raise ValueError("PNG yazılamadı.")
    return veriler.tobytes()


klasor = Path(__file__).resolve().parent
stil = (klasor / "stil.css").read_text(encoding="utf-8")
st.markdown("<style>" + stil + "</style>", unsafe_allow_html=True)


def yan_menu():
    """Yazı ve zemin ayarlarını topla. Denemeler varsayılan olarak kaydedilmez."""
    st.header("Reklam metni")
    title = st.text_input("Başlık", "Ürünü Keşfet", max_chars=80)
    sub = st.text_input("Alt metin", "Detayları inceleyin.", max_chars=160)
    oran = st.slider("Yazı boyutu sınırı (%)", 50, 160, 100, 5, help="Kutunun boyutu da üst sınırdır.")
    adaptif = st.toggle(
        "Adaptif ölçeklendirme",
        True,
        help="İlk düzende gölge riski varsa veya başlık küçükse ikinci bir yerleşim dener. Ürünü büyütmez.",
    )
    st.header("Arka plan ve gölge")
    tip = st.radio("Arka plan", ["Gradyan", "Düz", "Dokulu"], horizontal=True)
    aa, bb = st.columns(2)
    renk = aa.color_picker("Üst renk" if tip == "Gradyan" else "Zemin rengi", "#FAF0DC")
    alt = bb.color_picker("Alt renk", "#A88C64") if tip == "Gradyan" else renk
    yon = st.radio("Işık yönü", ["Ön", "Sol", "Sağ"], horizontal=True)
    isik = {"Ön": "on", "Sol": "sol", "Sağ": "sag"}[yon]
    st.divider()
    kaydet = st.toggle(
        "H4 test kaydı",
        False,
        help="Başarılı ve başarısız denemeler, ayarlar ve üretilen çıktılar bu bilgisayardaki h4_sonuclari klasörüne kaydedilir.",
    )
    if kaydet:
        st.caption("Her oluşturma denemesi yerel olarak kaydedilir. Tekrarlar farklı fotoğraf sayılmaz.")

    return (
        dict(
            tip=tip, renk=renk, alt=alt, yon=isik, baslik=title, aciklama=sub, oran=oran, adaptif=adaptif
        ),
        kaydet,
        st.container(),
    )


def urun_secimi():
    """Fotoğrafı ve uygulanacak maskeleme yöntemini seç."""
    st.subheader("Ürün seçimi")
    fotograf = st.file_uploader("Fotoğraf yükle", type=["jpg", "jpeg", "png", "webp"])
    yontem = st.radio("Maskeleme", ["GrabCut", "HSV"], horizontal=True)
    doldur = st.checkbox(
        "En büyük konturu doldur", True, help="Sepet ve kulp gibi boşluklu ürünlerde kapatmayı dene."
    )
    ters = False
    tol = (15, 100, 100)
    if yontem == "HSV":
        ters = st.checkbox("Arka plandan renk seç (ters maske)")
        with st.expander("Renk toleransları"):
            tol = (
                st.slider("H · Ton", 0, 45, 15),
                st.slider("S · Doygunluk", 0, 255, 100),
                st.slider("V · Parlaklık", 0, 255, 100),
            )
    return fotograf, dict(yontem=yontem, temiz=doldur, ters=ters, tol=tol)


def kutu_ciz(im, key, yontem, ters):
    """Küçültülmüş önizlemede seçim al. Fotoğraf veya yöntem değişirse seçimi sıfırla."""
    if yontem == "GrabCut":
        mesaj = "Dikdörtgenin dışında arka plan bırak."
    else:
        hedef = "arka plan" if ters else "ürün"
        mesaj = f"Sonra kutunun içinde {hedef} renklerine tıkla. Yeniden çizmek renkleri siler."
    st.caption("Ürünü çevreleyecek şekilde sürükle. " + mesaj)
    h, w = im.shape[:2]
    scale = min(1, 850 / w, 660 / h)
    prev = cv2.resize(im, (round(scale * w), round(scale * h)), interpolation=cv2.INTER_AREA)
    src = "data:image/png;base64," + base64.b64encode(png(prev)).decode("ascii")
    baslangic = {"rect": [0.02, 0.02, 0.98, 0.98], "points": []}
    secim_kimligi = key + yontem + str(ters)
    if st.session_state.get("aktif") != secim_kimligi:
        st.session_state.aktif = secim_kimligi
        st.session_state.secim_no = st.session_state.get("secim_no", 0) + 1
    sec = secim(
        pic=src,
        id=secim_kimligi,
        hsv=yontem == "HSV",
        initial=baslangic,
        default=baslangic,
        key="sec_" + str(st.session_state.secim_no),
    )
    return sec


def reklam_olustur(im, dosya, key, ayarlar, imza, kaydet):
    """Süreye PNG kodlama ve diske yazma dahil değil. Hatalı denemeler de kaydedilir."""
    st.session_state.pop("last", None)
    satir = dict(
        dosya=dosya,
        fotograf_id=key,
        yontem=ayarlar["yontem"],
        arka_plan=ayarlar["tip"],
        isik=ayarlar["yon"],
        durum="hata",
    )
    with st.spinner("Maske, gölge ve metin alanı hesaplanıyor…"):
        t = perf_counter()
        veriler = {}
        try:
            result = h4.uret(im, **ayarlar, kayit=satir)
            satir["toplam_sn"] = round(perf_counter() - t, 4)
            veriler = {k: png(v) for k, v in result.items()}
            satir["durum"] = "basarili"
            st.session_state.last = (imza, satir, veriler)
        except (ValueError, RuntimeError, cv2.error, OSError, MemoryError) as e:
            satir["toplam_sn"] = round(perf_counter() - t, 4)
            satir["hata"] = str(e)[:500] or "Bellek yetersiz. Daha küçük bir fotoğraf dene."
            st.error(satir["hata"])
        if kaydet:
            try:
                kayit.yaz(satir, ayarlar, veriler)
            except OSError as e:
                st.error("Kayıt yapılamadı. CSV açıksa kapat ve tekrar dene. " + str(e))


def ana_ekran():
    st.title("Ürün Stüdyosu")
    with st.sidebar:
        ayarlar, kaydet, panel = yan_menu()
    sol, sag = st.columns(2, gap="large")
    with sol:
        fotograf, secenekler = urun_secimi()
        ayarlar.update(secenekler)
    sag.subheader("Reklam önizlemesi")
    if fotograf is None:
        st.session_state.pop("last", None)
        st.session_state.pop("aktif", None)
        sag.info("Başlamak için ürün fotoğrafını yükle. Referans maskesi gerekmez.")
        rapor_goster(panel)
        return

    with sol:
        try:
            im, key = h4.oku(fotograf.getvalue())
        except (ValueError, OSError, Image.DecompressionBombError, cv2.error) as hata:
            st.error("Görsel açılamadı: " + str(hata))
            return
        ayarlar["sec"] = kutu_ciz(im, key, ayarlar["yontem"], ayarlar["ters"])

    # Eski bir reklamı yeni ayarların sonucu gibi göstermemek için imzayı kontrol et.
    imza = key + json.dumps(ayarlar, sort_keys=True)
    with sag:
        eksik_baslik = not ayarlar["baslik"].strip()
        eksik_ornek = ayarlar["yontem"] == "HSV" and not ayarlar["sec"]["points"]
        if eksik_baslik:
            st.warning("Bir başlık gir.")
        elif eksik_ornek:
            st.info("Kutunun içinden en az bir renk örneği seç.")
        if st.button("Reklam oluştur", type="primary", disabled=eksik_baslik or eksik_ornek):
            reklam_olustur(im, fotograf.name, key, ayarlar, imza, kaydet)
    rapor_goster(panel)
    if "last" not in st.session_state:
        sag.caption("Sonuçta ürünün kenarlarını, gölgeyi ve yazı boyutunu kontrol et.")
        return
    onceki_imza, satir, veriler = st.session_state.last
    if onceki_imza != imza:
        sag.caption("Seçimler değişti. Önizlemeyi yenilemek için reklamı yeniden oluştur.")
        return
    with sag:
        h, w = im.shape[:2]
        onizleme(fotograf.name, satir, veriler, w, h, ayarlar["adaptif"])
    asamalari_goster(satir, veriler)


ana_ekran()
