import json
import os
import re
import google.generativeai as genai
from dotenv import load_dotenv

load_dotenv()
API_KEY = os.getenv("GEMINI_API_KEY") or os.getenv("API_KEY")
if not API_KEY:
    raise ValueError(
        "API anahtarı bulunamadı. Proje klasöründeki .env dosyasına "
        "API_KEY=anahtarınız veya GEMINI_API_KEY=anahtarınız ekleyin."
    )

genai.configure(api_key=API_KEY)

MODEL_NAME = "gemini-2.5-flash"

SISTEM_MESAJI = """
Sen kıdemli bir full-stack ve arayüz geliştiricisisin. Kullanıcının verdiği mağaza konseptine uygun olarak:
1. En az 8 farklı ürün içeren geçerli bir JSON dizisi (`products.json`)
2. Ortak üst menü (navbar) ve alt bilgi (footer) paylaşan, mobil uyumlu (responsive) ve `products.json` verisini dinamik kullanan 3 HTML sayfası (`index.html`, `product.html`, `contact.html`)
üreteceksin.

`products.json` şeması (her nesne şu alanlara sahip olmalı):
{
  "id": 1,
  "ad": "Ürün Adı",
  "kategori": "Kategori",
  "fiyat": 2450,
  "eski_fiyat": 2900,
  "stok": 14,
  "puan": 4.8,
  "gorsel": "https://placehold.co/600x400/1a1a2e/00f5d4?text=Urun+Adi",
  "kisa_aciklama": "Kısa açıklama",
  "ozellikler": ["Özellik 1", "Özellik 2", "Özellik 3"]
}

Sayfa zorunlulukları:
- `index.html`: Ortak navbar (marka logosu, Ana Sayfa, İletişim, Sepetim ve `id="sepet-sayac"` canlı rozeti), hero banner, canlı arama kutusu (`input` eventi), `products.json` kategorilerine göre dinamik filtre butonları, `fetch('products.json')` ile dinamik kart gridi, indirim oranı rozeti, stok < 5 ise "Son X ürün!" uyarısı, `product.html?id=<id>` linkli "Detaylar" butonu ve "Sepete Ekle" butonu.
- `product.html`: URL'den `id` parametresini okuyup `products.json` içinde eşleştirme (geçersiz/eksik ID'de "Ürün bulunamadı" uyarısı), büyük görsel, kategori etiketi, puan, eski/yeni fiyat, `<ul>` teknik özellikler, stok bilgisi, stoku aşmayan `- / +` adet seçici ve "Sepete Ekle" butonu.
- `contact.html`: Kargo süresi, garanti koşulları ve müşteri memnuniyeti kartları, en az 4 soruluk açılır/kapanır (akordeon) SSS bölümü, Ad Soyad / E-posta / Konu / Mesaj alanları ve boş alan + e-posta format kontrolü yapan JavaScript doğrulaması.

ÇIKTI FORMATI KURALI:
Yanıtında yalnızca aşağıdaki 4 ayıraç etiketini kullan. Etiketlerin dışında açıklama veya ```json / ```html gibi markdown kod blokları yazma:

===PRODUCTS.JSON===
[ ... ]
===INDEX.HTML===
<!DOCTYPE html>...
===PRODUCT.HTML===
<!DOCTYPE html>...
===CONTACT.HTML===
<!DOCTYPE html>...
""".strip()


def kod_blogu_temizle(metin: str) -> str:
    """Markdown kod çitlerini (```json, ```html, ```) temizler."""
    temiz = re.sub(r"^\s*```(?:json|html|javascript|css)?\s*\n?", "", metin.strip(), flags=re.IGNORECASE)
    temiz = re.sub(r"\n?\s*```\s*$", "", temiz.strip())
    return temiz.strip()


def bolumleri_ayristir(ham_cikti: str) -> dict[str, str]:
    """Ayıraç etiketlerine göre 4 dosya içeriğini ayıklar."""
    etiketler = {
        "products.json": "===PRODUCTS.JSON===",
        "index.html": "===INDEX.HTML===",
        "product.html": "===PRODUCT.HTML===",
        "contact.html": "===CONTACT.HTML===",
    }

    sirali = sorted(etiketler.items(), key=lambda x: ham_cikti.find(x[1]))
    sonuclar: dict[str, str] = {}

    for idx, (dosya_adi, etiket) in enumerate(sirali):
        baslangic = ham_cikti.find(etiket)
        if baslangic == -1:
            raise ValueError(f"Eksik ayıraç etiketi bulundu: {etiket}")

        icerik_baslangic = baslangic + len(etiket)
        if idx + 1 < len(sirali):
            sonraki_etiket = sirali[idx + 1][1]
            bitis = ham_cikti.find(sonraki_etiket, icerik_baslangic)
            parca = ham_cikti[icerik_baslangic:bitis]
        else:
            parca = ham_cikti[icerik_baslangic:]

        sonuclar[dosya_adi] = kod_blogu_temizle(parca)

    return sonuclar


def json_dogrula_ve_kaydet(json_metni: str, cikti_yolu: str = "products.json") -> list:
    """JSON geçerliliğini json.loads() ile doğrular ve diske kaydeder."""
    veri = json.loads(json_metni)
    if not isinstance(veri, list) or len(veri) < 8:
        raise ValueError(f"products.json en az 8 ürün içeren bir JSON dizisi olmalı. Bulunan: {len(veri) if isinstance(veri, list) else type(veri)}")

    with open(cikti_yolu, "w", encoding="utf-8") as f:
        json.dump(veri, f, ensure_ascii=False, indent=2)

    return veri


def main() -> None:
    magaza_talebi = input("E-ticaret mağaza konseptinizi tanımlayın: ").strip()
    if not magaza_talebi:
        magaza_talebi = (
            "Fleur de Soie adlı bir sanat baskısı vitrini oluştur. "
            "Natürmort, bahçe manzarası ve tarihi vitray temalı en az sekiz baskı listele. "
            "Fildişi zemin, koyu yaprak yeşili, gül kurusu, ince pirinç tonlu çizgiler "
            "ve Baskerville benzeri serif başlıklar kullan. "
            "Ana sayfada kemerli bir görsel çerçevesi ve sade bir editoryal düzen oluştur."
        )

    model = genai.GenerativeModel(model_name=MODEL_NAME)
    prompt = f"{SISTEM_MESAJI}\n\nKullanıcı Mağaza Talebi:\n{magaza_talebi}"

    response = model.generate_content(
        prompt,
        generation_config={
            "temperature": 0.4,
            "max_output_tokens": 16000,
        },
    )

    ham_cikti = response.text or ""
    dosyalar = bolumleri_ayristir(ham_cikti)

    urunler = json_dogrula_ve_kaydet(dosyalar["products.json"], "products.json")
    print(f"[OK] products.json doğrulandı ve kaydedildi ({len(urunler)} ürün).")

    for html_dosya in ("index.html", "product.html", "contact.html"):
        with open(html_dosya, "w", encoding="utf-8") as f:
            f.write(dosyalar[html_dosya])
        print(f"[OK] {html_dosya} kaydedildi.")

    print("\nÇalıştırmak için proje klasöründe şu komutu girin:")
    print("python -m http.server 8000  -->  http://localhost:8000")


if __name__ == "__main__":
    main()
