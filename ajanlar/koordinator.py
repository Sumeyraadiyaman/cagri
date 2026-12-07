"""
Koordinatör ajan

Görevi: Susan istasyonların komşularına bakarak "yaşam izi" arar.
        Komşusunda trafik artışı olmayan bölgeleri "tamamen sessiz" (öncelikli kurtarma alanı) işaretler
        ve tüm bölgeleri kurtarma önceliğine göre sıralar.
Yöntem: Depremden sonra tüm istasyonlarda trafik artar (herkes yakınını arar). Bu genel artış,
        hiçbir çöken istasyona komşu olmayan "kontrol" istasyonlarından ölçülür ve komşulardaki
        artıştan çıkarılır. Geriye kalan fazlalık yaşam izidir.
Girdi:  data/istasyonlar.csv, data/trafik.csv, data/gozlemci_cikti.csv
Çıktı:  data/koordinator_cikti.csv
        (istasyon_id, mahalle, durum, komsu_artis, oncelik, gerekce)
"""
import math
import pandas as pd

KOMSU_KM = 1.5        # Bu mesafenin içindeki istasyonlar komşu sayılır
NORMAL_DAKIKA = 30    # İlk 30 dakika "normal gün" (Gözlemci ile aynı)
PENCERE = 15          # Susmadan sonraki kaç dakikaya bakılacak
ESIK_PAY = 0.10       # Yaşam izi payı bunun altındaysa bölge "tamamen sessiz"
NEDEN_AGIRLIK = {"hasar": 3, "elektrik": 2, "asiri_yuk": 1}   # Kurtarma açısından önem
SESSIZ_CARPAN = 2     # Tamamen sessiz bölgelerin puanı bu kadar artar
CIKTI = "data/koordinator_cikti.csv"


def mesafe_km(lat1, lon1, lat2, lon2):
    """İki koordinat arasındaki kuş uçuşu mesafe (km)."""
    R = 6371  # Dünya'nın yarıçapı (km)
    dlat = math.radians(lat2 - lat1)
    dlon = math.radians(lon2 - lon1)
    a = (math.sin(dlat / 2) ** 2
         + math.cos(math.radians(lat1)) * math.cos(math.radians(lat2)) * math.sin(dlon / 2) ** 2)
    return 2 * R * math.asin(math.sqrt(a))


def komsulari_bul(istasyon_id, istasyonlar, susan_idler):
    """Verilen istasyonun KOMSU_KM içindeki, AYAKTA KALAN komşularının id listesini döndürür."""
    merkez = istasyonlar[istasyonlar["istasyon_id"] == istasyon_id].iloc[0]
    komsular = []
    for _, diger in istasyonlar.iterrows():
        # 1) Kendisiyse atla
        if diger["istasyon_id"] == istasyon_id:
            continue
        # 2) Diğeri de susmuşsa atla (susan istasyon kimseye hizmet veremez)
        if diger["istasyon_id"] in susan_idler:
            continue
        # 3) Mesafeyi hesapla, KOMSU_KM'den küçükse listeye ekle
        uzaklik = mesafe_km(merkez["lat"], merkez["lon"], diger["lat"], diger["lon"])
        if uzaklik < KOMSU_KM:
            komsular.append(diger["istasyon_id"])
    return komsular


def genel_artis_orani(susma_dk, kontrol, tablo):
    """Kontrol istasyonlarının trafiği, susmadan sonraki pencerede normalin kaç katı? (örn. 2.4)"""
    normal = tablo.loc[0:NORMAL_DAKIKA - 1, kontrol].mean()
    sonra = tablo.loc[susma_dk + 1:susma_dk + PENCERE, kontrol].mean()
    return (sonra / normal).mean()


def yasam_izi_payi(susan_id, susma_dk, komsular, tablo, genel_oran):
    """Çöken istasyonun trafiğinin ne kadarının komşulara geçtiğini döndürür (0.4 = %40).
    Genel deprem artışı çıkarılmış haliyle."""
    if len(komsular) == 0:
        return 0.0
    normal = tablo.loc[0:NORMAL_DAKIKA - 1]
    sonra = tablo.loc[susma_dk + 1:susma_dk + PENCERE]

    komsu_beklenen = normal[komsular].mean().sum() * genel_oran   # Yaşam izi olmasaydı
    komsu_gercek = sonra[komsular].mean().sum()                    # Gerçekte olan
    susanin_beklenen = normal[susan_id].mean() * genel_oran        # Ayakta kalsaydı taşıyacağı

    fazlalik = komsu_gercek - komsu_beklenen
    return fazlalik / susanin_beklenen


def sayi_yaz(n):
    """1560 -> '1.560' (Türkçe binlik ayracı)."""
    return f"{n:,}".replace(",", ".")


def gerekce_yaz(durum, pay, neden, komsu_sayisi, nufus):
    """Operasyon ekibinin okuyacağı "neden bu bölge?" açıklaması."""
    if durum == "tamamen_sessiz":
        if komsu_sayisi == 0:
            iz = "1,5 km içinde ayakta komşu istasyon yok, bölgeden hiçbir yaşam izi alınamıyor."
        else:
            iz = f"Komşu istasyonlarda anlamlı trafik artışı yok (%{pay * 100:.0f}), bölge sessiz."
    else:
        iz = (f"Çöken istasyonun trafiğinin %{pay * 100:.0f}'i komşulara geçti: "
              f"bölgede insanlar iletişim kurmaya çalışıyor.")
    return f"{iz} Susma nedeni: {neden}. Etkilenen tahmini nüfus: {sayi_yaz(nufus)} kişi."


def main():
    istasyonlar = pd.read_csv("data/istasyonlar.csv")
    trafik = pd.read_csv("data/trafik.csv")
    susanlar = pd.read_csv("data/gozlemci_cikti.csv")

    # Trafiği tabloya çevir: her satır bir dakika, her sütun bir istasyon
    tablo = trafik.pivot(index="dakika", columns="istasyon_id", values="trafik")

    # Her mahallede kaç istasyon var? (Bir istasyonun kapsadığı nüfusu tahmin etmek için)
    mahalle_istasyon_sayisi = istasyonlar.groupby("mahalle").size()

    # 1) Her susan istasyonun komşularını bul
    susan_idler = list(susanlar["istasyon_id"])
    komsu_listeleri = {}
    for sid in susan_idler:
        komsu_listeleri[sid] = komsulari_bul(sid, istasyonlar, susan_idler)

    # 2) Kontrol grubu: ayakta olan ve hiçbir susan istasyona komşu olmayanlar
    tum_komsular = set()
    for komsular in komsu_listeleri.values():
        tum_komsular.update(komsular)
    kontrol = [i for i in istasyonlar["istasyon_id"]
               if i not in susan_idler and i not in tum_komsular]

    # 3) Her susan istasyon için yaşam izi, durum, puan ve gerekçe
    sonuclar = []
    for _, satir in susanlar.iterrows():
        sid = satir["istasyon_id"]
        bilgi = istasyonlar[istasyonlar["istasyon_id"] == sid].iloc[0]
        komsular = komsu_listeleri[sid]

        oran = genel_artis_orani(satir["susma_dakika"], kontrol, tablo)
        pay = yasam_izi_payi(sid, satir["susma_dakika"], komsular, tablo, oran)
        durum = "tamamen_sessiz" if pay < ESIK_PAY else "yasam_izi_var"

        nufus = round(bilgi["nufus"] / mahalle_istasyon_sayisi[bilgi["mahalle"]])
        puan = nufus * NEDEN_AGIRLIK[satir["neden"]]
        if durum == "tamamen_sessiz":
            puan *= SESSIZ_CARPAN

        sonuclar.append({
            "istasyon_id": sid,
            "mahalle": bilgi["mahalle"],
            "durum": durum,
            "komsu_artis": round(pay, 2),
            "puan": puan,
            "gerekce": gerekce_yaz(durum, pay, satir["neden"], len(komsular), nufus),
        })

    # 4) Puana göre sırala, öncelik numarası ver (1 = en acil), kaydet
    cikti = pd.DataFrame(sonuclar).sort_values("puan", ascending=False)
    cikti["oncelik"] = range(1, len(cikti) + 1)
    cikti = cikti[["istasyon_id", "mahalle", "durum", "komsu_artis", "oncelik", "gerekce"]]
    cikti.to_csv(CIKTI, index=False, encoding="utf-8")

    print(f"Kontrol istasyonları: {kontrol}")
    print(f"Tamamen sessiz bölge sayısı: {(cikti['durum'] == 'tamamen_sessiz').sum()}")
    print(cikti[["oncelik", "istasyon_id", "mahalle", "durum", "komsu_artis"]].to_string(index=False))
    print(f"\nEn acil bölge: {cikti.iloc[0]['gerekce']}")
    print(f"Kaydedildi: {CIKTI}")


if __name__ == "__main__":
    main()