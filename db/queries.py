"""Skema, CRUD, validasi URL unik, dan kalkulasi skor."""
from datetime import date, datetime, timezone

import bcrypt
import pandas as pd
from sqlalchemy import (Boolean, Column, Date, DateTime, ForeignKey, Integer, MetaData,
                        String, Table, Text, UniqueConstraint, func, insert, inspect, select, text, update, delete)
from sqlalchemy.exc import IntegrityError
from utils.scoring_engine import calculate_score, detect_format, load_rules

from db.connection import get_engine
from utils.url_validator import detect_platform, normalize_url

UNITS = ["UP3 PALEMBANG", "UP3 JAMBI", "UP3 OGAN ILIR", "UP3 LAHAT", "UP3 MUARA BUNGO",
         "UP3 BENGKULU", "UP3 LUBUK LINGGAU", "UP2D S2JB", "KANTOR INDUK"]
CATEGORIES = ["B1. Grand Theme", "B2. Operational Issue", "B3. Additional Issue"]
PLATFORMS = ["Instagram", "Facebook", "Twitter", "Tiktok", "Youtube", "Threads"]
ACCOUNT_TYPES = ["Medsos Unit", "Influencer", "SMR"]
DEFAULT_POINTS = {"Instagram": 5, "Facebook": 1, "Twitter": 0, "Tiktok": 5, "Youtube": 25, "Threads": 1}
DEFAULT_KEYWORDS = {
    CATEGORIES[0]: ["transisi energi", "energi bersih", "net zero", "kendaraan listrik", "SPKLU"],
    CATEGORIES[1]: ["listrik andal", "clean energy day", "PLN Mobile", "pemeliharaan", "gangguan", "migrasi"],
    CATEGORIES[2]: ["tahun baru islam", "selamat", "hari raya", "peringatan", "TJSL"],
}

md = MetaData()
units = Table("units", md,
    Column("id", Integer, primary_key=True),
    Column("name", String(80), unique=True, nullable=False))
profiles = Table("profiles", md,
    Column("id", Integer, primary_key=True),
    Column("username", String(80), unique=True, nullable=False),
    Column("password_hash", String(200), nullable=False),
    Column("role", String(20), nullable=False),
    Column("unit_id", ForeignKey("units.id"), nullable=False))
scoring_rules = Table("scoring_rules", md,
    Column("id", Integer, primary_key=True),
    Column("platform", String(30), nullable=False),
    Column("account_type", String(40), nullable=False),
    Column("category", String(60), nullable=False),
    Column("points", Integer, nullable=False),
    UniqueConstraint("platform", "account_type", "category"))
issue_keywords = Table("issue_keywords", md,
    Column("id", Integer, primary_key=True),
    Column("category", String(60), nullable=False),
    Column("keyword", String(120), nullable=False),
    Column("active", Boolean, nullable=False, default=True),
    UniqueConstraint("category", "keyword"))
posts = Table("social_media_posts", md,
    Column("id", Integer, primary_key=True),
    Column("unit_id", ForeignKey("units.id"), nullable=False),
    Column("rule_id", ForeignKey("scoring_rules.id", ondelete="SET NULL")),
    Column("keyword_id", ForeignKey("issue_keywords.id", ondelete="SET NULL")),
    Column("category", String(60), nullable=False),
    Column("publish_date", Date, nullable=False),
    Column("title", Text, nullable=False),
    Column("url", Text, nullable=False),
    Column("url_key", String(600), unique=True, nullable=False),
    Column("account_name", String(160), nullable=False),
    Column("account_type", String(40), nullable=False),
    Column("platform", String(30), nullable=False),
    Column("score", Integer, nullable=False, default=0),
    Column("sheet_score", Integer),  # skor asli dari kertas kerja, diutamakan jika terisi
    Column("review_status", String(30), nullable=False, default="pending"),
    Column("review_note", Text, default=""),
    Column("link_status", String(40), default="belum_dicek"),
    Column("audit_result", Text, default=""),
    Column("likes", Integer), Column("comments", Integer), Column("views", Integer),
    Column("checked_at", DateTime),
    Column("reporter", String(160), default=""),
    Column("content_format", String(30), default=""),
    Column("metric_source", String(40), default=""),
    Column("deleted_at", DateTime, nullable=True),
    Column("created_at", DateTime, server_default=func.now()))
post_metrics = Table("post_metrics", md,
    Column("id", Integer, primary_key=True),
    Column("post_id", ForeignKey("social_media_posts.id", ondelete="CASCADE"), nullable=False),
    Column("likes", Integer), Column("comments", Integer), Column("views", Integer),
    Column("captured_at", DateTime, server_default=func.now()),
    Column("source", String(40), default="unknown"),
    Column("payload", Text, default=""))
unit_targets = Table("unit_targets", md,
    Column("id", Integer, primary_key=True),
    Column("unit_id", ForeignKey("units.id", ondelete="CASCADE"), nullable=False),
    Column("period_type", String(20), nullable=False),
    Column("period_key", String(40), nullable=False),
    Column("target_score", Integer, nullable=False, default=0),
    UniqueConstraint("unit_id", "period_type", "period_key"))
contributor_tokens = Table("contributor_tokens", md,
    Column("id", Integer, primary_key=True),
    Column("token_hash", String(64), unique=True, nullable=False),
    Column("unit_id", ForeignKey("units.id", ondelete="CASCADE"), nullable=False),
    Column("label", String(120), nullable=False, default="Pelapor umum"),
    Column("active", Boolean, nullable=False, default=True),
    Column("expires_at", DateTime),
    Column("created_at", DateTime, server_default=func.now()))


def init_schema():
    eng = get_engine()
    md.create_all(eng)
    # Migrasi aditif. Kolom lama dan seluruh data historis tetap dipertahankan.
    existing = {x["name"] for x in inspect(eng).get_columns("social_media_posts")}
    additions = {"sheet_score": "INTEGER", "reporter": "VARCHAR(160)",
                 "content_format": "VARCHAR(30)", "metric_source": "VARCHAR(40)",
                 "deleted_at": "TIMESTAMP"}
    with eng.begin() as c:
        for name, typ in additions.items():
            if name not in existing:
                c.execute(text(f"ALTER TABLE social_media_posts ADD COLUMN {name} {typ}"))
    metric_cols = {x["name"] for x in inspect(eng).get_columns("post_metrics")}
    with eng.begin() as c:
        if "source" not in metric_cols:
            c.execute(text("ALTER TABLE post_metrics ADD COLUMN source VARCHAR(40) DEFAULT 'unknown'"))
        if "payload" not in metric_cols:
            c.execute(text("ALTER TABLE post_metrics ADD COLUMN payload TEXT DEFAULT ''"))
    with eng.begin() as c:
        if not c.scalar(select(func.count()).select_from(units)):
            c.execute(insert(units), [{"name": u} for u in UNITS])
        have = {(r.platform, r.account_type, r.category) for r in c.execute(select(scoring_rules))}
        first_run = not have
        existing_platforms = {item[0] for item in have}
        new = [{"platform": p, "account_type": a, "category": k, "points": DEFAULT_POINTS[p]}
               for p in PLATFORMS for a in ACCOUNT_TYPES for k in CATEGORIES
               if (first_run or p not in existing_platforms or a == "SMR") and (p, a, k) not in have]
        if new:
            c.execute(insert(scoring_rules), new)
        if not c.scalar(select(func.count()).select_from(issue_keywords)):
            c.execute(insert(issue_keywords), [
                {"category": k, "keyword": w, "active": True}
                for k, ws in DEFAULT_KEYWORDS.items() for w in ws])


def upsert_user(username, password, role, unit_name):
    h = bcrypt.hashpw(password.encode(), bcrypt.gensalt()).decode()
    with get_engine().begin() as c:
        uid = c.scalar(select(units.c.id).where(units.c.name == unit_name))
        vals = dict(password_hash=h, role=role, unit_id=uid)
        if c.scalar(select(profiles.c.id).where(profiles.c.username == username)):
            c.execute(update(profiles).where(profiles.c.username == username).values(**vals))
        else:
            c.execute(insert(profiles).values(username=username, **vals))

def authenticate(username, password):
    q = (
        select(
            profiles,
            units.c.name.label("unit_name")
        )
        .select_from(
            profiles.outerjoin(
                units,
                profiles.c.unit_id == units.c.id
            )
        )
        .where(profiles.c.username == username.strip())
    )

    with get_engine().connect() as c:
        r = c.execute(q).mappings().first()

    if not r:
        return None

    try:
        password_valid = bcrypt.checkpw(
            password.encode("utf-8"),
            r["password_hash"].encode("utf-8")
        )
    except (ValueError, TypeError, AttributeError):
        return None

    if not password_valid:
        return None

    return {
        "username": r["username"],
        "role": r["role"],
        "unit_id": r["unit_id"],
        "unit_name": r["unit_name"] or "KANTOR INDUK"
    }

def unit_map():
    with get_engine().connect() as c:
        return {r.name: r.id for r in c.execute(select(units).order_by(units.c.id))}


def get_rule(platform, account_type, category):
    with get_engine().connect() as c:
        return c.execute(select(scoring_rules).where(
            scoring_rules.c.platform == platform, scoring_rules.c.account_type == account_type,
            scoring_rules.c.category == category)).mappings().first()


def url_exists(url):
    """Cek URL aktif. Laporan ditolak dapat diajukan ulang."""
    key = normalize_url(url)
    with get_engine().connect() as c:
        return c.scalar(
            select(posts.c.id).where(
                posts.c.url_key == key,
                (posts.c.deleted_at.is_not(None)) | posts.c.review_status.in_(["pending", "valid"])
            ).limit(1)
        ) is not None


def add_post(unit_id, category, publish_date, title, url, account_name, account_type,
             reporter="", metrics=None, content_format=None):
    """Buat laporan baru atau buka ulang laporan yang ditolak, tanpa menghapus riwayat metrik."""
    platform = detect_platform(url)
    if not platform:
        raise ValueError("Domain tautan tidak dikenali")
    if category not in CATEGORIES:
        raise ValueError(f"Kategori tidak valid: {category}")
    if not str(title).strip() or not str(account_name).strip():
        raise ValueError("Judul dan nama akun wajib diisi")

    rule = get_rule(platform, account_type, category)
    if not rule:
        raise ValueError(f"Belum ada aturan skor: {platform} / {account_type} / {category}")

    metrics = metrics or {}
    fmt = content_format or metrics.get("content_format") or detect_format(platform, url, title)
    tier_score, _ = calculate_score(platform, account_type, fmt,
                                    likes=metrics.get("likes"), views=metrics.get("views"))
    score = tier_score if tier_score else 0
    key = normalize_url(url)

    try:
        with get_engine().begin() as c:
            existing = c.execute(
                select(posts).where(posts.c.url_key == key).with_for_update()
            ).mappings().first()

            if existing:
                if existing.get("deleted_at") is not None:
                    raise ValueError("Tautan ini ada di Sampah. Admin Induk harus memulihkannya terlebih dahulu.")
                if existing["review_status"] in ("pending", "valid"):
                    raise ValueError("Tautan sudah pernah dilaporkan dan masih berstatus pending atau valid.")
                post_id = existing["id"]
                c.execute(update(posts).where(posts.c.id == post_id).values(
                    unit_id=unit_id, rule_id=rule["id"], category=category,
                    publish_date=publish_date, title=str(title).strip(),
                    url=url.strip(), account_name=str(account_name).strip(),
                    account_type=account_type, platform=platform, score=score,
                    sheet_score=None, review_status="pending",
                    review_note="Diajukan ulang oleh pelapor.", link_status=metrics.get("status", "belum_dicek"),
                    audit_result="", likes=metrics.get("likes"),
                    comments=metrics.get("comments"), views=metrics.get("views"),
                    checked_at=None, reporter=str(reporter or "").strip(),
                    content_format=fmt, metric_source=metrics.get("source", "none")
                ))
            else:
                result = c.execute(insert(posts).values(
                    unit_id=unit_id, rule_id=rule["id"], category=category,
                    publish_date=publish_date, title=str(title).strip(),
                    url=url.strip(), url_key=key, account_name=str(account_name).strip(),
                    account_type=account_type, platform=platform, score=score,
                    reporter=str(reporter or "").strip(), content_format=fmt,
                    likes=metrics.get("likes"), comments=metrics.get("comments"),
                    views=metrics.get("views"), metric_source=metrics.get("source", "none"),
                    link_status=metrics.get("status", "belum_dicek")
                ))
                post_id = result.inserted_primary_key[0]

            if any(metrics.get(k) is not None for k in ("likes", "comments", "views")):
                c.execute(insert(post_metrics).values(
                    post_id=post_id, likes=metrics.get("likes"),
                    comments=metrics.get("comments"), views=metrics.get("views"),
                    source=metrics.get("source", "automatic"),
                    payload=str(metrics.get("raw", {}))
                ))
    except IntegrityError:
        raise ValueError("Tautan sudah ada di database. Muat ulang halaman dan periksa status laporan.")
    return score


def get_posts(unit_id=None, start: date = None, end: date = None, status=None, include_deleted=False):
    """Ambil laporan aktif secara default."""
    q = select(posts, units.c.name.label("unit")).join(units).order_by(posts.c.publish_date.desc())
    if not include_deleted:
        q = q.where(posts.c.deleted_at.is_(None))
    if unit_id:
        q = q.where(posts.c.unit_id == unit_id)
    if start:
        q = q.where(posts.c.publish_date >= start)
    if end:
        q = q.where(posts.c.publish_date <= end)
    if status:
        q = q.where(posts.c.review_status.in_(status))
    with get_engine().connect() as c:
        df = pd.read_sql(q, c)
    df["publish_date"] = pd.to_datetime(df["publish_date"]).dt.date
    return df


def get_deleted_posts(unit_id=None):
    """Mengambil laporan yang berada di Sampah."""
    stmt = (
        select(posts, units.c.name.label("unit"))
        .join(units)
        .where(posts.c.deleted_at.is_not(None))
        .order_by(posts.c.deleted_at.desc())
    )
    if unit_id is not None:
        stmt = stmt.where(posts.c.unit_id == int(unit_id))
    with get_engine().connect() as c:
        df = pd.read_sql(stmt, c)
    if len(df):
        df["publish_date"] = pd.to_datetime(df["publish_date"]).dt.date
    return df


def soft_delete_post(post_id, actor_role):
    """Pindahkan laporan ke Sampah tanpa menghapus riwayat metrik."""
    if actor_role != "admin_induk":
        raise PermissionError("Hanya Admin Induk yang dapat menghapus laporan.")
    with get_engine().begin() as c:
        result = c.execute(
            update(posts)
            .where(posts.c.id == int(post_id), posts.c.deleted_at.is_(None))
            .values(deleted_at=datetime.utcnow())
        )
        if result.rowcount == 0:
            raise ValueError("Laporan tidak ditemukan atau sudah berada di Sampah.")


def restore_post(post_id, actor_role):
    """Pulihkan laporan dari Sampah."""
    if actor_role != "admin_induk":
        raise PermissionError("Hanya Admin Induk yang dapat memulihkan laporan.")
    with get_engine().begin() as c:
        result = c.execute(
            update(posts)
            .where(posts.c.id == int(post_id), posts.c.deleted_at.is_not(None))
            .values(deleted_at=None)
        )
        if result.rowcount == 0:
            raise ValueError("Laporan tidak ditemukan di Sampah.")


def review_post(post_id, status, category, note, allowed_unit_id=None):
    """Simpan keputusan verifikasi. Admin unit dibatasi pada unit miliknya."""
    with get_engine().begin() as c:
        p = c.execute(select(posts).where(posts.c.id == post_id)).mappings().one()
        if p.get("deleted_at") is not None:
            raise ValueError("Laporan berada di Sampah. Pulihkan terlebih dahulu sebelum verifikasi.")
        if allowed_unit_id is not None and int(p["unit_id"]) != int(allowed_unit_id):
            raise PermissionError("Admin unit hanya dapat memverifikasi laporan dari unitnya sendiri.")
        rule = c.execute(select(scoring_rules).where(
            scoring_rules.c.platform == p["platform"],
            scoring_rules.c.account_type == p["account_type"],
            scoring_rules.c.category == category)).mappings().first()
        if not rule:
            raise ValueError("Aturan skor untuk kategori ini belum ada")
        tier_score, _ = calculate_score(p["platform"], p["account_type"],
                                        p.get("content_format") or detect_format(p["platform"], p["url"], p["title"]),
                                        likes=p["likes"], views=p["views"])
        calculated = p["sheet_score"] if p["sheet_score"] is not None else (tier_score if tier_score else int(p["score"] or 0))
        c.execute(update(posts).where(posts.c.id == post_id).values(
            review_status=status, category=category, review_note=note or "",
            rule_id=rule["id"], score=calculated))


def recalculate_scores():
    n = 0
    tier_rules = load_rules()
    with get_engine().begin() as c:
        rules = {(r.platform, r.account_type, r.category): r
                 for r in c.execute(select(scoring_rules))}
        for p in c.execute(select(posts)).all():
            r = rules.get((p.platform, p.account_type, p.category))
            if r:
                tier_score, _ = calculate_score(p.platform, p.account_type,
                    getattr(p, "content_format", None) or detect_format(p.platform, p.url, p.title),
                    likes=p.likes, views=p.views, rules=tier_rules)
                c.execute(update(posts).where(posts.c.id == p.id)
                          .values(score=p.sheet_score if p.sheet_score is not None else (tier_score if tier_score else int(p.score or 0)),
                                  rule_id=r.id))
                n += 1
    return n


def get_table(table):
    with get_engine().connect() as c:
        return pd.read_sql(select(table).order_by(table.c.id), c)


def save_table(table, df):
    """Sinkronkan hasil st.data_editor ke tabel (insert, update, delete)."""
    cols = [x.name for x in table.columns if x.name != "id"]
    with get_engine().begin() as c:
        keep = [int(i) for i in df["id"].dropna()]
        c.execute(delete(table).where(table.c.id.not_in(keep)))
        for row in df.to_dict("records"):
            vals = {k: row[k] for k in cols}
            if any(pd.isna(v) or (isinstance(v, str) and not v.strip()) for v in vals.values()):
                raise ValueError("Semua kolom wajib diisi")
            if "points" in vals:
                vals["points"] = int(vals["points"])
            if "active" in vals:
                vals["active"] = bool(vals["active"])
            if pd.isna(row["id"]):
                c.execute(insert(table).values(**vals))
            else:
                c.execute(update(table).where(table.c.id == int(row["id"])).values(**vals))


def keywords_by_category():
    df = get_table(issue_keywords)
    df = df[df["active"].astype(bool)]
    return df.groupby("category")["keyword"].apply(list).to_dict()


def save_check(post_id, res, audit_text):
    now = datetime.utcnow()
    m = {k: res.get(k) for k in ("likes", "comments", "views")}
    with get_engine().begin() as c:
        p = c.execute(select(posts).where(posts.c.id == post_id)).mappings().first()
        if not p or p.get("deleted_at") is not None:
            return
        tier_score, _ = calculate_score(p["platform"], p["account_type"],
            res.get("content_format") or p.get("content_format") or detect_format(p["platform"], p["url"], p["title"]),
            likes=m["likes"] if m["likes"] is not None else p["likes"],
            views=m["views"] if m["views"] is not None else p["views"])
        vals = dict(link_status=res.get("status", "metrik_kosong"), audit_result=audit_text,
                    checked_at=now, metric_source=res.get("source", "automatic"))
        vals.update({k: v for k, v in m.items() if v is not None})
        if res.get("content_format"):
            vals["content_format"] = res["content_format"]
        if p["sheet_score"] is None and tier_score:
            vals["score"] = tier_score
        c.execute(update(posts).where(posts.c.id == post_id).values(**vals))
        # Simpan setiap pemeriksaan, termasuk hasil kosong, agar riwayat percobaan tercatat.
        c.execute(insert(post_metrics).values(post_id=post_id, captured_at=now, **m,
            source=res.get("source", "automatic"), payload=str(res.get("raw", {}))))


def set_target(unit_id, period_type, period_key, target_score):
    target_score = max(0, int(target_score))
    with get_engine().begin() as c:
        row = c.execute(select(unit_targets.c.id).where(
            unit_targets.c.unit_id == int(unit_id), unit_targets.c.period_type == period_type,
            unit_targets.c.period_key == period_key)).first()
        if row:
            c.execute(update(unit_targets).where(unit_targets.c.id == row.id).values(target_score=target_score))
        else:
            c.execute(insert(unit_targets).values(unit_id=int(unit_id), period_type=period_type,
                period_key=period_key, target_score=target_score))


def get_targets(period_type=None, period_key=None):
    stmt = select(unit_targets, units.c.name.label("unit")).join(units)
    if period_type:
        stmt = stmt.where(unit_targets.c.period_type == period_type)
    if period_key:
        stmt = stmt.where(unit_targets.c.period_key == period_key)
    with get_engine().connect() as c:
        return pd.read_sql(stmt.order_by(units.c.name), c)


def get_target_map(period_type, period_key):
    df = get_targets(period_type, period_key)
    return dict(zip(df.unit, df.target_score)) if len(df) else {}


def import_rows(df, status):
    """Simpan baris dari kertas kerja. Skor mengikuti kolom Score. Tautan ganda dilewati."""
    ids, saved, dup = unit_map(), 0, 0
    with get_engine().begin() as c:
        seen = set(c.scalars(select(posts.c.url_key)))
        for r in df.to_dict("records"):
            key = normalize_url(r["url"])
            if key in seen:
                dup += 1
                continue
            seen.add(key)
            c.execute(insert(posts).values(
                unit_id=ids[r["unit"]], category=r["category"], publish_date=r["publish_date"],
                title=r["title"], url=r["url"], url_key=key, account_name=r["account_name"],
                account_type=r["account_type"], platform=r["platform"], score=int(r["score"]),
                sheet_score=int(r["score"]), review_status=status))
            saved += 1
    return saved, dup


def replace_keywords(by_category):
    rows = [{"category": k, "keyword": w, "active": True} for k, ws in by_category.items() for w in ws]
    with get_engine().begin() as c:
        c.execute(update(posts).values(keyword_id=None))
        c.execute(delete(issue_keywords))
        c.execute(insert(issue_keywords), rows)


def get_metric_history(post_id, limit=30):
    stmt = select(post_metrics).where(post_metrics.c.post_id == int(post_id)).order_by(post_metrics.c.captured_at.desc()).limit(int(limit))
    with get_engine().connect() as c:
        return pd.read_sql(stmt, c)
