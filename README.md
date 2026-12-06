# 📈 Trend Takip

Yazılım ve yapay zeka gündemini tek pencerede toplayan küçük bir masaüstü uygulaması.
15+ kaynaktan haber toplar, **aynı haberi farklı sitelerden birleştirip** kaç sitenin yazdığına göre
sıralar, en sık geçen kelimeleri sayar ve isteğe bağlı olarak **yerel bir dil modeline** (Ollama)
günün trendlerini Türkçe yorumlatır.

![Ekran görüntüsü](docs/ekran.png)

## Özellikler

| Sekme | Kaynak | Ne gösterir |
|---|---|---|
| 🔥 Gündem | 13 RSS akışı + Google News + HN | Aynı haberi yazan siteler tek hikâyede; site sayısına göre sıralı |
| Hacker News | HN Algolia API | Ön sayfadaki yazılar, puana göre |
| GitHub (bu hafta) | GitHub Search API | Son 7 günde açılıp en çok yıldız alan repolar |
| arXiv YZ | arXiv API | cs.AI ve cs.LG'deki en yeni makaleler |
| Hugging Face | HF Hub API | Trend olan modeller |
| 🔤 Sık kelimeler | (hepsi) | Başlıklarda en sık geçen kelimeler, çubuk grafikle |
| 🤖 YZ Yorumu | Ollama (yerel) | Günün 3 ana haberi, geliştirici trendleri, öğrenci için en ilginç şey |

![YZ yorumu](docs/yz-yorumu.png)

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
[Yenile] ─► thread ─► gundem.py: 15 kaynak PARALEL indir ─► kümele ─► puanla
                   └► 4 API kaynağı indir ─► after() ─► tablolara yaz + kelime say
[Yorumla] ─► thread ─► başlıklar + sık kelimeler → prompt ─► Ollama ─► after() ─► YZ sekmesi
```

- **Neden thread?** İnternetten indirme ve model cevabı saniyeler sürer. Ana thread'de yapılsa pencere donar.
- **Neden `after()`?** Tkinter arayüzüne sadece ana thread dokunabilir. Yan thread sonucu `after(0, ...)` ile ana thread'e devreder.
- **Neden paralel indirme?** 15 kaynağı sırayla indirmek ~15 sn, `ThreadPoolExecutor` ile aynı anda ~2 sn.
- **Gündem nasıl kümeleniyor?** Her başlık anlamlı kelimelerine ayrılır (küçük harf, "the/says/new" gibi
  kelimeler atılır, "chips → chip"). İki başlığın ortak kelime sayısı küçük olanın yarısını geçiyorsa
  (ve en az 2 ortak kelime varsa) aynı hikâye sayılır.
- **Gündem puanı** = `3 × (site sayısı − 1)` + `2 × log10(1 + HN puanı)` + yenilik (0–2).
  En ağır etken kaç farklı sitenin yazdığı: çok yerde geçen haber gerçekten gündemdir.
- **Not:** YZ yorumu 4 milyar parametrelik küçük bir modelden gelir; ara sıra abartabilir. İpucu olarak oku.
- **İkon** `ikon_ciz.py` ile kütüphanesiz çizilir: pikseller hesaplanır, PNG `zlib` + `struct` ile elle yazılır, ICO içine gömülür.

## Dosyalar

| Dosya | Görev |
|---|---|
| `trend.py` | Uygulama: API kaynakları, kelime sayımı, YZ yorumu, arayüz |
| `gundem.py` | RSS toplama, haber kümeleme, gündem puanı (tek başına da çalışır: `python gundem.py`) |
| `ikon_ciz.py` | `trend.png` ve `trend.ico`'yu üretir |

## Yol haritası

- [ ] Günlük kayıt (SQLite) → kelimelerin zaman içindeki artışıyla gerçek "trend puanı"
- [ ] Telegram botu ile sabah özeti
- [x] RSS kaynakları ekleme
- [x] Aynı haberi birleştirme ve site sayısına göre sıralama
- [ ] Kaynak başına filtre (ör. sadece robotik / gömülü)
