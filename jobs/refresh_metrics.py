"""Tarik ulang status tautan + likes/komentar/views. Jadwalkan via cron, contoh tiap Senin 06.00:
0 6 * * 1 cd /path/pln-medsos-scoring && python -m jobs.refresh_metrics
"""
import time
from datetime import date

from db import queries as q
from utils.url_validator import audit_keywords, check_link

kw = q.keywords_by_category()
df = q.get_posts(status=["pending", "valid"])
if len(df):
    df = df.sort_values("checked_at", na_position="first")
for i, r in enumerate(df.itertuples(), 1):
    try:
        res = check_link(r.url, date(2000, 1, 1), date.today(), r.publish_date)
        q.save_check(int(r.id), res, audit_keywords(f"{r.title} {res.get('caption','')}", r.category, kw))
        print(f"{i}/{len(df)} {res['status']} {r.url}", flush=True)
    except Exception as exc:
        print(f"{i}/{len(df)} ERROR {r.url}: {type(exc).__name__}", flush=True)
    time.sleep(3)
