"""
Onarıcı ölçümü (KPI)

Soru: Onarıcı'nın kararları, kaynakları rastgele dağıtmaya göre kaç kişiye daha
iletişimi geri getiriyor?

Ölçüt 1 - hizmete dönen nüfus: Bir kaynak, istasyonun GERÇEK susma nedenine uygunsa
(seyyar -> hasar, jeneratör -> elektrik) o istasyonun nüfusu hizmete döner.
Gerçek neden senaryonun cevap anahtarından alınır (sadece ölçüm için, ajanlar okumaz).
Ölçüt 2 - sessiz bölgeye kaynak: Koordinatör'ün "tamamen_sessiz" dediği bölgeye kaynak gitti mi?

Karşılaştırılanlar:
    Onarıcı ajan (sessiz bölge bonusuyla ve bonussuz)
    Rastgele (türü bilmeden): 3 seyyar + 5 jeneratör susan istasyonlara gelişigüzel
    Rastgele (türü bilerek): seyyarlar hasarlılara, jeneratörler elektriklilere, istasyon seçimi rastgele
    En iyi olası: kaynaklar gerçek nedene uygun en kalabalık istasyonlara gitseydi

Bölümler:
    1) Çöküş oranı (kalibrasyon kontrolü, KPI değil)
    2) Demo senaryosu: ajan ve rakipler (rastgele yöntemler 1000 tekrar)
    3) Önleyici jeneratörle korunan nüfus
    4) Demo senaryosu: sessiz bölge bonusu karşılaştırması (x1, x1.5, x2, x3)
    5) Görülmemiş 20 senaryo (seed 500-519): her senaryoda tüm akış baştan çalışır.
       Senaryo üretilir, Gözlemci nedenleri tahmin eder (hatalarıyla birlikte),
       Koordinatör sessiz bölgeleri bulur, Onarıcı ve rakipler karar verir.
Rastgele yöntemlerde sabit seed kullanılır, sonuçlar tekrarlanabilir.
"""
import os
import sys

import joblib
import numpy as np
import pandas as pd

# Proje klasörünü Python'un arama yoluna ekle, böylece ajanlar ve betikler içe aktarılabilir
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import ajanlar.onarici as onarici                    # noqa: E402
from ajanlar.gozlemci import gozlemle, MODEL_YOLU    # noqa: E402
from ajanlar.koordinator import koordine_et          # noqa: E402
from betikler.trafik_uret import senaryo_uret        # noqa: E402

TEKRAR = 1000                       # Demo senaryosunda rastgele yöntem tekrarı
TEKRAR_SENARYO = 200                # Görülmemiş senaryoların her birinde rastgele yöntem tekrarı
SENARYO_SEEDLERI = list(range(500, 520))
SEED = 42
BONUSLAR = [1.0, 1.5, 2.0, 3.0]
GERCEK_COKEN, GERCEK_TOPLAM = 2451, 8900   # 2023 depremi, m-TOD açıklaması (10 ilin toplamı)
COKUS_NEDENLERI = ["hasar", "elektrik", "asiri_yuk"]
UYGUN = {"seyyar": "hasar", "jenerator": "elektrik"}   # kaynak türü -> işe yaradığı gerçek neden


def donen_nufus(atamalar, gercek, nufus):
    """atamalar: [(kaynak_turu, istasyon_id), ...]. Gerçek nedene uygun atamaların nüfus toplamı."""
    toplam = 0
    for tur, ist_id in atamalar:
        if gercek.get(ist_id) == UYGUN[tur]:
            toplam += nufus[ist_id]
    return toplam


def sessize_gitti(atamalar, sessiz):
    """Atamalardan en az biri tamamen sessiz bir istasyona gidiyor mu?"""
    return any(ist_id in sessiz for _, ist_id in atamalar)


def ajan_atamalari(istasyonlar, gozlemci, koordinator, bonus):
    """Onarıcı'yı verilen sessiz bölge bonusuyla çalıştırır, kaynak atamalarını döndürür."""
    varsayilan = onarici.SESSIZ_BOLGE_BONUSU
    onarici.SESSIZ_BOLGE_BONUSU = bonus
    susanlar = onarici.puanla(istasyonlar, gozlemci, koordinator)
    onarici.SESSIZ_BOLGE_BONUSU = varsayilan
    kararlar, _ = onarici.kaynak_dagit(susanlar)
    return [(k["kaynak"].split("_")[0], k["hedef_istasyon_id"])
            for k in kararlar if k["kaynak"] != onarici.KAYNAK_YOK]


def rastgele_turu_bilmeden(susan_idler, rng):
    """8 kaynağı, türüne bakmadan, susan istasyonlara gelişigüzel dağıtır."""
    kaynaklar = [tur for tur, adet in onarici.KAYNAK_SAYISI.items() for _ in range(adet)]
    adet = min(len(kaynaklar), len(susan_idler))
    istasyonlar = rng.permutation(susan_idler)[:adet]
    turler = rng.permutation(kaynaklar)[:adet]
    return list(zip(turler, istasyonlar))


def rastgele_turu_bilerek(gozlemci, rng):
    """Seyyarları hasarlılara, jeneratörleri elektriklilere verir ama istasyonu rastgele seçer."""
    atamalar = []
    for tur, neden in UYGUN.items():
        adaylar = gozlemci.loc[gozlemci["neden"] == neden, "istasyon_id"].to_numpy()
        secilen = rng.permutation(adaylar)[:onarici.KAYNAK_SAYISI[tur]]
        atamalar += [(tur, ist_id) for ist_id in secilen]
    return atamalar


def en_iyi_olasi(gercek, nufus):
    """Kaynaklar gerçek nedene uygun en kalabalık istasyonlara gitseydi hizmete dönecek nüfus."""
    toplam = 0
    for tur, neden in UYGUN.items():
        nufuslar = sorted([nufus[i] for i, g in gercek.items() if g == neden], reverse=True)
        toplam += sum(nufuslar[:onarici.KAYNAK_SAYISI[tur]])
    return toplam


def fark_cumlesi(a, b):
    """a, b'ye göre yüzde kaç iyi ya da kötü? Ör: '%109 daha iyi'."""
    oran = (a / b - 1) * 100
    return f"%{abs(oran):.0f} daha {'iyi' if oran >= 0 else 'kötü'}"


def senaryo_olc(istasyonlar, nufus, seed, model, rng):
    """Bir görülmemiş senaryoda tüm akışı çalıştırır, ajanı ve rakipleri ölçer.
    (senaryo sonucu, istasyon bazında karar kayıtları) döndürür."""
    trafik, etiket = senaryo_uret(istasyonlar, seed, cesitli=True)
    gozlemci = gozlemle(trafik, model)
    koordinator, _ = koordine_et(istasyonlar, trafik, gozlemci)
    gercek = dict(zip(etiket["istasyon_id"], etiket["neden"]))
    sessiz = set(koordinator.loc[koordinator["durum"] == "tamamen_sessiz", "istasyon_id"])
    tahmin = dict(zip(gozlemci["istasyon_id"], gozlemci["neden"]))
    coken = etiket["neden"].isin(COKUS_NEDENLERI)

    sonuc = {
        "seed": seed,
        "coken": int(coken.sum()),
        "kacirilan": int((coken & ~etiket["istasyon_id"].isin(gozlemci["istasyon_id"])).sum()),
        "en_iyi": en_iyi_olasi(gercek, nufus),
        "sessiz_toplam": len(sessiz),
        "sessiz_asiri": sum(tahmin.get(i) == "asiri_yuk" for i in sessiz),
    }
    ajan_alanlar = set()
    for bonus in BONUSLAR:
        atamalar = ajan_atamalari(istasyonlar, gozlemci, koordinator, bonus)
        sonuc[f"ajan_x{bonus:g}"] = donen_nufus(atamalar, gercek, nufus)
        sonuc[f"sessiz_x{bonus:g}"] = len(sessiz & {ist_id for _, ist_id in atamalar})
        if bonus == onarici.SESSIZ_BOLGE_BONUSU:
            ajan_alanlar = {ist_id for _, ist_id in atamalar}

    susan_idler = gozlemci["istasyon_id"].to_numpy()
    sonuc["bilmeden"] = np.mean([donen_nufus(rastgele_turu_bilmeden(susan_idler, rng), gercek, nufus)
                                 for _ in range(TEKRAR_SENARYO)])
    sonuc["bilerek"] = np.mean([donen_nufus(rastgele_turu_bilerek(gozlemci, rng), gercek, nufus)
                                for _ in range(TEKRAR_SENARYO)])

    kayitlar = []
    for _, satir in gozlemci.iterrows():
        kayitlar.append({
            "seed": seed,
            "istasyon_id": satir["istasyon_id"],
            "tahmin": satir["neden"],
            "gercek": gercek.get(satir["istasyon_id"]),
            "guven": satir["guven"],
            "etiketli": satir["guven"] < onarici.GUVEN_ESIGI,
            "kaynak_aldi": satir["istasyon_id"] in ajan_alanlar,
        })
    return sonuc, kayitlar


if __name__ == "__main__":
    istasyonlar = pd.read_csv("data/istasyonlar.csv")
    gozlemci = pd.read_csv("data/gozlemci_cikti.csv")
    etiketler = pd.read_csv("data/senaryo_etiketleri.csv")
    koordinator = onarici.koordinator_oku()
    gercek = dict(zip(etiketler["istasyon_id"], etiketler["neden"]))
    nufus = dict(zip(istasyonlar["istasyon_id"], istasyonlar["nufus"]))
    sessiz = set(koordinator.loc[koordinator["durum"] == "tamamen_sessiz", "istasyon_id"])
    rng = np.random.default_rng(SEED)

    # 1) Çöküş oranı: simülasyon ve 2023
    coken = etiketler["neden"].isin(COKUS_NEDENLERI).sum()
    sim_oran = coken / len(istasyonlar) * 100
    gercek_oran = GERCEK_COKEN / GERCEK_TOPLAM * 100
    print("1) ÇÖKÜŞ ORANI (kalibrasyon kontrolü, KPI değil)")
    print(f"   Simülasyon         : {coken} / {len(istasyonlar)} istasyon = %{sim_oran:.1f}")
    print(f"   2023 (m-TOD, 10 il): {GERCEK_COKEN} / {GERCEK_TOPLAM} istasyon = %{gercek_oran:.1f}")
    print(f"   Fark: {abs(sim_oran - gercek_oran):.1f} puan")

    # 2) Demo senaryosu: ajan ve rakipler
    ajan = ajan_atamalari(istasyonlar, gozlemci, koordinator, onarici.SESSIZ_BOLGE_BONUSU)
    ajan_bonussuz = ajan_atamalari(istasyonlar, gozlemci, koordinator, 1.0)
    susan_idler = gozlemci["istasyon_id"].to_numpy()
    bilmeden = [rastgele_turu_bilmeden(susan_idler, rng) for _ in range(TEKRAR)]
    bilerek = [rastgele_turu_bilerek(gozlemci, rng) for _ in range(TEKRAR)]
    en_iyi = en_iyi_olasi(gercek, nufus)

    ajan_n = donen_nufus(ajan, gercek, nufus)
    bilmeden_n = np.array([donen_nufus(a, gercek, nufus) for a in bilmeden])
    bilerek_n = np.array([donen_nufus(a, gercek, nufus) for a in bilerek])

    print(f"\n2) DEMO SENARYOSU: HİZMETE DÖNEN NÜFUS (rastgele yöntemler {TEKRAR} tekrarın ortalaması)")
    print(f"   {'Yöntem':<30} {'Kişi':>9}   {'En iyiye göre':>13}   Sessiz bölgeye kaynak")
    satirlar = [
        (f"Onarıcı ajan (bonus x{onarici.SESSIZ_BOLGE_BONUSU:g})", ajan_n,
         "evet" if sessize_gitti(ajan, sessiz) else "hayır"),
        ("Onarıcı ajan (bonussuz)", donen_nufus(ajan_bonussuz, gercek, nufus),
         "evet" if sessize_gitti(ajan_bonussuz, sessiz) else "hayır"),
        ("Rastgele (türü bilmeden)", bilmeden_n.mean(),
         f"denemelerin %{np.mean([sessize_gitti(a, sessiz) for a in bilmeden]) * 100:.0f}"),
        ("Rastgele (türü bilerek)", bilerek_n.mean(),
         f"denemelerin %{np.mean([sessize_gitti(a, sessiz) for a in bilerek]) * 100:.0f}"),
        ("En iyi olası (sadece nüfus)", en_iyi, "-"),
    ]
    for ad, deger, sessiz_yazi in satirlar:
        print(f"   {ad:<30} {deger:>9,.0f}   {'%' + format(deger / en_iyi * 100, '.1f'):>13}   {sessiz_yazi}")

    print(f"\n   Ajan, rastgele (türü bilmeden) dağıtıma göre {fark_cumlesi(ajan_n, bilmeden_n.mean())}.")
    print(f"   Ajan, rastgele (türü bilerek) dağıtıma göre {fark_cumlesi(ajan_n, bilerek_n.mean())}.")
    print(f"   Ajan, {TEKRAR} rastgele (türü bilmeden) denemenin %{np.mean(bilmeden_n < ajan_n) * 100:.1f}'inden daha iyi.")

    # 3) Önleyici jeneratör
    susanlar = onarici.puanla(istasyonlar, gozlemci, koordinator)
    kararlar, _ = onarici.kaynak_dagit(susanlar)
    kullanilan = sum(k["kaynak"].startswith("jenerator") for k in kararlar)
    onleyici = onarici.onleyici_dagit(onarici.batarya_tahmini(istasyonlar, gozlemci), kullanilan)
    korunan = sum(nufus[k["hedef_istasyon_id"]] for k in onleyici)
    print("\n3) ÖNLEYİCİ JENERATÖR (henüz susmamış istasyonlar, yukarıdaki ölçüme dahil değil)")
    print(f"   Kapanmadan korunan nüfus: {korunan:,} kişi "
          f"({', '.join(k['hedef_istasyon_id'] for k in onleyici) or 'yok'})")

    # 4) Demo senaryosu: sessiz bölge bonusu karşılaştırması
    print("\n4) DEMO SENARYOSU: SESSİZ BÖLGE BONUSU")
    print(f"   Tamamen sessiz istasyonlar: {', '.join(sorted(sessiz)) or 'yok'}")
    for bonus in BONUSLAR:
        atamalar = ajan_atamalari(istasyonlar, gozlemci, koordinator, bonus)
        print(f"   x{bonus:<4g} hizmete dönen: {donen_nufus(atamalar, gercek, nufus):>7,} kişi   "
              f"sessiz bölgeye kaynak: {'evet' if sessize_gitti(atamalar, sessiz) else 'hayır'}")

    # 5) Görülmemiş senaryolar
    print(f"\n5) GÖRÜLMEMİŞ {len(SENARYO_SEEDLERI)} SENARYO (seed {SENARYO_SEEDLERI[0]}-{SENARYO_SEEDLERI[-1]}, "
          f"tüm akış baştan, rastgele yöntemler senaryo başına {TEKRAR_SENARYO} tekrar)")
    model = joblib.load(MODEL_YOLU)
    olcumler = [senaryo_olc(istasyonlar, nufus, seed, model, rng) for seed in SENARYO_SEEDLERI]
    df = pd.DataFrame([sonuc for sonuc, _ in olcumler])
    kayit = pd.DataFrame([k for _, kayitlar in olcumler for k in kayitlar])
    t = df.sum(numeric_only=True)
    b = f"{onarici.SESSIZ_BOLGE_BONUSU:g}"

    print("\n   Senaryo bazında (kişi):")
    tablo = df[["seed", "coken", "en_iyi", f"ajan_x{b}", "ajan_x1", "bilerek", "bilmeden", "sessiz_toplam"]].round(0)
    print("   " + tablo.to_string(index=False).replace("\n", "\n   "))

    print(f"\n   20 senaryonun toplamı:")
    print(f"   {'Yöntem':<30} {'Kişi':>10}   {'En iyiye göre':>13}")
    for ad, kol in [(f"Onarıcı ajan (bonus x{b})", f"ajan_x{b}"),
                    ("Onarıcı ajan (bonussuz)", "ajan_x1"),
                    ("Rastgele (türü bilmeden)", "bilmeden"),
                    ("Rastgele (türü bilerek)", "bilerek"),
                    ("En iyi olası (sadece nüfus)", "en_iyi")]:
        print(f"   {ad:<30} {t[kol]:>10,.0f}   {'%' + format(t[kol] / t['en_iyi'] * 100, '.1f'):>13}")

    print(f"\n   Ajan, rastgele (türü bilmeden) dağıtıma göre {fark_cumlesi(t[f'ajan_x{b}'], t['bilmeden'])}.")
    print(f"   Ajan, rastgele (türü bilerek) dağıtıma göre {fark_cumlesi(t[f'ajan_x{b}'], t['bilerek'])}.")
    print(f"   Ajanın türü bilerek rastgeleye eşit ya da daha iyi olduğu senaryo: "
          f"{(df[f'ajan_x{b}'] >= df['bilerek']).sum()} / {len(df)}")
    print(f"   Bonussuz ajanın türü bilerek rastgeleye eşit ya da daha iyi olduğu senaryo: "
          f"{(df['ajan_x1'] >= df['bilerek']).sum()} / {len(df)}")

    print("\n   Sessiz bölge bonusu karşılaştırması:")
    for bonus in BONUSLAR:
        k = f"{bonus:g}"
        print(f"   x{bonus:<4g} hizmete dönen: {t[f'ajan_x{k}']:>8,.0f} kişi "
              f"(en iyinin %{t[f'ajan_x{k}'] / t['en_iyi'] * 100:.1f})   "
              f"kaynak alan sessiz istasyon: {int(t[f'sessiz_x{k}'])} / {int(t['sessiz_toplam'])}")

    S, A, X = int(t["sessiz_toplam"]), int(t[f"sessiz_x{b}"]), int(t["sessiz_asiri"])
    print(f"\n   Sessiz bölge dökümü (bonus x{b}):")
    print(f"   Tamamen sessiz istasyon: {S} | kaynak alan: {A} | aşırı yük (kural gereği kaynak yok): {X} "
          f"| kaynak yetmeyen: {S - A - X}")
    print(f"   Kaynak gönderilebilen sessiz istasyonlarda başarı: {A} / {S - X}")
    
    # 6) İnsan kontrolü: [KONTROL GEREKLİ] etiketi işe yarıyor mu?
    kayit["dogru"] = kayit["tahmin"] == kayit["gercek"]
    yanlis = kayit[~kayit["dogru"]]
    etiketli = kayit[kayit["etiketli"]]
    yanlis_kaynak = yanlis[yanlis["kaynak_aldi"]]

    print(f"\n6) İNSAN KONTROLÜ: [KONTROL GEREKLİ] ETİKETİ "
          f"({len(SENARYO_SEEDLERI)} senaryo, güven eşiği {onarici.GUVEN_ESIGI:g})")
    print(f"   Gözlemci tespiti (Onarıcı kararı): {len(kayit)} | doğru neden: {int(kayit['dogru'].sum())} "
          f"| yanlış: {len(yanlis)} | hiç bulunamayan çöken istasyon: {int(t['kacirilan'])}")
    print(f"   Etiketlenen karar: {len(etiketli)} / {len(kayit)}")
    if len(etiketli) > 0:
        print(f"   Etiketlenenlerden Gözlemci'nin gerçekten yanıldığı: {int((~etiketli['dogru']).sum())} / {len(etiketli)}")
    if len(yanlis) > 0:
        print(f"   Yanlış tahminlerden etiketlenen: {int(yanlis['etiketli'].sum())} / {len(yanlis)}")
    print(f"   Yanlış tahminle kaynak alan istasyon: {len(yanlis_kaynak)} "
          f"(etiketli olan: {int(yanlis_kaynak['etiketli'].sum())})")

    if len(yanlis) > 0:
        print("\n   Yanlış tahminler (gercek = ayakta ise yanlış alarm):")
        goster = yanlis[["seed", "istasyon_id", "tahmin", "gercek", "guven", "etiketli", "kaynak_aldi"]].copy()
        goster[["etiketli", "kaynak_aldi"]] = goster[["etiketli", "kaynak_aldi"]].replace({True: "evet", False: "hayır"})
        print("   " + goster.to_string(index=False).replace("\n", "\n   "))