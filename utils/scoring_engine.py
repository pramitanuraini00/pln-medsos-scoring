"""Mesin skor berdasarkan tingkatan TEMP dari workbook PLN."""
import json
from pathlib import Path


def load_rules(path=None):
    path = Path(path or Path(__file__).resolve().parents[1] / "data" / "temp_rules.json")
    if not path.exists():
        return []
    return json.loads(path.read_text(encoding="utf-8"))


def detect_format(platform, url, title=""):
    value = f"{url} {title}".lower()
    if platform == "Youtube":
        return "short" if "/shorts/" in value else "video"
    if platform == "Instagram":
        return "reels" if "/reel/" in value or "/reels/" in value else "feed"
    if platform == "Tiktok":
        return "video"
    return "feed"


def calculate_score(platform, account_type, content_format, likes=None, views=None, rules=None):
    """Ambil skor tertinggi yang ambangnya terpenuhi untuk tipe akun dan format."""
    rules = rules if rules is not None else load_rules()
    metric_values = {"likes": likes, "views": views,
                     "engagement": max([int(v) for v in (likes, views) if v is not None], default=None)}
    candidates = []
    for rule in rules:
        if rule["platform"] not in ("Any", platform) or rule["account_type"] != account_type:
            continue
        rf = rule.get("content_format", "any")
        if rf not in ("any", content_format):
            continue
        value = metric_values.get(rule.get("metric"))
        if value is None:
            value = max([int(v) for v in (views, likes) if v is not None], default=None)
        if value is not None and int(value) >= int(rule["threshold"]):
            candidates.append(rule)
    if not candidates:
        return 0, None
    best = max(candidates, key=lambda x: (int(x["threshold"]), int(x["score"])))
    return int(best["score"]), best["label"]


def save_rules(rules, path=None):
    path = Path(path or Path(__file__).resolve().parents[1] / "data" / "temp_rules.json")
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(rules, ensure_ascii=False, indent=2), encoding="utf-8")
