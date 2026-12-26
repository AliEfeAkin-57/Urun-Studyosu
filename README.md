# Ürün Stüdyosu

Bir ürün fotoğrafını yeni bir zemine yerleştiren, gölgesini oluşturan ve reklam metni için boş alan arayan yarı otomatik bir görüntü işleme uygulaması. Kullanıcı ürünü işaretler; uygulama maskeleme, gölge ve metin yerleşimini aynı ürün maskesinden hesaplar. Eğitilmiş bir ağ veya harici bir görüntü API’si gerekmez.

![Sabit ve adaptif metin yerleşimlerinin karşılaştırması](belgeler/yerlesim.png)

**Neden sabit konum yeterli değil?** 092 numaralı örnekte sağ üstteki başlık şişenin pompasını kapatıyor. Aynı yazı boş alana taşındığında ürün maskesiyle kesişen harf pikseli sayısı 26.261’den sıfıra düşüyor.

## Windows’ta çalıştırma

1. Depoyu klonlayın veya **Code → Download ZIP** ile indirin. ZIP kullanıyorsanız önce tüm dosyaları ayıklayın.
2. 64 bit Python 3.10 veya üstü gerekir. Önerilen sürüm Python 3.12’dir.
3. `baslat.bat` dosyasını açın. İlk kurulum için internet gerekir. Onay verirseniz (**E**) başlatıcı, `requirements.txt` bağımlılıklarını kullanıcıya özel `%USERPROFILE%\.UrunStudyosu\H4_venv` ortamına yükler. Ortam hazırsa kurulum atlanır.
4. Tarayıcı açılmazsa konsoldaki yerel adresi kullanın. Çalışırken konsolu açık bırakın. Durdurmak için **Ctrl+C** kullanın.

### İlk reklamı oluşturma

- `ornekler/urun_023.png` dosyasını yükleyin. **GrabCut** seçin, örgü aralıklarını korumak için **En büyük konturu doldur** seçeneğini kapatın.
- Sepeti tam çevreleyen bir kutu çizin. Kutunun dışında bir miktar arka plan bırakın.
- Gradyan arka plan, ön ışık ve adaptif ölçeklendirmeyi seçin. **Reklam oluştur** düğmesine basın.
- İşlem aşamalarından maskeyi kontrol edin ve sonucu PNG olarak indirin. İkinci örnek için `ornekler/urun_050.png` dosyasını deneyin.

## Yöntem

![İşlem akışı](belgeler/akis.png)

| Adım | İşlem | İlgili dosyalar |
| --- | --- | --- |
| Kullanıcı seçimi | Fotoğraf, ürün kutusu, renk örnekleri ve reklam metni | `app.py`, `secim/index.html` |
| Bölütleme | GrabCut veya HSV ile maske, isteğe bağlı kontur doldurma | `maskeleme.py` |
| Kompozisyon | Arka plan, silüet gölgesi ve taban temas gölgesi | `arka_plan.py`, `golge.py` |
| Metin | Ürün ve gölgenin dışındaki adayları değerlendirme, yazıyı sığdırma | `negatif_alan.py`, `metin.py` |
| İkinci yerleşim | Gerekirse aynı maskeyle yeni konum ve ölçek deneme | `olcekleme.py`, `h4.py` |
| Çıktı | Önizleme ve isteğe bağlı yerel test kaydı | `onizleme.py`, `kayit.py` |

## Proje deneyleri

| Aşama | Gözlem |
| --- | --- |
| H1 · 30 referans maskeli örnek | Temizleme sonrası ortalama IoU: GrabCut 0,8898; HSV 0,8584. |
| H2 · 7 ürün, ön ışık, ikinci tur | Beş yanıt setinde ortalama doğallık puanı: silüet 3,14/5; adaptif gölge 3,60/5. |
| H3 · 30 örnek | Engel maskesine değen metin kutusu: sabit sağ üstte 4, adaptif yerleşimde 0. |
| H4 · 30 farklı fotoğraf | 30 çıktı alındı. 12 fotoğrafta ikinci düzen denendi, 11’inde seçildi. Gölge kırpılma uyarısı 11’den 0’a indi. |

H4 ortalama işlem süresi 3,65 saniyedir (Intel Core i7-13620H, 32 GB RAM). Kullanıcı seçimi ve diske kayıt bu süreye dahil değildir. H1 ve H4 testlerinde 25 ürün numarası ortaktır. Tablodaki ölçümler proje deneylerine aittir; depodaki iki örnek tüm deneyi tekrarlamak için yeterli değildir.

**Sınırlar:** Şeffaf ürünlerde ve ürünle benzer renkteki arka planlarda maskeyi gözle kontrol edin. Sıfır çakışma yalnızca hesaplanan maske için geçerlidir. Ölçeklendirme yanlış maskeyi düzeltmez.

## İşlev kontrolü

İlk kurulumdan sonra proje klasöründe Windows Komut İstemi’ni açın:

```bat
"%USERPROFILE%\.UrunStudyosu\H4_venv\Scripts\python.exe" -B kontrol.py
```

Bu komut yapay görsellerle işlevleri sınar. Uygulamada isteğe bağlı test kaydı açılırsa ölçümler ve ürün çıktıları yerel `h4_sonuclari/` klasörüne yazılır. Klasör Git takibine dahil edilmez.

## Veri ve yöntem kaynakları

- Örnek ürünler: [Finegrain Product Masks Lite](https://huggingface.co/datasets/finegrain/finegrain-product-masks-lite) — Finegrain, veri kartında belirtilen lisans: MIT. Bu açıklama veri kümesi içindir.
- C. Rother, V. Kolmogorov ve A. Blake, [GrabCut: Interactive Foreground Extraction Using Iterated Graph Cuts](https://doi.org/10.1145/1015706.1015720), 2004.
- OpenCV, [İntegral görüntü ve mesafe dönüşümü](https://docs.opencv.org/4.13.0/d7/d1b/group__imgproc__misc.html).
