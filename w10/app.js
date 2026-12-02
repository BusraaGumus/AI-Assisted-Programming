/* ==========================================================================
   Fleur de Soie · Ortak Sepet & Durum Motoru (app.js)
   Tüm sayfalarda yüklenir. Sepet localStorage'da 'eticaret_sepet' anahtarı
   altında [{ id, ad, fiyat, gorsel, adet, stok }] dizisi olarak tutulur.
   ========================================================================== */

const SEPET_ANAHTARI = "eticaret_sepet";
const KUPON_ANAHTARI = "eticaret_kupon";
const ESKI_SEPET_ANAHTARI = "fleur_de_soie_sepet"; // 1. adımdaki anahtar

const KUPONLAR = {
  OGRENCI20: { tur: "yuzde", deger: 20, aciklama: "Öğrenci indirimi (%20)" },
  HOSGELDIN100: { tur: "sabit", deger: 100, aciklama: "Hoş geldin indirimi (100 TL)" },
};

const UCRETSIZ_KARGO_SINIRI = 1500;
const KARGO_UCRETI = 75;
const KDV_ORANI = 0.2;

/* ---------- localStorage okuma / yazma ---------- */

function sepetiGetir() {
  try {
    const veri = JSON.parse(localStorage.getItem(SEPET_ANAHTARI));
    return Array.isArray(veri) ? veri : [];
  } catch {
    return [];
  }
}

function sepetiKaydet(sepet) {
  localStorage.setItem(SEPET_ANAHTARI, JSON.stringify(sepet));
  sepetRozetiniGuncelle();
  document.dispatchEvent(new CustomEvent("sepet:guncellendi", { detail: sepet }));
}

// 1. adımda farklı anahtarla kaydedilmiş sepeti bir kereye mahsus taşır.
function eskiSepetiTasi() {
  const eski = localStorage.getItem(ESKI_SEPET_ANAHTARI);
  if (eski === null) return;
  try {
    if (localStorage.getItem(SEPET_ANAHTARI) === null) {
      const liste = JSON.parse(eski) || [];
      const tasinan = liste.map((u) => ({
        id: u.id,
        ad: u.ad,
        fiyat: u.fiyat,
        gorsel: u.gorsel || "",
        adet: u.adet,
        stok: u.stok ?? u.adet,
      }));
      localStorage.setItem(SEPET_ANAHTARI, JSON.stringify(tasinan));
    }
  } catch {
    /* bozuk eski veri yok sayılır */
  }
  localStorage.removeItem(ESKI_SEPET_ANAHTARI);
}

/* ---------- Sepet fonksiyonları ---------- */

// Ürün sepette varsa adedini artırır; stok sınırını asla aşmaz.
function sepeteEkle(urun, adet = 1) {
  if (!urun || adet < 1) return false;

  const sepet = sepetiGetir();
  const mevcut = sepet.find((item) => item.id === urun.id);
  const sepettekiAdet = mevcut ? mevcut.adet : 0;
  const eklenebilir = urun.stok - sepettekiAdet;

  if (eklenebilir <= 0) {
    toastGoster("Stok sınırına ulaşıldı", `Sepetinizde bu eserden en fazla ${urun.stok} adet olabilir.`, "uyari");
    return false;
  }

  const eklenecek = Math.min(adet, eklenebilir);

  if (mevcut) {
    mevcut.adet += eklenecek;
    mevcut.stok = urun.stok;
  } else {
    sepet.push({
      id: urun.id,
      ad: urun.ad,
      fiyat: urun.fiyat,
      gorsel: urun.gorsel,
      adet: eklenecek,
      stok: urun.stok,
    });
  }

  sepetiKaydet(sepet);

  const not =
    eklenecek < adet
      ? `${urun.ad} · stok nedeniyle ${eklenecek} adet eklendi`
      : `${urun.ad} · ${eklenecek} adet`;
  toastGoster("Ürün sepete eklendi!", not);
  return true;
}

// delta: +1 / -1. Adet 1 ile stok arasında tutulur.
function adetDegistir(id, delta) {
  const sepet = sepetiGetir();
  const item = sepet.find((i) => i.id === id);
  if (!item) return;

  const yeniAdet = item.adet + delta;
  if (yeniAdet < 1) return;
  if (yeniAdet > item.stok) {
    toastGoster("Stok sınırına ulaşıldı", `${item.ad} için en fazla ${item.stok} adet seçilebilir.`, "uyari");
    return;
  }

  item.adet = yeniAdet;
  sepetiKaydet(sepet);
}

function urunuSil(id) {
  sepetiKaydet(sepetiGetir().filter((i) => i.id !== id));
}

function sepetiTemizle() {
  sepetiKaydet([]);
  kuponuKaldir();
}

/* ---------- Kupon ve tutar hesapları ---------- */

function kuponuGetir() {
  const kod = localStorage.getItem(KUPON_ANAHTARI);
  return kod && KUPONLAR[kod] ? kod : null;
}

// Geçerliyse kaydeder ve true döner.
function kuponUygula(kod) {
  // "ogrenci20", "hoşgeldin100" gibi yazımları da kabul et (Türkçe harfleri sadeleştir).
  const harfler = { İ: "I", Ş: "S", Ğ: "G", Ü: "U", Ö: "O", Ç: "C" };
  const temiz = String(kod || "")
    .trim()
    .toLocaleUpperCase("tr")
    .replace(/[İŞĞÜÖÇ]/g, (h) => harfler[h]);
  if (!KUPONLAR[temiz]) return false;
  localStorage.setItem(KUPON_ANAHTARI, temiz);
  document.dispatchEvent(new CustomEvent("sepet:guncellendi", { detail: sepetiGetir() }));
  return true;
}

function kuponuKaldir() {
  localStorage.removeItem(KUPON_ANAHTARI);
}

function sepetOzetiHesapla(sepet = sepetiGetir(), kuponKodu = kuponuGetir()) {
  const araToplam = sepet.reduce((t, i) => t + i.fiyat * i.adet, 0);
  const kupon = kuponKodu ? KUPONLAR[kuponKodu] : null;

  let indirim = 0;
  if (kupon && araToplam > 0) {
    indirim = kupon.tur === "yuzde" ? araToplam * (kupon.deger / 100) : Math.min(kupon.deger, araToplam);
  }

  const indirimliTutar = araToplam - indirim;
  const kargo = araToplam === 0 || indirimliTutar >= UCRETSIZ_KARGO_SINIRI ? 0 : KARGO_UCRETI;
  const kdv = indirimliTutar * KDV_ORANI;
  const genelToplam = indirimliTutar + kargo + kdv;
  const adet = sepet.reduce((t, i) => t + i.adet, 0);

  return {
    adet,
    araToplam,
    kuponKodu: kupon ? kuponKodu : null,
    kuponAciklama: kupon ? kupon.aciklama : "",
    indirim,
    kargo,
    kdv,
    genelToplam,
    ucretsizKargoIcinKalan: Math.max(0, UCRETSIZ_KARGO_SINIRI - indirimliTutar),
  };
}

function paraBicimle(tutar) {
  const kesirli = Math.round(tutar * 100) % 100 !== 0;
  const basamak = kesirli ? 2 : 0;
  return `${tutar.toLocaleString("tr-TR", { minimumFractionDigits: basamak, maximumFractionDigits: basamak })} TL`;
}

/* ---------- Global rozet ve toast bildirimi ---------- */

function sepetRozetiniGuncelle() {
  const rozet = document.getElementById("sepet-sayac");
  if (!rozet) return;
  const toplam = sepetiGetir().reduce((t, i) => t + i.adet, 0);
  rozet.textContent = toplam;
  rozet.setAttribute("aria-label", `Sepette ${toplam} ürün`);
}

function toastGoster(baslik, metin = "", tur = "basari") {
  let yigin = document.getElementById("toast-yigini");
  if (!yigin) {
    yigin = document.createElement("div");
    yigin.id = "toast-yigini";
    yigin.className = "toast-stack";
    yigin.setAttribute("role", "status");
    yigin.setAttribute("aria-live", "polite");
    document.body.appendChild(yigin);
  }

  const toast = document.createElement("div");
  toast.className = `toast toast-${tur}`;
  const baslikEl = document.createElement("strong");
  baslikEl.textContent = baslik;
  toast.appendChild(baslikEl);
  if (metin) {
    const metinEl = document.createElement("span");
    metinEl.textContent = metin;
    toast.appendChild(metinEl);
  }
  yigin.appendChild(toast);

  // 3 saniye görünür kalır, ardından kaybolur.
  setTimeout(() => {
    toast.classList.add("toast-cikis");
    toast.addEventListener("animationend", () => toast.remove(), { once: true });
    setTimeout(() => toast.remove(), 600);
  }, 3000);
}

/* ---------- Başlangıç ---------- */

eskiSepetiTasi();

if (document.readyState === "loading") {
  document.addEventListener("DOMContentLoaded", sepetRozetiniGuncelle);
} else {
  sepetRozetiniGuncelle();
}

// Başka bir sekmede sepet değişirse rozeti eşitle.
window.addEventListener("storage", (e) => {
  if (e.key === SEPET_ANAHTARI || e.key === KUPON_ANAHTARI) {
    sepetRozetiniGuncelle();
    document.dispatchEvent(new CustomEvent("sepet:guncellendi", { detail: sepetiGetir() }));
  }
});
