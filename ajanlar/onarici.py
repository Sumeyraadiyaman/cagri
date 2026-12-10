"""
Onarıcı ajan (v2)

Görevi: Susan istasyonlara öncelik puanı verir, sınırlı kaynakları (seyyar baz istasyonu,
jeneratör) nedene uygun türde ve en yüksek puanlı istasyonlara dağıtır, her kararın gerekçesini yazar.
Girdi:  data/istasyonlar.csv, data/gozlemci_cikti.csv
Çıktı:  data/onarici_cikti.csv  (kaynak, hedef_istasyon_id, puan, gerekce)

Puan = nüfus x neden katsayısı x güven
Neden -> kaynak türü:
    hasar     -> seyyar baz istasyonu (istasyon kullanılamaz durumda)
    elektrik  -> jeneratör (istasyon sağlam, sadece güç yok)
    asiri_yuk -> kaynak gönderilmez, kapasite önceliklendirilir (önce acil arama ve SMS)
Güveni 0.6'nın altındaki kararların gerekçesine "[KONTROL GEREKLİ]" eklenir (insan kontrolü).

Kullanım:
    python ajanlar/onarici.py          # Gerçek veriyle (data/)
    python ajanlar/onarici.py --sahte  # Test verisiyle (data/sahte/)
"""
import sys
import pandas as pd

KAYNAK_SAYISI = {"seyyar": 3, "jenerator": 5}
NEDEN_KATSAYISI = {"hasar": 1.0, "elektrik": 1.0, "asiri_yuk": 0.0}
KAYNAK_TURU = {"hasar": "seyyar", "elektrik": "jenerator"}   # asiri_yuk yok: kaynak gönderilmez
TUR_ACIKLAMASI = {
    "seyyar": "İstasyon hasarlı ve kullanılamaz durumda, seyyar baz istasyonu gerekiyor.",
    "jenerator": "İstasyon sağlam, sadece güç yok, jeneratör yeterli.",
}
GUVEN_ESIGI = 0.6   # Bunun altındaki kararlar insan kontrolüne işaretlenir
VERI_KLASORU = "data/sahte" if "--sahte" in sys.argv else "data"


def puanla(istasyonlar, gozlemci):
    """Susan istasyonlara nüfus bilgisini ekler, puan verir, büyükten küçüğe sıralar."""
    susanlar = gozlemci.merge(istasyonlar[["istasyon_id", "mahalle", "nufus"]], on="istasyon_id", how="left")
    katsayi = susanlar["neden"].map(NEDEN_KATSAYISI)
    susanlar["puan"] = susanlar["nufus"] * katsayi * susanlar["guven"]
    return susanlar.sort_values("puan", ascending=False, kind="stable").reset_index(drop=True)


def gerekce_yaz(ist, tur, sira, toplam):
    """Bir kararın nedenini insanın okuyabileceği bir cümleyle yazar."""
    metin = (f"{ist['mahalle']} mahallesi, {ist['susma_dakika']}. dakikada sustu "
             f"(neden: {ist['neden']}, güven: {ist['guven']}). {TUR_ACIKLAMASI[tur]} "
             f"Etkilenen nüfus: {ist['nufus']}. Puan: {ist['puan']:.0f}, "
             f"bu kaynak türünde öncelik sırası {sira}/{toplam}.")
    if ist["guven"] < GUVEN_ESIGI:
        metin = "[KONTROL GEREKLİ] " + metin
    return metin


def kaynak_dagit(susanlar):
    """Her kaynak türünü, o türe ihtiyacı olan istasyonlar arasında puan sırasıyla dağıtır."""
    kararlar = []
    bekleyenler = []
    for neden, tur in KAYNAK_TURU.items():
        adaylar = susanlar[susanlar["neden"] == neden]   # puanla() zaten sıraladı
        for i in range(len(adaylar)):
            ist = adaylar.iloc[i]
            if i < KAYNAK_SAYISI[tur]:
                kararlar.append({
                    "kaynak": f"{tur}_{i + 1}",
                    "hedef_istasyon_id": ist["istasyon_id"],
                    "puan": round(ist["puan"], 1),
                    "gerekce": gerekce_yaz(ist, tur, i + 1, len(adaylar)),
                })
            else:
                bekleyenler.append(ist["istasyon_id"])
    cikti = pd.DataFrame(kararlar, columns=["kaynak", "hedef_istasyon_id", "puan", "gerekce"])
    cikti = cikti.sort_values("puan", ascending=False, kind="stable").reset_index(drop=True)
    return cikti, bekleyenler


if __name__ == "__main__":
    print("Veri klasörü:", VERI_KLASORU)
    istasyonlar = pd.read_csv(f"{VERI_KLASORU}/istasyonlar.csv")
    gozlemci = pd.read_csv(f"{VERI_KLASORU}/gozlemci_cikti.csv")

    susanlar = puanla(istasyonlar, gozlemci)
    cikti, bekleyenler = kaynak_dagit(susanlar)
    cikti.to_csv(f"{VERI_KLASORU}/onarici_cikti.csv", index=False)

    toplam_kaynak = sum(KAYNAK_SAYISI.values())
    print(f"Susan istasyon: {len(susanlar)}, dağıtılan kaynak: {len(cikti)} / {toplam_kaynak}")
    print(cikti[["kaynak", "hedef_istasyon_id", "puan"]].to_string(index=False))
    if bekleyenler:
        print("Kaynak yetmediği için bekleyen:", ", ".join(bekleyenler))
    asiri_yuk = susanlar.loc[susanlar["neden"] == "asiri_yuk", "istasyon_id"]
    if len(asiri_yuk) > 0:
        print("Aşırı yük (kaynak gönderilmez, kapasite önceliklendirilir):", ", ".join(asiri_yuk))