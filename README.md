# ÇAĞRI

Afet anında kendini onaran ağ ve çoklu ajan sistemi.
Turkcell Yarının Teknoloji Liderleri 2027 – Yapay Zekâ, Veri Bilimi ve Akıllı Sistemler.

**Senaryo:** Hatay (Antakya), 6 Şubat 2023 depremi.
Sistem şehirden bağımsız tasarlanır. Yeni bir şehir eklemek için sadece yeni bir mahalle dosyası eklenir. Finale kadar Kahramanmaraş eklenmesi planlanıyor.

## Ekip ve görevler
- **Sümeyra:** Veri (mahalleler, istasyonlar, sentetik trafik), Gözlemci ajan, akışın birleştirilmesi, form: teknik altyapı
- **Nisa:** Onarıcı ajan, KPI ölçümü, form: gelişim durumu ve testler
- **Hatice:** Koordinatör ajan (yaşam izi, LLM raporu, vatandaş bilgilendirme SMS'i), Streamlit arayüzü, araştırma, form metninin büyük kısmı

## Nasıl çalıştırılır?

Gereksinim: Python 3.10+ ve Git.

```powershell
git clone https://github.com/Sumeyraadiyaman/cagri.git
cd cagri
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
python calistir.py
```

`calistir.py` bütün sistemi sırayla çalıştırır: veri üretimi → model eğitimi → Gözlemci → Koordinatör → Onarıcı → ölçüm. Eksik olanları üretir, hazır olanları atlar. Her şeyi baştan üretmek için: `python calistir.py --sifirdan`

Bütün veriler sabit seed ile üretilir. Komutları çalıştıran herkes aynı sonucu alır.

## Klasör yapısı
- `data/` – CSV dosyaları
- `betikler/` – Veri üreten betikler
- `ajanlar/` – Gözlemci, Koordinatör, Onarıcı ajanları
- `arayuz/` – Streamlit ekranı
- `docs/` – Form metinleri ve notlar

## Veri sözleşmesi
Sütun adları değiştirilmez. Değişiklik gerekirse önce ekip olarak konuşulur.
Akış sırası: Gözlemci → Koordinatör → Onarıcı. Onarıcı, Koordinatör'ün çıktısını kullanabilir.

Ajan çıktıları (`gozlemci_cikti.csv`, `koordinator_cikti.csv`, `onarici_cikti.csv`) Git'e konmaz. `python calistir.py` bunları her seferinde yeniden üretir.

### data/mahalleler_<sehir>.csv (örnek: mahalleler_antakya.csv)
| Sütun | Açıklama |
|---|---|
| mahalle | Mahalle adı |
| lat | Mahalle merkezinin enlemi |
| lon | Mahalle merkezinin boylamı |
| nufus | Mahalle nüfusu |

### data/istasyonlar.csv
| Sütun | Açıklama |
|---|---|
| istasyon_id | İstasyonun benzersiz kimliği |
| lat | Enlem |
| lon | Boylam |
| mahalle | Bulunduğu mahalle |
| nufus | Kapsadığı tahmini nüfus |
| batarya_saat | Elektrik kesilince bataryanın dayanma süresi (saat) |

### data/trafik.csv
| Sütun | Açıklama |
|---|---|
| dakika | Senaryonun başından itibaren geçen dakika |
| istasyon_id | İstasyon kimliği |
| trafik | O dakikadaki trafik miktarı |

### data/gozlemci_cikti.csv
| Sütun | Açıklama |
|---|---|
| istasyon_id | Susan istasyon |
| susma_dakika | Susmanın tespit edildiği dakika |
| neden | hasar / elektrik / asiri_yuk |
| guven | Tahminin güven skoru (0–1) |

### data/koordinator_cikti.csv
| Sütun | Açıklama |
|---|---|
| istasyon_id | Susan istasyon |
| mahalle | Bulunduğu mahalle |
| durum | tamamen_sessiz / yasam_izi_var |
| komsu_artis | Çöken istasyonun trafiğinin komşulara geçen payı (0.4 = %40) |
| oncelik | Kurtarma önceliği (1 = en acil) |
| gerekce | Kararın nedeni |

### data/onarici_cikti.csv
| Sütun | Açıklama |
|---|---|
| kaynak | Gönderilen kaynak (seyyar_1, jenerator_2 ...) |
| hedef_istasyon_id | Kaynağın gönderildiği istasyon |
| puan | Kararın öncelik puanı |
| gerekce | Kararın nedeni (açıklanabilirlik için) |

### data/senaryo_etiketleri.csv (cevap anahtarı, ajanlar OKUMAZ)
| Sütun | Açıklama |
|---|---|
| istasyon_id | İstasyon kimliği |
| neden | Gerçek durum: ayakta / hasar / elektrik / asiri_yuk |
| susma_dakika | Gerçekte sustuğu dakika (ayakta olanlarda boş) |

Bu dosya sadece Gözlemci ajanın doğruluğunu ve KPI'ları ölçmek için kullanılır.

## Ek özellik (zaman kalırsa)
**Vatandaş bilgilendirme SMS'i:** Koordinatör ajan, kısmen çalışan istasyonlar üzerinden bölgedeki insanlara gönderilecek kısa bir bilgilendirme SMS'i taslağı hazırlar. Örnek: "Bölgenize 2 saat içinde seyyar istasyon ulaşacak. En yakın çekim noktası: X."

## Çalışma kuralları
- Çalışmaya başlamadan önce `git pull`, bitirince commit ve `git push`.
- Her hafta herkes en az bir commit atar.
- Commit mesajları Türkçe ve açıklayıcı olur.
- Büyük ham veri dosyaları ve token'lar repoya konmaz.
- Repo private kalır (patent hedefi).
