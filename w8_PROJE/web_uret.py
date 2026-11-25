import os
import re
import time
from dotenv import load_dotenv
from google import genai
from google.genai import types
from google.genai.errors import ServerError

# web_uret.py ile aynı klasördeki .env dosyasını yükle
load_dotenv()

API_KEY = os.getenv("API_KEY") or os.getenv("GEMINI_API_KEY")
if not API_KEY:
    raise ValueError(
        "API anahtarı bulunamadı. .env dosyasına API_KEY veya GEMINI_API_KEY ekleyin."
    )

client = genai.Client(api_key=API_KEY)

sistem_mesaji = """
Sen deneyimli bir Frontend geliştiricisisin. Kullanıcının tasarım talebine göre birbirine bağlı üç ayrı HTML sayfası üreteceksin.

KESİN KURALLAR:
1. Yanıtını YALNIZCA aşağıdaki üç ayıraç etiketi kullanarak üret. Etiketlerin dışında açıklama, selamlama veya ek metin yazma:
===INDEX.HTML===
(tam HTML kodu)
===FORGOT_PASSWORD.HTML===
(tam HTML kodu)
===SIGNUP.HTML===
(tam HTML kodu)

2. Tüm CSS ve JavaScript kodlarını harici dosya yerine doğrudan ilgili HTML dosyalarının içine (<style> ve <script> etiketleriyle) gömülü yaz.
3. Tasarım modern, profesyonel, karanlık mod (Dark Mode) ve mobil uyumlu (responsive) olsun. Butonlarda hover/parlama animasyonu bulunsun.
4. Sayfalar arası geçiş bağlantıları (href) eksiksiz çalışsın:
   - index.html: E-posta alanı, Şifre alanı, Giriş Yap butonu, Şifremi Unuttum bağlantısı (forgot_password.html), Üye Ol bağlantısı (signup.html).
   - forgot_password.html: Şifremi unuttum başlığı, E-posta adresi alanı, Şifre sıfırlama bağlantısı gönder butonu, Giriş sayfasına dön bağlantısı (index.html).
   - signup.html: Ad Soyad alanı, E-posta alanı, Şifre alanı, Şifre tekrar alanı, Üye Ol butonu, Giriş sayfasına dön bağlantısı (index.html).
5. JavaScript ile form doğrulama (boş alan kontrolü, geçerli e-posta formatı, şifre eşleşme kontrolü ve kullanıcıya anlaşılır hata/başarı mesajı gösterme) ve şifre alanlarında göster/gizle özelliği ekle.
"""

tasarim_talebi = (
    "Modern, profesyonel, karanlık temalı bir üyelik sistemi oluştur. "
    "Mor ve mavi neon renkler kullan. Login, Forgot Password ve Signup sayfaları "
    "aynı tasarım dilini kullansın. Sayfalar arasında geçişler çalışsın. "
    "Butonların üzerine gelindiğinde parlama efekti oluşsun."
)

modeller = ["gemini-3.8-flash", "gemini-3.5-flash"]
response = None

for model_adi in modeller:
    for deneme in range(1, 4):
        try:
            print(f"İstek gönderiliyor -> Model: {model_adi} (Deneme {deneme}/3)")
            response = client.models.generate_content(
                model=model_adi,
                contents=sistem_mesaji + "\n\nKullanıcı talebi:\n" + tasarim_talebi,
                config=types.GenerateContentConfig(
                    temperature=0.5,
                    max_output_tokens=16000,
                ),
            )
            break
        except ServerError as e:
            bekleme = deneme * 3
            print(f"503 yoğunluk hatası ({model_adi}): {bekleme} sn beklenip tekrar denenecek...")
            time.sleep(bekleme)
    if response is not None:
        break

if response is None:
    raise RuntimeError("Tüm denemelere rağmen API şu an yoğun. Birkaç dakika sonra tekrar dene.")

ham_yanit = response.text
print("API yanıtı alındı. Uzunluk:", len(ham_yanit))


def parse_and_save_html(raw_text: str) -> None:
    bolumler = [
        ("index.html", "===INDEX.HTML===", ["===FORGOT_PASSWORD.HTML===", "===SIGNUP.HTML==="]),
        ("forgot_password.html", "===FORGOT_PASSWORD.HTML===", ["===SIGNUP.HTML===", "===INDEX.HTML==="]),
        ("signup.html", "===SIGNUP.HTML===", ["===INDEX.HTML===", "===FORGOT_PASSWORD.HTML==="]),
    ]

    for dosya_adi, baslangic_etiketi, olasi_bitis_etiketleri in bolumler:
        start_idx = raw_text.find(baslangic_etiketi)
        if start_idx == -1:
            print(f"Uyarı: '{baslangic_etiketi}' etiketi yanıtta bulunamadı ({dosya_adi} atlandı).")
            continue

        icerik_baslangic = start_idx + len(baslangic_etiketi)

        end_idx = len(raw_text)
        for bitis_etiketi in olasi_bitis_etiketleri:
            found_idx = raw_text.find(bitis_etiketi, icerik_baslangic)
            if found_idx != -1 and found_idx < end_idx:
                end_idx = found_idx

        html_kodu = raw_text[icerik_baslangic:end_idx].strip()
        html_kodu = re.sub(r"^```(?:html)?\s*\n?", "", html_kodu, flags=re.IGNORECASE)
        html_kodu = re.sub(r"\n?```\s*$", "", html_kodu).strip()

        with open(dosya_adi, "w", encoding="utf-8") as dosya:
            dosya.write(html_kodu)

        print(f"Kaydedildi: {dosya_adi} ({len(html_kodu)} karakter)")


parse_and_save_html(ham_yanit)