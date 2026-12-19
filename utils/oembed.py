"""Pengambilan metadata dan metrik publik dengan fallback berlapis.
Tidak menggunakan kredensial akun atau endpoint privat yang memerlukan login.
"""
import json
import re
from datetime import datetime
from urllib.parse import quote, urlparse

import requests
from bs4 import BeautifulSoup

HEADERS = {
    "User-Agent": "Mozilla/5.0 (compatible; PLN-Medsos-Scoring/3.0; +https://streamlit.io)",
    "Accept-Language": "id-ID,id;q=0.9,en-US;q=0.8",
}


def _number(value):
    if value is None:
        return None
    if isinstance(value, (int, float)):
        return int(value)
    s = str(value).strip().lower().replace(" ", "")
    m = re.search(r"([\d.,]+)([kmb]?)", s)
    if not m:
        return None
    n, suffix = m.groups()
    if suffix:
        n = float(n.replace(",", ".")) * {"k": 1_000, "m": 1_000_000, "b": 1_000_000_000}[suffix]
        return int(n)
    if "." in n and "," in n:
        n = n.replace(".", "").replace(",", ".")
        return int(float(n))
    if "," in n:
        left, right = n.split(",", 1)
        return int(float(n.replace(",", "."))) if len(right) <= 2 else int(n.replace(",", ""))
    if "." in n:
        left, right = n.split(".", 1)
        return int(float(n)) if len(right) <= 2 else int(n.replace(".", ""))
    return int(n)


def _oembed(url, platform, timeout):
    endpoint = None
    if platform == "Youtube":
        endpoint = "https://www.youtube.com/oembed?url=" + quote(url, safe="") + "&format=json"
    elif platform == "Tiktok":
        endpoint = "https://www.tiktok.com/oembed?url=" + quote(url, safe="")
    if not endpoint:
        return {}
    try:
        r = requests.get(endpoint, headers=HEADERS, timeout=timeout)
        if r.ok:
            data = r.json()
            return {"title": data.get("title"), "account_name": data.get("author_name"),
                    "caption": data.get("title", ""), "source": "oembed"}
    except (requests.RequestException, ValueError):
        pass
    return {}


def fetch_metrics(url, platform, timeout=12):
    result = {"title": "", "account_name": "", "caption": "", "likes": None,
              "comments": None, "views": None, "source": "none", "status": "metrik_kosong",
              "detail": "Platform tidak menyediakan metrik publik yang dapat dibaca otomatis.",
              "content_format": "", "raw": {}}
    data = _oembed(url, platform, timeout)
    result.update({k: v for k, v in data.items() if v})
    try:
        # Ikuti redirect hanya selama tetap berada pada domain platform yang diizinkan.
        from utils.url_validator import _fetch
        r, final_url = _fetch(url, timeout)
        if r.status_code in (404, 410):
            result.update(status="broken_link", detail=f"HTTP {r.status_code}", source="http")
            return result
        if r.status_code in (401, 403):
            result.update(status="privat_atau_login", detail=f"HTTP {r.status_code}", source="http")
            return result
        if not r.ok:
            result.update(detail=f"HTTP {r.status_code}", source="http")
            return result
        soup = BeautifulSoup(r.text, "html.parser")
        def meta(*names):
            for name in names:
                tag = soup.find("meta", property=name) or soup.find("meta", attrs={"name": name})
                if tag and tag.get("content"):
                    return tag["content"]
            return ""
        title = meta("og:title", "twitter:title")
        desc = meta("og:description", "description", "twitter:description")
        result["title"] = title or result["title"]
        result["caption"] = desc or result["caption"] or title
        result["content_format"] = "short" if platform == "Youtube" and "/shorts/" in url else (
            "reels" if platform == "Instagram" and ("/reel/" in url or "/reels/" in url) else
            "feed" if platform == "Instagram" else "video" if platform in ("Youtube", "Tiktok") else "feed")
        text = " ".join([desc, r.text[:1_500_000]])
        patterns = {
            "likes": [r'"likeCount"\s*:\s*"?(\d+)', r'"diggCount"\s*:\s*(\d+)', r'([\d.,]+\s*[KMB]?)\s+(?:likes|suka|reactions)'],
            "comments": [r'"commentCount"\s*:\s*"?(\d+)', r'([\d.,]+\s*[KMB]?)\s+(?:comments|komentar)'],
            "views": [r'"viewCount"\s*:\s*"?(\d+)', r'"playCount"\s*:\s*(\d+)', r'([\d.,]+\s*[KMB]?)\s+(?:views|tayangan|plays)'],
        }
        for key, pats in patterns.items():
            for pat in pats:
                m = re.search(pat, text, re.I)
                if m:
                    result[key] = _number(m.group(1))
                    break
        # author dari oEmbed diutamakan; fallback metadata title.
        result["source"] = "oembed+page" if data else "page_metadata"
        result["raw"] = {"http_status": r.status_code, "final_url": final_url,
                         "content_type": r.headers.get("content-type", "")}
        if any(result[k] is not None for k in ("likes", "comments", "views")):
            result["status"] = "aktif"
            result["detail"] = "Metrik publik berhasil dibaca."
        elif "login" in final_url.lower() or "accounts/login" in r.text[:20000].lower():
            result["status"] = "privat_atau_login"
            result["detail"] = "Platform meminta login atau membatasi akses publik."
        elif result["caption"]:
            result["status"] = "metrik_kosong"
            result["detail"] = "Metadata konten terbaca, tetapi angka interaksi tidak tersedia."
    except requests.RequestException as exc:
        result["detail"] = f"Gagal mengambil data: {type(exc).__name__}"
    return result
