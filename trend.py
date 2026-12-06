"""Trend Takip: yazılım ve YZ trendlerini tek pencerede gösterir.

Kaynaklar: Hacker News, GitHub, arXiv, Hugging Face (hepsi ücretsiz, anahtar istemez).
Çalıştırma:  python trend.py
"""
import datetime
import json
import re
import threading
import tkinter as tk
import urllib.request
import webbrowser
import xml.etree.ElementTree as ET
from collections import Counter
from pathlib import Path
from tkinter import ttk

import gundem

BASLIK = {"User-Agent": "trend-takip/0.1"}
OLLAMA = "http://localhost:11434/api/chat"
YZ_MODEL = "qwen3:4b-instruct"   # RAG projesindeki yerel model


def indir(url):
    """URL'yi indirir, ham baytları döndürür."""
    istek = urllib.request.Request(url, headers=BASLIK)
    return urllib.request.urlopen(istek, timeout=20).read()


# --- Kaynaklar: her biri (başlık, puan, link) listesi döndürür ---

def hacker_news():
    veri = json.loads(indir("https://hn.algolia.com/api/v1/search?tags=front_page&hitsPerPage=30"))
    sonuc = []
    for h in veri["hits"]:
        link = h.get("url") or f"https://news.ycombinator.com/item?id={h['objectID']}"
        sonuc.append((h["title"], h.get("points", 0), link))
    return sorted(sonuc, key=lambda s: s[1], reverse=True)


def github():
    hafta_once = (datetime.date.today() - datetime.timedelta(days=7)).isoformat()
    url = (f"https://api.github.com/search/repositories?q=created:%3E{hafta_once}"
           "&sort=stars&order=desc&per_page=30")
    veri = json.loads(indir(url))
    sonuc = []
    for r in veri["items"]:
        aciklama = r.get("description") or ""
        baslik = f"{r['full_name']} — {aciklama}" if aciklama else r["full_name"]
        sonuc.append((baslik, r["stargazers_count"], r["html_url"]))
    return sonuc


def arxiv():
    url = ("https://export.arxiv.org/api/query?search_query=cat:cs.AI+OR+cat:cs.LG"
           "&sortBy=submittedDate&sortOrder=descending&max_results=30")
    kok = ET.fromstring(indir(url))
    ns = {"a": "http://www.w3.org/2005/Atom"}
    sonuc = []
    for e in kok.findall("a:entry", ns):
        baslik = " ".join(e.find("a:title", ns).text.split())  # satır sonlarını temizle
        tarih = e.find("a:published", ns).text[:10]
        sonuc.append((baslik, tarih, e.find("a:id", ns).text))
    return sonuc


def hugging_face():
    veri = json.loads(indir("https://huggingface.co/api/models?sort=trendingScore&limit=30"))
    return [(m["id"], m.get("likes", 0), f"https://huggingface.co/{m['id']}") for m in veri]


KAYNAKLAR = [
    ("Hacker News", hacker_news, "Puan"),
    ("GitHub (bu hafta)", github, "Yıldız"),
    ("arXiv YZ", arxiv, "Tarih"),
    ("Hugging Face", hugging_face, "Beğeni"),
]

GEREKSIZ = set("""the and for with from that this your into over about what when how why are was
using via new based towards toward its their our you can not but all more than show ask tell
model models learning data large language llm llms making one full run make just like out
first now get has have will two use used built""".split())


def sik_kelimeler(basliklar, adet=30):
    """Tüm başlıklarda en sık geçen anlamlı kelimeleri sayar."""
    sayac = Counter()
    for b in basliklar:
        for k in re.findall(r"[a-zA-Z][a-zA-Z0-9\-\+\.]{2,}", b.lower()):
            k = k.strip(".-")
            if len(k) >= 3 and k not in GEREKSIZ:
                sayac[k] += 1
    return sayac.most_common(adet)


def yz_yorumla(hikayeler, sonuclar, kelimeler):
    """Gündemi, geliştirici trendlerini ve sık kelimeleri yerel modele verir, Türkçe yorum döndürür."""
    ozet = "## Gündem (köşeli parantez = bu haberi kaç farklı site yazdı)\n"
    ozet += "\n".join(f"- [{len(h['siteler'])} site] {h['baslik'][:150]}" for h in hikayeler[:15])
    for ad in ("GitHub (bu hafta)", "Hugging Face", "arXiv YZ"):
        satirlar = sonuclar.get(ad, [])
        ozet += f"\n\n## {ad}\n" + "\n".join(f"- {s[0][:150]}" for s in satirlar[:6])
    ozet += "\n\n## En sık kelimeler\n" + ", ".join(f"{k} ({n})" for k, n in kelimeler[:20])

    prompt = f"""Sen bir teknoloji trend analistisin. Aşağıda bugün Hacker News, GitHub,
arXiv ve Hugging Face'te öne çıkan başlıklar var.

{ozet}

Türkçe ve kısa yaz:
1. Bugünün 3 ana haberi: en çok sitenin yazdığı hikâyelere öncelik ver (her biri 1-2 cümle).
2. Geliştiriciler arasında öne çıkan 2 şey (GitHub / Hugging Face / arXiv).
3. Bir bilgisayar mühendisliği öğrencisi için en ilginç 1 şey ve neden.
4. Yapay zeka + gömülü sistemler / robotik ile ilgili bir şey varsa belirt, yoksa "yok" de.
Sadece listedeki başlıklara dayan, uydurma."""

    govde = json.dumps({"model": YZ_MODEL, "stream": False,
                        "messages": [{"role": "user", "content": prompt}]}).encode("utf-8")
    istek = urllib.request.Request(OLLAMA, data=govde, headers={"Content-Type": "application/json"})
    cevap = json.loads(urllib.request.urlopen(istek, timeout=300).read())
    return cevap["message"]["content"]


# --- Arayüz ---

# Renk paleti (koyu tema)
ARKA = "#0f1420"       # pencere zemini
PANEL = "#171e2e"      # tablo zemini
SATIR2 = "#1c2438"     # çizgili satırlar
SECILI = "#3b2f80"     # seçili satır
YAZI = "#e6e9ef"
SOLUK = "#8b95a7"
MOR = "#7c5cff"
TURKUAZ = "#22d3ee"
FONT = "Segoe UI"

SIMGE = {"Hacker News": "▲", "GitHub (bu hafta)": "★", "arXiv YZ": "", "Hugging Face": "♥"}


def puan_yazi(ad, puan):
    """Puanı simgeli ve binlik ayraçlı yazar: 11047 → ★ 11.047"""
    if isinstance(puan, int):
        return f"{SIMGE.get(ad, '')} {puan:,}".replace(",", ".").strip()
    return str(puan)


def haber_yasi(haber):
    return (datetime.datetime.now(datetime.timezone.utc) - haber["zaman"]).total_seconds() / 3600


def yas_yazi(saat):
    """5.3 → '5 sa önce', 30 → '1 gün önce'"""
    if saat < 1:
        return "az önce"
    if saat < 24:
        return f"{int(saat)} sa önce"
    return f"{int(saat // 24)} gün önce"


def stil_kur(pencere):
    stil = ttk.Style(pencere)
    stil.theme_use("clam")   # renk değiştirmeye izin veren tema
    stil.configure(".", background=ARKA, foreground=YAZI, font=(FONT, 10))
    stil.configure("TFrame", background=ARKA)
    stil.configure("Baslik.TLabel", font=(FONT, 20, "bold"), foreground=YAZI, background=ARKA)
    stil.configure("Alt.TLabel", font=(FONT, 10), foreground=SOLUK, background=ARKA)

    for ad, renk, ustune in [("Mor.TButton", MOR, "#9277ff"), ("Gri.TButton", "#2a3348", "#36415c")]:
        stil.configure(ad, background=renk, foreground="white", borderwidth=0,
                       focusthickness=0, padding=(16, 8), font=(FONT, 10, "bold"))
        stil.map(ad, background=[("disabled", "#252c3d"), ("active", ustune)],
                 foreground=[("disabled", "#5d6679")])

    kenarsiz = dict(bordercolor=ARKA, lightcolor=ARKA, darkcolor=ARKA)
    stil.configure("TNotebook", background=ARKA, borderwidth=0, tabmargins=(12, 8, 12, 0), **kenarsiz)
    stil.configure("TNotebook.Tab", background=ARKA, foreground=SOLUK, padding=(16, 8),
                   borderwidth=0, font=(FONT, 10, "bold"), **kenarsiz)
    stil.map("TNotebook.Tab", background=[("selected", PANEL)], foreground=[("selected", TURKUAZ)],
             bordercolor=[("selected", PANEL)], lightcolor=[("selected", PANEL)])

    stil.configure("Treeview", background=PANEL, fieldbackground=PANEL, foreground=YAZI,
                   rowheight=32, borderwidth=0, font=(FONT, 10),
                   bordercolor=PANEL, lightcolor=PANEL, darkcolor=PANEL)
    stil.map("Treeview", background=[("selected", SECILI)], foreground=[("selected", "white")])
    stil.configure("Treeview.Heading", background=ARKA, foreground=SOLUK, borderwidth=0,
                   relief="flat", font=(FONT, 9, "bold"), padding=(6, 6))
    stil.map("Treeview.Heading", background=[("active", ARKA)])
    stil.configure("Vertical.TScrollbar", background="#2a3348", troughcolor=PANEL,
                   borderwidth=0, arrowcolor=SOLUK, gripcount=0,
                   bordercolor=PANEL, lightcolor="#2a3348", darkcolor="#2a3348")
    stil.map("Vertical.TScrollbar", background=[("active", "#36415c")])


class Uygulama:
    def __init__(self, pencere):
        self.pencere = pencere
        pencere.title("Trend Takip")
        pencere.geometry("1100x700")
        pencere.minsize(800, 500)
        pencere.configure(bg=ARKA)
        stil_kur(pencere)
        ikon = Path(__file__).with_name("trend.png")
        if ikon.exists():
            self.ikon = tk.PhotoImage(file=str(ikon))
            pencere.iconphoto(True, self.ikon)

        # Üst bant: başlık solda, düğmeler sağda
        ust = ttk.Frame(pencere, padding=(20, 16, 20, 4))
        ust.pack(fill="x")
        sol = ttk.Frame(ust)
        sol.pack(side="left")
        ttk.Label(sol, text="📈 Trend Takip", style="Baslik.TLabel").pack(anchor="w")
        self.durum = ttk.Label(sol, text="Yazılım ve yapay zeka gündemi", style="Alt.TLabel")
        self.durum.pack(anchor="w")

        self.yz_dugme = ttk.Button(ust, text="🤖  Yorumla", style="Mor.TButton",
                                   command=self.yorumla, state="disabled", cursor="hand2")
        self.yz_dugme.pack(side="right")
        self.dugme = ttk.Button(ust, text="⟳  Yenile", style="Gri.TButton",
                                command=self.yenile, cursor="hand2")
        self.dugme.pack(side="right", padx=8)

        # Sekmeler
        self.sekmeler = ttk.Notebook(pencere)
        self.sekmeler.pack(fill="both", expand=True, padx=12, pady=(4, 12))
        self.gundem_tablo = self.gundem_tablosu_ekle()
        self.tablolar = {}
        for ad, _, puan_adi in KAYNAKLAR:
            self.tablolar[ad] = self.tablo_ekle(ad, puan_adi)
        self.kelime_tablo = self.tablo_ekle("🔤 Sık kelimeler", "Kaç kez", genis_puan=True,
                                           baslik_adi="KELİME")

        yz_cerceve = tk.Frame(self.sekmeler, bg=PANEL)
        self.sekmeler.add(yz_cerceve, text="🤖 YZ Yorumu")
        self.yz_metin = tk.Text(yz_cerceve, wrap="word", bg=PANEL, fg=YAZI, relief="flat",
                                font=(FONT, 11), padx=28, pady=20, spacing1=2, spacing3=6,
                                insertbackground=YAZI, highlightthickness=0, cursor="arrow")
        self.yz_metin.pack(fill="both", expand=True)
        self.yz_metin.tag_configure("baslik", font=(FONT, 13, "bold"), foreground=TURKUAZ,
                                    spacing1=14, spacing3=6)
        self.yz_metin.tag_configure("kalin", font=(FONT, 11, "bold"), foreground="white")
        self.yz_metin.tag_configure("soluk", foreground=SOLUK, font=(FONT, 11, "italic"))
        self.yz_yaz("Veriler gelince sağ üstteki 'Yorumla' düğmesine bas.", soluk=True)
        self.son_sonuclar, self.son_kelimeler, self.son_hikayeler = {}, [], []

        self.yenile()

    def tablo_ekle(self, ad, puan_adi, genis_puan=False, baslik_adi="BAŞLIK   ·   çift tıkla → aç"):
        cerceve = tk.Frame(self.sekmeler, bg=PANEL)
        self.sekmeler.add(cerceve, text=ad)
        tablo = ttk.Treeview(cerceve, columns=("sira", "baslik", "puan"), show="headings")
        tablo.heading("sira", text="#")
        tablo.heading("baslik", text=baslik_adi, anchor="w")
        tablo.heading("puan", text=puan_adi.upper())
        tablo.column("sira", width=44, stretch=False, anchor="center")
        tablo.column("baslik", width=400 if genis_puan else 760, anchor="w")
        tablo.column("puan", width=360 if genis_puan else 120, stretch=False,
                     anchor="w" if genis_puan else "center")
        tablo.tag_configure("cift", background=SATIR2)
        kaydirma = ttk.Scrollbar(cerceve, command=tablo.yview)
        tablo.configure(yscrollcommand=kaydirma.set)
        kaydirma.pack(side="right", fill="y")
        tablo.pack(fill="both", expand=True, padx=(8, 0), pady=8)
        tablo.linkler = {}
        tablo.bind("<Double-1>", lambda _: self.link_ac(tablo))
        return tablo

    def gundem_tablosu_ekle(self):
        """Ağaç tablo: her hikâye bir satır, altında onu yazan sitelerin haberleri."""
        cerceve = tk.Frame(self.sekmeler, bg=PANEL)
        self.sekmeler.add(cerceve, text="🔥 Gündem")
        tablo = ttk.Treeview(cerceve, columns=("site", "yas", "puan"), show="tree headings")
        tablo.heading("#0", text="HİKÂYE   ·   ▸ kaynakları aç   ·   çift tıkla → oku", anchor="w")
        tablo.heading("site", text="SİTE")
        tablo.heading("yas", text="YENİLİK")
        tablo.heading("puan", text="PUAN")
        tablo.column("#0", width=700, anchor="w")
        for sutun, gen in (("site", 90), ("yas", 100), ("puan", 80)):
            tablo.column(sutun, width=gen, stretch=False, anchor="center")
        tablo.tag_configure("cift", background=SATIR2)
        tablo.tag_configure("ust", font=(FONT, 10, "bold"))
        tablo.tag_configure("alt", foreground=SOLUK, font=(FONT, 9))
        kaydirma = ttk.Scrollbar(cerceve, command=tablo.yview)
        tablo.configure(yscrollcommand=kaydirma.set)
        kaydirma.pack(side="right", fill="y")
        tablo.pack(fill="both", expand=True, padx=(8, 0), pady=8)
        tablo.linkler = {}
        tablo.bind("<Double-1>", lambda _: self.link_ac(tablo))
        return tablo

    def gundem_doldur(self, hikayeler):
        tablo = self.gundem_tablo
        tablo.delete(*tablo.get_children())
        tablo.linkler = {}
        for i, h in enumerate(hikayeler, start=1):
            etiket = ("ust", "cift") if i % 2 == 0 else ("ust",)
            ust = tablo.insert("", "end", text=f"{i}.  {h['baslik']}",
                               values=(f"📰 {len(h['siteler'])}", yas_yazi(h["yas_saat"]), h["puan"]),
                               tags=etiket)
            tablo.linkler[ust] = h["link"]
            for haber in h["haberler"]:
                alt = tablo.insert(ust, "end", text=f"{haber['kaynak']}:  {haber['baslik']}",
                                   values=("", yas_yazi(haber_yasi(haber)), ""), tags=("alt",))
                tablo.linkler[alt] = haber["link"]

    def link_ac(self, tablo):
        secili = tablo.focus()
        if secili in tablo.linkler:
            webbrowser.open(tablo.linkler[secili])

    def yenile(self):
        self.dugme.config(state="disabled")
        self.durum.config(text="İndiriliyor...")
        # İnternet işi ayrı thread'de: pencere donmasın
        threading.Thread(target=self.hepsini_indir, daemon=True).start()

    def hepsini_indir(self):
        sonuclar, hatalar = {}, []
        try:
            hikayeler, gundem_hatalari, self.haber_sayisi = gundem.gundem_olustur()
            hatalar += gundem_hatalari
        except Exception as hata:
            hikayeler, self.haber_sayisi = [], 0
            hatalar.append(f"Gündem: {hata}")
        self.son_hikayeler = hikayeler
        for ad, fonksiyon, _ in KAYNAKLAR:
            try:
                sonuclar[ad] = fonksiyon()
            except Exception as hata:
                sonuclar[ad] = []
                hatalar.append(f"{ad}: {hata}")
        # Tkinter'a sadece ana thread dokunabilir → after ile geri ver
        self.pencere.after(0, self.goster, sonuclar, hatalar)

    def goster(self, sonuclar, hatalar):
        self.gundem_doldur(self.son_hikayeler)
        tum_basliklar = [h["baslik"] for s in self.son_hikayeler for h in s["haberler"]]
        for ad, satirlar in sonuclar.items():
            self.doldur(self.tablolar[ad], [(b, puan_yazi(ad, p), l) for b, p, l in satirlar])
            tum_basliklar += [s[0] for s in satirlar]

        kelimeler = sik_kelimeler(tum_basliklar)
        en_cok = kelimeler[0][1] if kelimeler else 1
        cubuklu = [(k, f"{n:>3}   " + "▰" * round(20 * n / en_cok), None) for k, n in kelimeler]
        self.doldur(self.kelime_tablo, cubuklu)
        self.son_sonuclar, self.son_kelimeler = sonuclar, kelimeler
        self.yz_dugme.config(state="normal")

        saat = datetime.datetime.now().strftime("%H:%M")
        toplam = sum(len(s) for s in sonuclar.values()) + self.haber_sayisi
        metin = (f"Son güncelleme {saat}  ·  {toplam} başlık  ·  "
                 f"{len(self.son_hikayeler)} gündem hikâyesi")
        if hatalar:
            metin += "   ⚠ " + " | ".join(hatalar)
        self.durum.config(text=metin)
        self.dugme.config(state="normal")

    def yz_yaz(self, metin, soluk=False):
        """Modelin markdown'ını sadeleştirip renkli yazar: başlıklar turkuaz, **kalın** beyaz."""
        self.yz_metin.config(state="normal")
        self.yz_metin.delete("1.0", "end")
        for satir in metin.splitlines():
            yalin = satir.strip()
            if soluk:
                self.yz_metin.insert("end", satir + "\n", "soluk")
                continue
            if yalin.startswith("#") or re.match(r"^\*{0,2}\d+\.\s", yalin):
                self.yz_metin.insert("end", yalin.lstrip("# ").replace("**", "") + "\n", "baslik")
                continue
            satir = re.sub(r"^(\s*)[-*]\s+", r"\1•  ", satir)
            for i, parca in enumerate(satir.split("**")):
                self.yz_metin.insert("end", parca, "kalin" if i % 2 else ())
            self.yz_metin.insert("end", "\n")
        self.yz_metin.config(state="disabled")

    def yorumla(self):
        self.yz_dugme.config(state="disabled")
        self.sekmeler.select(len(self.sekmeler.tabs()) - 1)   # YZ sekmesine geç
        self.yz_yaz(f"{YZ_MODEL} düşünüyor... (30-60 sn sürebilir)", soluk=True)
        threading.Thread(target=self.yorum_al, daemon=True).start()

    def yorum_al(self):
        try:
            metin = yz_yorumla(self.son_hikayeler, self.son_sonuclar, self.son_kelimeler)
            soluk = False
        except Exception as hata:
            metin, soluk = f"Model çalışmadı: {hata}\n\nOllama açık mı? Terminalde: ollama serve", True
        self.pencere.after(0, self.yorum_goster, metin, soluk)

    def yorum_goster(self, metin, soluk):
        self.yz_yaz(metin, soluk)
        self.yz_dugme.config(state="normal")

    def doldur(self, tablo, satirlar):
        tablo.delete(*tablo.get_children())
        tablo.linkler = {}
        for i, (baslik, puan, link) in enumerate(satirlar, start=1):
            satir_id = tablo.insert("", "end", values=(i, baslik, puan),
                                    tags=("cift",) if i % 2 == 0 else ())
            if link:
                tablo.linkler[satir_id] = link


if __name__ == "__main__":
    pencere = tk.Tk()
    Uygulama(pencere)
    pencere.mainloop()
