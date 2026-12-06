# 📈 Trend Takip

Yazılım ve yapay zeka gündemini tek pencerede toplayan küçük bir masaüstü uygulaması.
Dört kaynaktan güncel başlıkları çeker, en sık geçen kelimeleri sayar ve isteğe bağlı olarak
**yerel bir dil modeline** (Ollama) günün trendlerini Türkçe yorumlatır.

![Ekran görüntüsü](docs/ekran.png)

## Özellikler

| Sekme | Kaynak | Ne gösterir |
|---|---|---|
| Hacker News | HN Algolia API | Ön sayfadaki yazılar, puana göre |
| GitHub (bu hafta) | GitHub Search API | Son 7 günde açılıp en çok yıldız alan repolar |
| arXiv YZ | arXiv API | cs.AI ve cs.LG'deki en yeni makaleler |
| Hugging Face | HF Hub API | Trend olan modeller |
| 🔥 Sık kelimeler | (hepsi) | Başlıklarda en sık geçen kelimeler, çubuk grafikle |
| 🤖 YZ Yorumu | Ollama (yerel) | Günün 3 ana trendi + öğrenci için en ilginç şey |

- Satıra **çift tıkla** → link tarayıcıda açılır.
- Hiçbir API anahtarı gerekmez; tüm kaynaklar ücretsiz ve herkese açık.
- YZ yorumu bilgisayarında çalışır, veri dışarı gönderilmez.

## Kurulum

Sadece Python 3.10+ gerekir. Ek kütüphane yok (yalnızca standart kütüphane: `tkinter`, `urllib`, `json`, `threading`).

```bash
python trend.py
```

**YZ yorumu için (isteğe bağlı):** [Ollama](https://ollama.com) kur, sonra:

```bash
ollama pull qwen3:4b-instruct
```

Model adı `trend.py` içindeki `YZ_MODEL` değişkeninden değiştirilebilir.

**Windows'ta masaüstü ikonu:** `pythonw.exe` hedefli bir kısayol oluştur, argüman olarak `trend.py`'yi,
simge olarak `trend.ico`'yu ver. `pythonw` terminal penceresi açmadan çalıştırır.

## Nasıl çalışır?

```
[Yenile] ─► thread ─► 4 kaynaktan indir ─► after() ─► tablolara yaz + kelime say
[Yorumla] ─► thread ─► başlıklar + sık kelimeler → prompt ─► Ollama ─► after() ─► YZ sekmesi
```

- **Neden thread?** İnternetten indirme ve model cevabı saniyeler sürer. Ana thread'de yapılsa pencere donar.
- **Neden `after()`?** Tkinter arayüzüne sadece ana thread dokunabilir. Yan thread sonucu `after(0, ...)` ile ana thread'e devreder.
- **İkon** `ikon_ciz.py` ile kütüphanesiz çizilir: pikseller hesaplanır, PNG `zlib` + `struct` ile elle yazılır, ICO içine gömülür.

## Dosyalar

| Dosya | Görev |
|---|---|
| `trend.py` | Uygulama: veri kaynakları, kelime sayımı, YZ yorumu, arayüz |
| `ikon_ciz.py` | `trend.png` ve `trend.ico`'yu üretir |

## Yol haritası

- [ ] Günlük kayıt (SQLite) → kelimelerin zaman içindeki artışıyla gerçek "trend puanı"
- [ ] Telegram botu ile sabah özeti
- [ ] RSS kaynakları ekleme
- [ ] Kaynak başına filtre (ör. sadece robotik / gömülü)
