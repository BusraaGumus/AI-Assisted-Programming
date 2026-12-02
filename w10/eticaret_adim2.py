"""
E-Ticaret Projesi · 2. Adım
Sepet yönetimi (app.js), kupon motoru (cart.html) ve ödeme akışını (checkout.html)
Gemini API ile tek yanıtta üretir, ayrıştırır ve 1. adımdaki sayfalara entegre eder.

Kullanım:
    python eticaret_adim2.py                       # üret + kaydet + entegre et
    python eticaret_adim2.py --sadece-entegrasyon  # API çağırmadan yalnızca entegrasyon
"""

import argparse
import os
import re
import sys

PROJE_KLASORU = os.path.dirname(os.path.abspath(__file__))
MODEL_NAME = "gemini-2.5-flash"

ONCEKI_SAYFALAR = ["index.html", "product.html", "contact.html"]
YENI_DOSYALAR = {
    "app.js": "===APP.JS===",
    "cart.html": "===CART.HTML===",
    "checkout.html": "===CHECKOUT.HTML===",
}

# Üretilen dosyada mutlaka bulunması gereken parçalar (basit kalite kontrolü)
ZORUNLU_PARCALAR = {
    "app.js": ["eticaret_sepet", "function sepeteEkle", "function adetDegistir", "function urunuSil", "function sepetiTemizle", "sepet-sayac"],
    "cart.html": ["app.js", "OGRENCI20", "HOSGELDIN100", "checkout.html", "fleur.css"],
    "checkout.html": ["app.js", "rotateY", "SP-", "fleur.css"],
}


def yol(dosya: str) -> str:
    return os.path.join(PROJE_KLASORU, dosya)


def oku(dosya: str) -> str:
    with open(yol(dosya), "r", encoding="utf-8") as f:
        return f.read()


def yaz(dosya: str, icerik: str) -> None:
    with open(yol(dosya), "w", encoding="utf-8") as f:
        f.write(icerik.rstrip() + "\n")


# --------------------------------------------------------------------------
# 1. Tasarım bağlamı: 1. adımdaki palet, font ve navbar yapısını topla
# --------------------------------------------------------------------------

def tasarim_baglamini_topla() -> dict[str, str]:
    """Mevcut sitenin tema dosyasını, navbar ve footer HTML'ini okur."""
    index = oku("index.html")

    header = re.search(r"<header>.*?</header>", index, flags=re.S)
    footer = re.search(r"<footer>.*?</footer>", index, flags=re.S)
    if not header or not footer:
        raise ValueError("index.html içinde <header> veya <footer> bulunamadı.")

    # Sepet linki artık cart.html'e gider ve aktif sınıfı sayfaya göre değişir.
    navbar = header.group(0)
    navbar = re.sub(r'<a href="[^"]*" id="sepet-ac" class="cart-btn">', '<a href="cart.html" class="cart-btn">', navbar)
    navbar = navbar.replace('<a href="index.html#sepet" class="cart-btn">', '<a href="cart.html" class="cart-btn">')
    navbar = navbar.replace(' class="active"', "")

    return {
        "tema_css": oku("fleur.css"),
        "navbar_html": navbar,
        "footer_html": footer.group(0),
        "urun_ornegi": re.search(r"\{.*?\}", oku("products.json"), flags=re.S).group(0),
    }


def sistem_mesaji_olustur(baglam: dict[str, str]) -> str:
    return f"""
Sen kıdemli bir front-end geliştiricisisin. 1. adımda üretilmiş "Fleur de Soie" adlı sanat baskısı
e-ticaret vitrinine (index.html, product.html, contact.html, products.json, fleur.css) sepet, kupon ve
ödeme akışı ekleyeceksin. Yeni bir tasarım icat ETME; mevcut siteyle birebir görsel uyum sağla.

## TASARIM BAĞLAMI (mevcut siteden alındı, aynen kullan)

Tema dosyası `fleur.css` (her sayfada kendi <style> bloğundan SONRA `<link rel="stylesheet" href="fleur.css" />` ile yüklenir):
```css
{baglam["tema_css"]}
```

Tasarım kuralları:
- Renkler yalnızca fleur.css değişkenleri: --bg fildişi, --surface, --surface-2, --text, --muted,
  --cyan (koyu yaprak yeşili, birincil buton), --purple (gül kurusu), --danger, --ok, --border.
  Başlık vurgusu #653346, ince pirinç çizgiler #a99b79 / #c9b48e.
- Başlıklar `font-family: var(--display)` (Baskerville serif, font-weight 400); gövde system-ui.
- Köşeler kare (border-radius: 0), ince 1px kenarlıklar, gölgesiz sade editoryal düzen.
  Öne çıkan kartlarda çift çizgi çerçeve: `box-shadow: inset 0 0 0 5px var(--surface), inset 0 0 0 6px #c9b48e`.
- Sayfa başlığı `<h1 class="page-title">`, `main` en fazla 1200px genişlik, mobil uyumlu.
- Mevcut sınıfları yeniden kullan: .btn-primary, .btn-outline, .qty-box, .qty-btn, .qty-val,
  .form-card, .form-group, .back-link, .badge, .cart-btn.

Her sayfada AYNEN kullanılacak navbar (yalnızca bulunulan sayfanın linkine class="active" ekle):
```html
{baglam["navbar_html"]}
```

Footer:
```html
{baglam["footer_html"]}
```

products.json ürün şeması örneği:
```json
{baglam["urun_ornegi"]}
```

## ÜRETİLECEK DOSYALAR

1) app.js — Ortak Sepet & Durum Motoru (tüm sayfalarda <script src="app.js"></script> ile yüklenir, global fonksiyonlar)
- localStorage anahtarı 'eticaret_sepet'; değer JSON dizisi: [{{id, ad, fiyat, gorsel, adet, stok}}].
- 1. adımdaki 'fleur_de_soie_sepet' anahtarı varsa bir kereye mahsus yeni anahtara taşı.
- sepeteEkle(urun, adet): ürün nesnesi alır; sepette varsa adedi artırır, stok sınırını asla aşmaz.
- adetDegistir(id, delta), urunuSil(id), sepetiTemizle().
- Her değişiklikte #sepet-sayac rozetini güncelle ve document üzerinde 'sepet:guncellendi' olayı yayınla.
- Ürün eklendiğinde sağ üstte 3 saniye görünüp kaybolan toast: 'Ürün sepete eklendi!'. Stok aşımında uyarı toast'u.
- Kupon motoru: OGRENCI20 → ara toplamdan %20, HOSGELDIN100 → 100 TL sabit indirim. Uygulanan kupon
  'eticaret_kupon' anahtarında saklanır. sepetOzetiHesapla() → {{araToplam, indirim, kargo, kdv, genelToplam}}:
  kargo indirimli tutar 1500 TL ve üzeriyse ücretsiz, değilse 75 TL; KDV %20 (indirimli tutar üzerinden).
- Toast stilleri fleur.css paletiyle uyumlu olsun (kare köşe, sol kenarda yeşil şerit, serif başlık).

2) cart.html — Sepetim & Kupon Sistemi
- Dinamik tablo: görsel, ad (product.html?id= linki), birim fiyat, - / + adet kontrolü, satır toplamı, sil butonu.
- Sepet boşsa 'Sepetiniz şu an boş' mesajı ve index.html'e giden 'Alışverişe Dön' butonu.
- Kupon alanı; geçersiz kodda kırmızı (var(--danger)) uyarı mesajı.
- Sipariş Özeti kartı: Ara Toplam, İndirim Tutarı, Kargo Ücreti, KDV (%20), Genel Toplam; 'Ödemeye Geç' → checkout.html.

3) checkout.html — Ödeme & Sipariş Onayı
- Teslimat formu: Ad Soyad, Telefon (05XX XXX XX XX, /^05\\d{{9}}$/ kontrolü), İl, İlçe, Açık Adres.
- İnteraktif sanal kredi kartı: Kart Numarası 4'lü gruplar halinde, Kart Sahibi ve Son Kullanma Tarihi (AA/YY)
  görsel kart üzerinde anlık güncellenir; CVV alanına odaklanınca kart CSS 3D flip ile (rotateY(180deg),
  backface-visibility: hidden, perspective) arka yüzüne döner. Kart görünümü: koyu yaprak yeşili zemin,
  pirinç çift çizgi çerçeve, Baskerville "Fleur de Soie" logosu.
- Sayfada "bu örnek vitrin ödeme almaz, kart bilgileri gönderilmez/saklanmaz" notu bulunsun.
- Tüm doğrulamalar geçince 'Siparişi Onayla' → sepeti temizle ve #SP-YYYY-NNNN formatında rastgele sipariş
  numarasıyla sipariş özet fişi göster (ürünler, tutarlar, teslimat adresi, kartın son 4 hanesi).

Güvenlik: Kullanıcı ya da ürün verisini innerHTML'e eklerken HTML kaçışı uygula.

## ÇIKTI FORMATI KURALI
Yanıtında yalnızca aşağıdaki 3 ayıraç etiketini kullan. Etiketlerin dışında açıklama veya
```js / ```html gibi markdown kod blokları yazma:

===APP.JS===
...
===CART.HTML===
<!DOCTYPE html>...
===CHECKOUT.HTML===
<!DOCTYPE html>...
""".strip()


# --------------------------------------------------------------------------
# 2. Model yanıtını ayrıştır
# --------------------------------------------------------------------------

def kod_blogu_temizle(metin: str) -> str:
    """Markdown kod çitlerini (```js, ```html, ```) temizler."""
    temiz = re.sub(r"^\s*```(?:javascript|js|html|css)?\s*\n?", "", metin.strip(), flags=re.IGNORECASE)
    temiz = re.sub(r"\n?\s*```\s*$", "", temiz.strip())
    return temiz.strip()


def bolumleri_ayristir(ham_cikti: str) -> dict[str, str]:
    """===APP.JS===, ===CART.HTML=== ve ===CHECKOUT.HTML=== bloklarını ayıklar."""
    konumlar = []
    for dosya, etiket in YENI_DOSYALAR.items():
        baslangic = ham_cikti.find(etiket)
        if baslangic == -1:
            raise ValueError(f"Eksik ayıraç etiketi: {etiket}")
        konumlar.append((baslangic, dosya, etiket))
    konumlar.sort()

    sonuclar: dict[str, str] = {}
    for idx, (baslangic, dosya, etiket) in enumerate(konumlar):
        icerik_baslangic = baslangic + len(etiket)
        bitis = konumlar[idx + 1][0] if idx + 1 < len(konumlar) else len(ham_cikti)
        sonuclar[dosya] = kod_blogu_temizle(ham_cikti[icerik_baslangic:bitis])
    return sonuclar


def ciktiyi_dogrula(dosyalar: dict[str, str]) -> None:
    """Zorunlu fonksiyon / anahtar / bağlantıların varlığını kontrol eder."""
    eksikler = []
    for dosya, parcalar in ZORUNLU_PARCALAR.items():
        for parca in parcalar:
            if parca not in dosyalar[dosya]:
                eksikler.append(f"{dosya}: '{parca}'")
    for dosya in ("cart.html", "checkout.html"):
        if not dosyalar[dosya].lstrip().lower().startswith("<!doctype html"):
            eksikler.append(f"{dosya}: <!DOCTYPE html> ile başlamıyor")
    if eksikler:
        raise ValueError("Model çıktısında eksikler var:\n  - " + "\n  - ".join(eksikler))


# --------------------------------------------------------------------------
# 3. Önceki sayfalara entegrasyon
# --------------------------------------------------------------------------

def sayfayi_entegre_et(sayfa: str) -> list[str]:
    """app.js'i bağlar ve navbar sepet linkini cart.html'e yönlendirir. Tekrar çalıştırmak güvenlidir."""
    icerik = oku(sayfa)
    yapilanlar = []

    # Navbar sepet ikonu → cart.html
    yeni = re.sub(r'<a href="(?:index\.html)?#sepet"(?: id="sepet-ac")? class="cart-btn">', '<a href="cart.html" class="cart-btn">', icerik)
    if yeni != icerik:
        icerik = yeni
        yapilanlar.append("sepet linki → cart.html")

    # app.js, sayfanın kendi satır içi script'inden ÖNCE yüklenmeli ki sepeteEkle() hazır olsun.
    if "app.js" not in icerik:
        govde = icerik.find("<body")
        satir_ici = icerik.find("<script>", govde)
        if satir_ici != -1:
            icerik = icerik[:satir_ici] + '<script src="app.js"></script>\n  ' + icerik[satir_ici:]
        else:
            icerik = icerik.replace("</body>", '<script src="app.js"></script>\n</body>')
        yapilanlar.append("app.js bağlandı")

    # 1. adımda sayfaya gömülü eski sepet kodu app.js ile çakışır; varsa uyar.
    if "fleur_de_soie_sepet" in icerik:
        yapilanlar.append("UYARI: sayfada eski 'fleur_de_soie_sepet' kodu var, app.js fonksiyonlarıyla değiştirin")

    yaz(sayfa, icerik)
    return yapilanlar


def entegrasyonu_calistir() -> None:
    print("\nEntegrasyon:")
    for sayfa in ONCEKI_SAYFALAR:
        if not os.path.exists(yol(sayfa)):
            print(f"[ATLA] {sayfa} bulunamadı.")
            continue
        sonuc = sayfayi_entegre_et(sayfa)
        print(f"[OK] {sayfa}: {', '.join(sonuc) if sonuc else 'zaten entegre'}")


# --------------------------------------------------------------------------
# 4. Ana akış
# --------------------------------------------------------------------------

def uretimi_calistir() -> None:
    import google.generativeai as genai
    from dotenv import load_dotenv

    load_dotenv(yol(".env"))
    load_dotenv()
    api_key = os.getenv("GEMINI_API_KEY") or os.getenv("API_KEY")
    if not api_key:
        raise ValueError(
            "API anahtarı bulunamadı. Proje klasöründeki .env dosyasına "
            "API_KEY=anahtarınız veya GEMINI_API_KEY=anahtarınız ekleyin."
        )
    genai.configure(api_key=api_key)

    mevcut = [d for d in YENI_DOSYALAR if os.path.exists(yol(d))]
    if mevcut:
        cevap = input(f"{', '.join(mevcut)} zaten var. Üzerine yazılsın mı? (e/h): ").strip().lower()
        if cevap != "e":
            print("Üretim iptal edildi.")
            return

    baglam = tasarim_baglamini_topla()
    print("[OK] Tasarım bağlamı (fleur.css, navbar, footer, ürün şeması) toplandı.")

    model = genai.GenerativeModel(model_name=MODEL_NAME, system_instruction=sistem_mesaji_olustur(baglam))
    print(f"[..] {MODEL_NAME} ile app.js, cart.html ve checkout.html üretiliyor...")
    response = model.generate_content(
        "Yukarıdaki kurallara göre 3 dosyayı tek yanıtta üret.",
        generation_config={"temperature": 0.3, "max_output_tokens": 32768},
    )

    ham_cikti = response.text or ""
    dosyalar = bolumleri_ayristir(ham_cikti)
    ciktiyi_dogrula(dosyalar)

    for dosya, icerik in dosyalar.items():
        yaz(dosya, icerik)
        print(f"[OK] {dosya} kaydedildi ({len(icerik):,} karakter).")


def main() -> None:
    parser = argparse.ArgumentParser(description="E-ticaret 2. adım: sepet, kupon ve ödeme akışı")
    parser.add_argument("--sadece-entegrasyon", action="store_true", help="API çağırmadan yalnızca mevcut sayfaları entegre et")
    args = parser.parse_args()

    try:
        if not args.sadece_entegrasyon:
            uretimi_calistir()
        entegrasyonu_calistir()
    except (ValueError, OSError) as hata:
        print(f"[HATA] {hata}", file=sys.stderr)
        sys.exit(1)

    print("\nÇalıştırmak için proje klasöründe şu komutu girin:")
    print("python -m http.server 8000  -->  http://localhost:8000")


if __name__ == "__main__":
    main()
