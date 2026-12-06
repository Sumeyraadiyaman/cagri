"""
Onarıcı ajan (v1)

Görevi: Susan istasyonlara öncelik puanı verir, sınırlı kaynakları (seyyar baz istasyonu,
jeneratör) en yüksek puanlı istasyonlara dağıtır ve her kararın gerekçesini yazar.
Girdi:  data/istasyonlar.csv, data/gozlemci_cikti.csv
Çıktı:  data/onarici_cikti.csv  (kaynak, hedef_istasyon_id, puan, gerekce)

v1: puan = nüfus x hasar puanı. Kaynaklar türüne bakılmadan puan sırasına göre dağıtılır.
    Nedene göre kaynak türü seçimi (elektrik -> jeneratör, hasar -> seyyar) v2'de eklenecek.

Kullanım:
    python ajanlar/onarici.py          # Gerçek veriyle (data/)
    python ajanlar/onarici.py --sahte  # Test verisiyle (data/sahte/)
"""
import sys
import pandas as pd

SEYYAR_SAYISI = 3
JENERATOR_SAYISI = 5
VERI_KLASORU = "data/sahte" if "--sahte" in sys.argv else "data"


def hasar_puani(satir):
    """Şimdilik Gözlemci'nin güven skoru kullanılıyor. (Ekip kararına göre değişebilir.)"""
    return satir["guven"]


def kaynak_listesi():
    """['seyyar_1', 'seyyar_2', ..., 'jenerator_1', ...] listesini üretir."""
    seyyarlar = [f"seyyar_{i}" for i in range(1, SEYYAR_SAYISI + 1)]
    jeneratorler = [f"jenerator_{i}" for i in range(1, JENERATOR_SAYISI + 1)]
    return seyyarlar + jeneratorler


def puanla(istasyonlar, gozlemci):
    """Susan istasyonlara nüfus bilgisini ekler, puan verir, büyükten küçüğe sıralar."""
    susanlar = gozlemci.merge(istasyonlar[["istasyon_id", "mahalle", "nufus"]], on="istasyon_id", how="left")
    susanlar["puan"] = susanlar["nufus"] * susanlar.apply(hasar_puani, axis=1)
    return susanlar.sort_values("puan", ascending=False, kind="stable").reset_index(drop=True)


def gerekce_yaz(ist, sira, toplam):
    """Bir kararın nedenini insanın okuyabileceği bir cümleyle yazar."""
    return (f"{ist['mahalle']} mahallesi, {ist['susma_dakika']}. dakikada sustu "
            f"(neden: {ist['neden']}, güven: {ist['guven']}). "
            f"Etkilenen nüfus: {ist['nufus']}. Puan: {ist['puan']:.0f}, öncelik sırası {sira}/{toplam}.")


def kaynak_dagit(susanlar):
    """En yüksek puanlı istasyon ilk kaynağı alır, kaynaklar bitene kadar devam eder."""
    kaynaklar = kaynak_listesi()
    adet = min(len(kaynaklar), len(susanlar))
    kararlar = []
    for i in range(adet):
        ist = susanlar.iloc[i]
        kararlar.append({
            "kaynak": kaynaklar[i],
            "hedef_istasyon_id": ist["istasyon_id"],
            "puan": round(ist["puan"], 1),
            "gerekce": gerekce_yaz(ist, i + 1, len(susanlar)),
        })
    return pd.DataFrame(kararlar, columns=["kaynak", "hedef_istasyon_id", "puan", "gerekce"])


if __name__ == "__main__":
    print("Veri klasörü:", VERI_KLASORU)
    istasyonlar = pd.read_csv(f"{VERI_KLASORU}/istasyonlar.csv")
    gozlemci = pd.read_csv(f"{VERI_KLASORU}/gozlemci_cikti.csv")

    susanlar = puanla(istasyonlar, gozlemci)
    cikti = kaynak_dagit(susanlar)
    cikti.to_csv(f"{VERI_KLASORU}/onarici_cikti.csv", index=False)

    print(f"Susan istasyon: {len(susanlar)}, dağıtılan kaynak: {len(cikti)} / {len(kaynak_listesi())}")
    print(cikti[["kaynak", "hedef_istasyon_id", "puan"]].to_string(index=False))
    kaynaksiz = susanlar.iloc[len(cikti):]
    if len(kaynaksiz) > 0:
        print("Kaynak yetmediği için bekleyen:", ", ".join(kaynaksiz["istasyon_id"]))