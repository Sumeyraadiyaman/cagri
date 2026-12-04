"""
Gözlemci ajan (v1, kural tabanlı)

Görevi: Baz istasyonu trafiğini izler, susan istasyonları ve neden sustuklarını bulur.
Girdi:  data/trafik.csv
Çıktı:  data/gozlemci_cikti.csv  (istasyon_id, susma_dakika, neden, guven)

Not: Bu ajan senaryo_etiketleri.csv dosyasını OKUMAZ (o dosya sadece ölçüm için).
"""
import pandas as pd

ESIK = 0.1           # Trafik normalin %10'unun altına düşerse "sustu" sayılır
KAC_DAKIKA = 5       # ...ve bu en az 5 dakika sürerse
NORMAL_DAKIKA = 30   # İlk 30 dakika "normal gün" kabul edilir (taban trafik buradan hesaplanır)


def susma_dakikasi_bul(oran):
    """Oranın ESIK altına düşüp KAC_DAKIKA boyunca orada kaldığı ilk dakikayı döndürür."""
    altinda = (oran < ESIK).astype(int)
    # Art arda kaç dakikadır eşiğin altında? (geriye doğru KAC_DAKIKA'lık pencere)
    pencere = altinda.rolling(KAC_DAKIKA).sum()
    adaylar = pencere[pencere == KAC_DAKIKA].index
    if len(adaylar) == 0:
        return None
    return adaylar[0] - KAC_DAKIKA + 1   # Pencerenin başladığı dakika


def neden_bul(oran, susma_dk):
    """Susmadan önceki 30 dakikaya bakarak nedeni tahmin eder."""
    once = oran.loc[max(0, susma_dk - 30):susma_dk - 1]
    if once.max() > 3:
        return "asiri_yuk"   # Önce trafik patlamış (normalin 3 katından fazla)
    # Susmadan hemen önceki 3 dakika hâlâ normale yakınsa: bir anda düşmüş
    son3 = oran.loc[max(0, susma_dk - 3):susma_dk - 1]
    if len(son3) > 0 and son3.mean() > 0.6:
        return "hasar"
    return "elektrik"        # Yavaş yavaş azalmış


def gozlemle(trafik):
    tablo = trafik.pivot(index="dakika", columns="istasyon_id", values="trafik")
    taban = tablo.loc[:NORMAL_DAKIKA - 1].median()
    sonuclar = []
    for ist_id in tablo.columns:
        oran = tablo[ist_id] / taban[ist_id]
        dk = susma_dakikasi_bul(oran)
        if dk is None:
            continue   # Bu istasyon susmamış
        sonuclar.append({
            "istasyon_id": ist_id,
            "susma_dakika": int(dk),
            "neden": neden_bul(oran, dk),
            "guven": 0.5,   # v1'de sabit; v2'de makine öğrenmesi modeli hesaplayacak
        })
    return pd.DataFrame(sonuclar, columns=["istasyon_id", "susma_dakika", "neden", "guven"])


if __name__ == "__main__":
    trafik = pd.read_csv("data/trafik.csv")
    cikti = gozlemle(trafik)
    cikti.to_csv("data/gozlemci_cikti.csv", index=False)
    print(f"Susan istasyon sayısı: {len(cikti)}")
    print(cikti.to_string(index=False))