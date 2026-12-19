"""Buat tabel dan akun admin induk.
  python init_db.py            -> tabel + akun admin
  python init_db.py --demo     -> ditambah data contoh fiktif (hanya untuk uji coba)
"""
import random
import sys
from datetime import date, timedelta
from getpass import getpass
import os

from sqlalchemy import update

from db import queries as q
from db.connection import get_engine

q.init_schema()
pw = os.getenv("ADMIN_PASSWORD") or getpass("Password untuk user 'admin' (min 8 karakter): ")
if len(pw) < 8:
    sys.exit("Password minimal 8 karakter.")
q.upsert_user("admin", pw, "admin_induk", "KANTOR INDUK")
print("Akun 'admin' siap.")

if "--demo" in sys.argv:
    random.seed(7)
    hosts = {"Instagram": "https://www.instagram.com/p/DEMO{}/",
             "Facebook": "https://www.facebook.com/demo/posts/{}",
             "Tiktok": "https://www.tiktok.com/@demo/video/{}",
             "Youtube": "https://www.youtube.com/watch?v=DEMO{}"}
    n = 0
    for name, uid in q.unit_map().items():
        for _ in range(random.randint(45, 120)):
            n += 1
            p = random.choices(list(hosts), [55, 30, 11, 4])[0]
            cat = random.choices(q.CATEGORIES, [25, 55, 20])[0]
            d = date(2026, 6, 1) + timedelta(days=int(random.triangular(0, 198, 150)))
            try:
                q.add_post(uid, cat, d, f"Konten contoh {n}", hosts[p].format(n), "akun_demo",
                           random.choice(q.ACCOUNT_TYPES))
            except ValueError:
                continue
    with get_engine().begin() as c:
        for i in q.get_posts()["id"]:
            s = random.choices(["valid", "pending", "invalid_link"], [86, 10, 4])[0]
            c.execute(update(q.posts).where(q.posts.c.id == int(i)).values(
                review_status=s, likes=random.randint(100, 900)))
    print(f"{len(q.get_posts())} data contoh dibuat.")
