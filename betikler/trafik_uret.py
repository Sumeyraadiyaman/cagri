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
ANA_SEED = 7             # Demo senaryosu her çalıştırmada aynı olsun


def mesafe_km(lat1, lon1, lat2, lon2):
    """Kısa mesafeler için yaklaşık km (Antakya enleminde 1° boylam ≈ 89.6 km)."""
    return np.sqrt(((lat1 - lat2) * 111) ** 2 + ((lon1 - lon2) * 89.6) ** 2)


def senaryo_uret(ist, seed, cesitli=False):
    """
    Bir deprem senaryosu üretir. (trafik tablosu, etiket tablosu) döndürür.
    cesitli=False: demo senaryosu (sabit imzalar, %5 gürültü).
    cesitli=True : model eğitimi için; imzaların şekli, gürültü ve çöken sayısı her seferinde biraz değişir.
    """
    rng = np.random.RandomState(seed)
    ist = ist.copy()
    dakikalar = np.arange(SURE_DAKIKA)

    # Çeşitlilik ayarları (demo senaryosunda sabit değerler kullanılır)
    if cesitli:
        cr = np.random.RandomState(seed + 10_000)
        adet = {"hasar": cr.randint(2, 7), "elektrik": cr.randint(2, 7), "asiri_yuk": cr.randint(1, 4)}
        gurultu = cr.uniform(0.05, 0.25)
        patlama_kat = cr.uniform(1.8, 4.5)      # Aşırı yükte trafik kaç katına çıkıyor
        sonme_dk = None                          # Eğitimde istasyon başına ayrıca seçilir
        sessiz_mahalle = None
    else:
        cr = None
        adet = dict(ADET)
        gurultu = 0.05
        patlama_kat = 4.0
        sonme_dk = 45
        sessiz_mahalle = SESSIZ_MAHALLE

    # ---------------- 1) Hangi istasyon hangi gruba giriyor? ----------------
    ist["neden"] = "ayakta"
    sessiz = ist.index[ist["mahalle"] == sessiz_mahalle]
    ist.loc[sessiz, "neden"] = "hasar"
    adet["hasar"] -= len(sessiz)
    karisik = rng.permutation(ist.index.difference(sessiz))
    bas = 0
    for neden, n in adet.items():
        ist.loc[karisik[bas:bas + n], "neden"] = neden
        bas += n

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
            dk = DEPREM_DAKIKA + rng.randint(0, 3)
            if cesitli:
                if cr.rand() < 0.3:                  # %30: artçı depremde hasar (daha geç)
                    dk = DEPREM_DAKIKA + cr.randint(30, 400)
                    t[sonra] *= 1.3 + 0.9 * np.exp(-gecen[sonra] / 90)
                cokus = cr.randint(1, 6)             # 1-5 dakikada çöker
                gecis = (dakikalar >= dk - cokus) & (dakikalar < dk)
                t[gecis] *= (dk - dakikalar[gecis]) / cokus
            t[dakikalar >= dk] = 0
            susma[s["istasyon_id"]] = dk

        elif s["neden"] == "elektrik":
            # İmza: önce arama patlaması, sonra batarya azaldıkça kademeli düşüş, en sonda sıfır
            batarya = cr.uniform(0.7, 8) if cesitli else s["batarya_saat"]   # Eğitimde bazı bataryalar zayıf
            sonme = cr.randint(5, 70) if cesitli else sonme_dk                  # Bazen çok hızlı söner
            bitis = DEPREM_DAKIKA + int(batarya * 60)
            sonme_dk_bu = sonme
            sonme_baslangic = bitis - sonme_dk_bu
            t[sonra] *= 1 + 1.0 * np.exp(-gecen[sonra] / 60)
            azalma = (dakikalar >= sonme_baslangic) & (dakikalar < bitis)
            t[azalma] *= (bitis - dakikalar[azalma]) / sonme_dk_bu
            t[dakikalar >= bitis] = 0
            susma[s["istasyon_id"]] = min(bitis, SURE_DAKIKA)

        elif s["neden"] == "asiri_yuk":
            # İmza: trafik önce patlar, sonra istasyon tıkanır ve %5'e düşer
            yuk_bas = DEPREM_DAKIKA + (cr.randint(0, 60) if cesitli else 0)   # Yük ne zaman binmeye başlıyor
            yukselis = cr.randint(5, 20) if cesitli else 10
            tikanma_sure = cr.randint(5, 40) if cesitli else 20
            kalan = cr.uniform(0.0, 0.08) if cesitli else 0.05                 # Tıkandıktan sonra kalan trafik
            tepe = yuk_bas + yukselis
            artis = (dakikalar >= yuk_bas) & (dakikalar < tepe)
            t[artis] *= 1 + (patlama_kat - 1) * (dakikalar[artis] - yuk_bas) / yukselis
            tikanma = (dakikalar >= tepe) & (dakikalar < tepe + tikanma_sure)
            t[tikanma] *= patlama_kat - (patlama_kat - kalan) * (dakikalar[tikanma] - tepe) / tikanma_sure
            t[dakikalar >= tepe + tikanma_sure] *= kalan
            susma[s["istasyon_id"]] = tepe + tikanma_sure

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

    # ---------------- 4) Gürültü ekle ----------------
    trafik = trafik * rng.normal(1, gurultu, trafik.shape)
    trafik = np.clip(np.round(trafik), 0, None).astype(int)

    kayitlar = pd.DataFrame({
        "dakika": np.tile(dakikalar, len(ist)),
        "istasyon_id": np.repeat(ist["istasyon_id"].to_numpy(), SURE_DAKIKA),
        "trafik": trafik.ravel(),
    })
    etiket = ist[["istasyon_id", "neden"]].copy()
    etiket["susma_dakika"] = etiket["istasyon_id"].map(susma).astype("Int64")
    return kayitlar, etiket


if __name__ == "__main__":
    istasyonlar = pd.read_csv("data/istasyonlar.csv")
    kayitlar, etiket = senaryo_uret(istasyonlar, ANA_SEED)
    kayitlar.to_csv("data/trafik.csv", index=False)
    # Senaryonun "doğru cevapları": Gözlemci ajanın başarısını ölçmek için
    etiket.to_csv("data/senaryo_etiketleri.csv", index=False)

    print("trafik.csv satır sayısı:", len(kayitlar))
    print(etiket[etiket["neden"] != "ayakta"].to_string(index=False))
