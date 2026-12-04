import numpy as np
import pandas as pd

# ---------------- Ayarlar ----------------
SURE_DAKIKA = 600        # Senaryo süresi: 10 saat (en uzun batarya 8 saat sığsın diye)
DEPREM_DAKIKA = 60       # Deprem senaryonun 60. dakikasında oluyor
KOMSU_KM = 1.5           # Bu mesafedeki istasyonlar "komşu" sayılır (yaşam izi için)
# Çöken istasyon sayıları (36 istasyonun ~%28'i, 2023'teki ~%27'ye yakın)
ADET = {"hasar": 4, "elektrik": 4, "asiri_yuk": 2}
# En az bir "tamamen sessiz bölge" olsun diye: şehirden uzak, komşusu olmayan bu mahalle hasar görür
SESSIZ_MAHALLE = "Toygarlı"
np.random.seed(7)        # Her çalıştırmada aynı senaryo

ist = pd.read_csv("data/istasyonlar.csv")
dakikalar = np.arange(SURE_DAKIKA)


def mesafe_km(lat1, lon1, lat2, lon2):
    """Kısa mesafeler için yaklaşık km (Antakya enleminde 1° boylam ≈ 89.6 km)."""
    return np.sqrt(((lat1 - lat2) * 111) ** 2 + ((lon1 - lon2) * 89.6) ** 2)


# ---------------- 1) Hangi istasyon hangi gruba giriyor? ----------------
ist["neden"] = "ayakta"
sessiz = ist.index[ist["mahalle"] == SESSIZ_MAHALLE]
ist.loc[sessiz, "neden"] = "hasar"
ADET["hasar"] -= len(sessiz)
karisik = np.random.permutation(ist.index.difference(sessiz))
bas = 0
for neden, adet in ADET.items():
    ist.loc[karisik[bas:bas + adet], "neden"] = neden
    bas += adet

# ---------------- 2) Her istasyonun trafiğini üret ----------------
taban = (ist["nufus"] / 50).to_numpy()   # Normal trafik nüfusla orantılı
trafik = np.zeros((len(ist), SURE_DAKIKA))
susma = {}                               # istasyon_id -> sıfıra düştüğü dakika

for i, s in ist.iterrows():
    t = np.full(SURE_DAKIKA, taban[i], dtype=float)
    sonra = dakikalar >= DEPREM_DAKIKA
    gecen = dakikalar - DEPREM_DAKIKA     # Depremden bu yana geçen dakika

    if s["neden"] == "hasar":
        # İmza: trafik bir anda sıfıra düşer
        dk = DEPREM_DAKIKA + np.random.randint(0, 3)
        t[dakikalar >= dk] = 0
        susma[s["istasyon_id"]] = dk

    elif s["neden"] == "elektrik":
        # İmza: önce arama patlaması, sonra batarya azaldıkça kademeli düşüş, en sonda sıfır
        bitis = DEPREM_DAKIKA + int(s["batarya_saat"] * 60)
        sonme_baslangic = bitis - 45  # Son 45 dakikada sinyal zayıflar
        t[sonra] *= 1 + 1.0 * np.exp(-gecen[sonra] / 60)
        azalma = (dakikalar >= sonme_baslangic) & (dakikalar < bitis)
        t[azalma] *= (bitis - dakikalar[azalma]) / 45
        t[dakikalar >= bitis] = 0
        susma[s["istasyon_id"]] = min(bitis, SURE_DAKIKA)

    elif s["neden"] == "asiri_yuk":
        # İmza: trafik önce 4 katına patlar, sonra istasyon tıkanır ve %5'e düşer
        tepe = DEPREM_DAKIKA + 10
        artis = (dakikalar >= DEPREM_DAKIKA) & (dakikalar < tepe)
        t[artis] *= 1 + 3 * (dakikalar[artis] - DEPREM_DAKIKA) / 10
        tikanma = (dakikalar >= tepe) & (dakikalar < tepe + 20)
        t[tikanma] *= 4 - 3.95 * (dakikalar[tikanma] - tepe) / 20
        t[dakikalar >= tepe + 20] *= 0.05
        susma[s["istasyon_id"]] = tepe + 20

    else:
        # Ayakta kalan: deprem sonrası arama artışı, yavaşça azalıp normalin %30 üstünde kalır
        t[sonra] *= 1.3 + 0.9 * np.exp(-gecen[sonra] / 90)

    trafik[i] = t

# ---------------- 3) Yaşam izi: çöken istasyonun yükü komşulara biner ----------------
for i, s in ist[ist["neden"] != "ayakta"].iterrows():
    dk = susma[s["istasyon_id"]]
    komsular = ist[(ist["neden"] == "ayakta") &
                   (mesafe_km(s["lat"], s["lon"], ist["lat"], ist["lon"]) <= KOMSU_KM)]
    if len(komsular) == 0:
        continue  # Komşu yok: bu bölge tamamen sessiz kalır
    ek = 0.4 * taban[i] / len(komsular)   # Çöken istasyon trafiğinin %40'ı komşulara dağılır
    for j in komsular.index:
        trafik[j, dakikalar >= dk] += ek

# ---------------- 4) Gürültü ekle ve kaydet ----------------
trafik = trafik * np.random.normal(1, 0.05, trafik.shape)   # %5 rastgele dalgalanma
trafik = np.clip(np.round(trafik), 0, None).astype(int)

kayitlar = pd.DataFrame({
    "dakika": np.tile(dakikalar, len(ist)),
    "istasyon_id": np.repeat(ist["istasyon_id"].to_numpy(), SURE_DAKIKA),
    "trafik": trafik.ravel(),
})
kayitlar.to_csv("data/trafik.csv", index=False)

# Senaryonun "doğru cevapları": Gözlemci ajanın başarısını ölçmek için
etiket = ist[["istasyon_id", "neden"]].copy()
etiket["susma_dakika"] = etiket["istasyon_id"].map(susma).astype("Int64")
etiket.to_csv("data/senaryo_etiketleri.csv", index=False)

print("trafik.csv satır sayısı:", len(kayitlar))
print(etiket[etiket["neden"] != "ayakta"].to_string(index=False))