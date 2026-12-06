"""Gündem: aynı haberi farklı sitelerden toplayıp tek hikâyede birleştirir ve sıralar.

Akış:
    RSS + Hacker News  ->  haber listesi  ->  benzer başlıkları kümele  ->  puanla  ->  sırala

Puan = kaç farklı site yazdı (en önemlisi) + HN ilgisi + ne kadar yeni.
"""
import json
import math
import re
import urllib.request
import xml.etree.ElementTree as ET
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone
from email.utils import parsedate_to_datetime

BASLIK = {"User-Agent": "Mozilla/5.0 trend-takip/0.2"}
EN_ESKI = timedelta(hours=72)   # 3 günden eski haberleri alma

RSS_KAYNAKLARI = {
    "TechCrunch": "https://techcrunch.com/category/artificial-intelligence/feed/",
    "The Verge": "https://www.theverge.com/rss/ai-artificial-intelligence/index.xml",
    "Ars Technica": "https://feeds.arstechnica.com/arstechnica/technology-lab",
    "Wired": "https://www.wired.com/feed/tag/ai/latest/rss",
    "MIT Tech Review": "https://www.technologyreview.com/feed/",
    "Techmeme": "https://www.techmeme.com/feed.xml",
    "The Register": "https://www.theregister.com/software/ai_ml/headlines.atom",
    "Engadget": "https://www.engadget.com/rss.xml",
    "ZDNet": "https://www.zdnet.com/topic/artificial-intelligence/rss.xml",
    "OpenAI": "https://openai.com/news/rss.xml",
    "Google AI": "https://blog.google/technology/ai/rss/",
    "Hugging Face Blog": "https://huggingface.co/blog/feed.xml",
    # Google News yüzlerce siteyi toplar; her haberin asıl kaynağını <source> etiketinde verir
    "Google News": "https://news.google.com/rss/search?q=artificial+intelligence+when:2d&hl=en-US&gl=US&ceid=US:en",
    "Google News (AI)": "https://news.google.com/rss/search?q=AI+OR+LLM+OR+OpenAI+OR+Anthropic+OR+Nvidia+when:2d&hl=en-US&gl=US&ceid=US:en",
}

ATOM = "{http://www.w3.org/2005/Atom}"

GEREKSIZ = set("""a an the and or but for with from into onto over about after before under than then
this that these those its it's is are was were be been being has have had will would can could
may might should not no yes you your our their his her they them we he she i me my what when
where why how who which all any more most new now just also out up down off via per vs amid
says said say report reports reportedly according here there make makes made get gets why
first one two three year years week day today could amp inc company""".split())


# --- 1) Haberleri topla ---

def _indir(url):
    istek = urllib.request.Request(url, headers=BASLIK)
    return urllib.request.urlopen(istek, timeout=20).read()


def _zaman(metin):
    """RSS (RFC 822) ya da Atom (ISO 8601) tarihini UTC datetime'a çevirir."""
    if not metin:
        return None
    try:
        z = parsedate_to_datetime(metin)
    except (TypeError, ValueError):
        try:
            z = datetime.fromisoformat(metin.replace("Z", "+00:00"))
        except ValueError:
            return None
    return z if z.tzinfo else z.replace(tzinfo=timezone.utc)


def _alan(e, ad):
    v = e.find(ad)
    if v is None:
        v = e.find(ATOM + ad)
    return (v.text or "").strip() if v is not None else ""


def rss_oku(kaynak, url):
    """Bir RSS/Atom akışını okur → haber sözlükleri listesi."""
    kok = ET.fromstring(_indir(url))
    ogeler = kok.findall(".//item") or kok.findall(f".//{ATOM}entry")
    simdi = datetime.now(timezone.utc)
    haberler = []
    for e in ogeler:
        zaman = _zaman(_alan(e, "pubDate") or _alan(e, "updated") or _alan(e, "published"))
        if zaman is None or simdi - zaman > EN_ESKI:
            continue
        baslik = _alan(e, "title")
        link = _alan(e, "link")
        if not link:                                   # Atom: <link href="...">
            l = e.find(ATOM + "link")
            link = l.get("href", "") if l is not None else ""
        asil_kaynak = kaynak
        if kaynak.startswith("Google News"):
            s = e.find("source")
            if s is not None and s.text:
                asil_kaynak = s.text.strip()
                baslik = re.sub(r"\s+-\s+" + re.escape(asil_kaynak) + r"$", "", baslik)
                asil_kaynak = asil_kaynak.split(" - ")[0]   # "ABC News - Breaking..." -> "ABC News"
        haberler.append({"baslik": baslik, "link": link, "kaynak": asil_kaynak,
                         "zaman": zaman, "hn": 0})
    return haberler


def hn_oku():
    veri = json.loads(_indir("https://hn.algolia.com/api/v1/search?tags=front_page&hitsPerPage=40"))
    haberler = []
    for h in veri["hits"]:
        haberler.append({
            "baslik": h["title"],
            "link": h.get("url") or f"https://news.ycombinator.com/item?id={h['objectID']}",
            "kaynak": "Hacker News",
            "zaman": _zaman(h["created_at"]),
            "hn": h.get("points") or 0,
        })
    return haberler


def hepsini_topla():
    """Tüm kaynakları AYNI ANDA indirir (sırayla ~15 sn, paralel ~2 sn).

    Döndürür: (haberler, hatalar)
    """
    isler = {ad: (rss_oku, ad, url) for ad, url in RSS_KAYNAKLARI.items()}
    isler["Hacker News"] = (lambda: hn_oku(),)
    haberler, hatalar = [], []
    with ThreadPoolExecutor(max_workers=8) as havuz:
        gelecekler = {ad: havuz.submit(f, *arg) for ad, (f, *arg) in isler.items()}
        for ad, g in gelecekler.items():
            try:
                haberler += g.result()
            except Exception as hata:
                hatalar.append(f"{ad}: {str(hata)[:60]}")
    # Aynı site + aynı başlık iki yoldan gelebilir (ör. The Verge hem kendi akışında hem Google News'te)
    gorulen, tekil = set(), []
    for h in haberler:
        anahtar = (h["kaynak"].lower(), h["baslik"].lower().strip())
        if anahtar not in gorulen:
            gorulen.add(anahtar)
            tekil.append(h)
    return tekil, hatalar


# --- 2) Benzer başlıkları kümele ---

def kelimeler(baslik):
    """Başlığı karşılaştırılabilir kelime kümesine çevirir: küçük harf, gereksizler atılır."""
    kume = set()
    for k in re.findall(r"[a-z0-9][a-z0-9\-\.\+]*", baslik.lower().replace("’", "'")):
        k = k.strip(".-").removesuffix("'s")
        if len(k) > 4 and k.endswith("s") and not k.endswith("ss"):
            k = k[:-1]                                  # kaba tekil yapma: chips -> chip
        if len(k) >= 3 and k not in GEREKSIZ:
            kume.add(k)
    return kume


def benzerlik(a, b):
    """Ortak kelime / küçük kümenin boyu. 1 = biri ötekinin içinde."""
    ortak = len(a & b)
    if ortak < 2:
        return 0.0
    return ortak / min(len(a), len(b))


def kumele(haberler, esik=0.5):
    """Açgözlü kümeleme: her haberi en benzer kümeye koy, yoksa yeni küme aç."""
    kumeler = []
    for h in sorted(haberler, key=lambda h: h["zaman"]):
        h["kelimeler"] = kelimeler(h["baslik"])
        en_iyi, en_iyi_puan = None, esik
        for k in kumeler:
            puan = max(benzerlik(h["kelimeler"], u["kelimeler"]) for u in k)
            if puan >= en_iyi_puan:
                en_iyi, en_iyi_puan = k, puan
        if en_iyi is None:
            kumeler.append([h])
        else:
            en_iyi.append(h)
    return kumeler


# --- 3) Puanla ve sırala ---

def hikaye(kume):
    """Bir kümeyi özet bilgisiyle hikâyeye çevirir."""
    simdi = datetime.now(timezone.utc)
    siteler = sorted({h["kaynak"] for h in kume})
    hn = max(h["hn"] for h in kume)
    en_yeni = max(h["zaman"] for h in kume)
    yas_saat = (simdi - en_yeni).total_seconds() / 3600
    # Temsilci başlık: diğerlerine en çok benzeyen (kümenin "ortası")
    temsilci = max(kume, key=lambda h: sum(benzerlik(h["kelimeler"], u["kelimeler"]) for u in kume))
    puan = (3 * (len(siteler) - 1)                      # her ek site +3
            + 2 * math.log10(1 + hn)                    # HN 100 puan ≈ +4
            + max(0.0, 2 - yas_saat / 24))              # yeni haber en fazla +2
    return {"baslik": temsilci["baslik"], "link": temsilci["link"], "siteler": siteler,
            "hn": hn, "yas_saat": yas_saat, "puan": round(puan, 1),
            "haberler": sorted(kume, key=lambda h: h["zaman"], reverse=True)}


def gundem_olustur(adet=40):
    """Ana fonksiyon. Döndürür: (hikâyeler en önemliden başlayarak, hatalar, toplam haber sayısı)"""
    haberler, hatalar = hepsini_topla()
    hikayeler = [hikaye(k) for k in kumele(haberler)]
    hikayeler.sort(key=lambda s: s["puan"], reverse=True)
    return hikayeler[:adet], hatalar, len(haberler)


if __name__ == "__main__":
    import time
    t = time.time()
    hikayeler, hatalar, toplam = gundem_olustur(15)
    print(f"{toplam} haber, {round(time.time() - t, 1)} sn, hatalar: {hatalar}\n")
    for s in hikayeler:
        print(f"{s['puan']:5}  {len(s['siteler'])} site  {s['yas_saat']:4.0f} sa  {s['baslik'][:80]}")
        print("              " + ", ".join(s["siteler"])[:110])
