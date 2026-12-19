"""Deteksi platform, normalisasi URL, cek status tautan, audit kata kunci, ekstraksi metrik."""
import re
from datetime import date, datetime
from urllib.parse import parse_qs, urlencode, urljoin, urlparse

import requests
from bs4 import BeautifulSoup

DOMAINS = {
    "Instagram": ("instagram.com", "instagr.am"),
    "Facebook": ("facebook.com", "fb.watch", "fb.com"),
    "Twitter": ("twitter.com", "x.com"),
    "Tiktok": ("tiktok.com",),
    "Youtube": ("youtube.com", "youtu.be"),
    "Threads": ("threads.net",),
}
HEADERS = {"User-Agent": "facebookexternalhit/1.1", "Accept-Language": "en-US,en;q=0.9"}


def detect_platform(url):
    try:
        u = urlparse(str(url).strip())
    except ValueError:
        return None
    if u.scheme not in ("http", "https"):
        return None
    host = (u.hostname or "").lower()
    for platform, domains in DOMAINS.items():
        if any(host == d or host.endswith("." + d) for d in domains):
            return platform
    return None


def normalize_url(url):
    u = urlparse(str(url).strip())
    host = re.sub(r"^(www|m|web|mobile)\.", "", (u.hostname or "").lower())
    path = u.path.rstrip("/")
    ig = re.search(r"/(?:p|reel|reels|tv)/([\w-]+)", path)
    if host == "instagram.com" and ig:
        return f"instagram.com/p/{ig.group(1)}"
    qs = parse_qs(u.query)
    keep = {k: qs[k][0] for k in ("v", "fbid", "story_fbid", "id") if k in qs}
    return host + path + ("?" + urlencode(sorted(keep.items())) if keep else "")


def _num(text):
    m = re.match(r"([\d.,]+)\s*([KMkm]?)", text)
    if not m:
        return None
    raw, suf = m.groups()
    if suf:
        return int(float(raw.replace(",", ".")) * {"k": 1e3, "m": 1e6}[suf.lower()])
    return int(re.sub(r"[.,]", "", raw))


def parse_metadata(html):
    soup = BeautifulSoup(html, "html.parser")

    def meta(name):
        t = soup.find("meta", property=name) or soup.find("meta", attrs={"name": name})
        return t.get("content", "") if t else ""

    text = " ".join(x for x in (meta("og:title"), meta("og:description"), meta("description")) if x)
    out = {"caption": text, "likes": None, "comments": None, "views": None, "posted": None}
    pats = {"likes": r"([\d.,]+\s*[KM]?)\s+(?:likes|suka|reactions)",
            "comments": r"([\d.,]+\s*[KM]?)\s+(?:comments|komentar)",
            "views": r"([\d.,]+\s*[KM]?)\s+(?:views|tayangan|plays)"}
    for k, p in pats.items():
        m = re.search(p, text, re.I)
        if m:
            out[k] = _num(m.group(1))
    d = re.search(r"on ([A-Z][a-z]+ \d{1,2}, \d{4})", text)
    if d:
        try:
            out["posted"] = datetime.strptime(d.group(1), "%B %d, %Y").date()
        except ValueError:
            pass
    return out


def _fetch(url, timeout):
    # Redirect diikuti manual agar server hanya mengakses domain media sosial.
    for _ in range(6):
        r = requests.get(url, headers=HEADERS, timeout=timeout, allow_redirects=False)
        if not r.is_redirect:
            return r, url
        url = urljoin(url, r.headers["Location"])
        if not detect_platform(url):
            raise ValueError("Redirect ke domain lain")
    raise ValueError("Terlalu banyak redirect")


def check_link(url: str, start: date, end: date, publish_date: date = None, timeout=15):
    """Validasi periode dan ambil metrik publik secara otomatis dengan fallback."""
    from utils.oembed import fetch_metrics
    platform = detect_platform(url)
    if not platform:
        return {"status": "domain_tidak_valid", "detail": "Domain tidak dikenali", "caption": "",
                "title": "", "account_name": "", "likes": None, "comments": None,
                "views": None, "source": "none", "content_format": "", "raw": {}}
    result = fetch_metrics(url, platform, timeout=timeout)
    result["caption"] = result.get("caption") or result.get("title", "")
    posted = publish_date
    if posted and not (start <= posted <= end):
        result.update(status="di_luar_periode", detail=f"Tanggal terbit {posted} di luar periode")
    return result


def audit_keywords(text, category, keywords):
    """Kembalikan penjelasan kecocokan caption/hashtag dengan kategori."""
    flat = re.sub(r"[\W_]+", "", str(text).lower())
    hits = {}
    for cat, words in keywords.items():
        found = [w for w in words if re.sub(r"[\W_]+", "", w.lower()) in flat]
        if found:
            hits[cat] = found
    if category in hits:
        return "sesuai: " + ", ".join(hits[category])
    if hits:
        best = max(hits, key=lambda k: len(hits[k]))
        return f"saran pindah ke {best}: " + ", ".join(hits[best])
    return "tidak ada kata kunci cocok"
