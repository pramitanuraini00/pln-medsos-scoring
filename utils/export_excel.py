"""Laporan Excel multi-sheet: DASHBOARD + satu sheet per unit."""
from io import BytesIO

from openpyxl import Workbook
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side

from db.queries import CATEGORIES, PLATFORMS, UNITS

FILL = PatternFill("solid", start_color="125D72")
WHITE = Font(bold=True, color="FFFFFF")
THIN = Border(*[Side(style="thin", color="BBBBBB")] * 4)


def _row(ws, values, header=False):
    ws.append(list(values))
    for c in ws[ws.max_row]:
        c.border = THIN
        if isinstance(c.value, str):
            c.data_type = "s"  # cegah formula injection dari judul/nama akun
        if header:
            c.fill, c.font = FILL, WHITE
            c.alignment = Alignment(horizontal="center", wrap_text=True)


def build_report(df, start, end):
    wb = Workbook()
    ws = wb.active
    ws.title = "DASHBOARD"
    ws.append(["KERTAS KERJA SKORING MEDSOS PLN UID S2JB"])
    ws["A1"].font = Font(bold=True, size=14)
    ws.append([f"Periode {start:%d-%m-%Y} s.d. {end:%d-%m-%Y}. Hanya konten berstatus valid."])
    ws.append([])
    _row(ws, ["No", "Unit", *CATEGORIES, "TOTAL REALISASI", "TOTAL SCORE"], True)
    valid = df[df["review_status"] == "valid"]
    for i, u in enumerate(UNITS, 1):
        d = valid[valid["unit"] == u]
        _row(ws, [i, u, *[int((d["category"] == k).sum()) for k in CATEGORIES],
                  len(d), int(d["score"].sum())])
    for col, w in zip("ABCDEFG", [6, 26, 19, 23, 23, 19, 16]):
        ws.column_dimensions[col].width = w

    for u in UNITS:
        s = wb.create_sheet(u[:31])
        d = valid[valid["unit"] == u]
        _row(s, ["No", "Media Pemberitaan", *CATEGORIES, "TOTAL REALISASI", "TOTAL SCORE"], True)
        for i, p in enumerate(PLATFORMS, 1):
            x = d[d["platform"] == p]
            _row(s, [i, p, *[int((x["category"] == k).sum()) for k in CATEGORIES],
                     len(x), int(x["score"].sum())])
        s.append([])
        _row(s, ["No", "Kategori", "Waktu Publish", "Judul Pemberitaan", "Link Pemberitaan",
                 "Username / Nama Akun", "Jenis Akun", "Platform Media", "Score"], True)
        for i, r in enumerate(d.itertuples(), 1):
            _row(s, [i, r.category, r.publish_date, r.title, r.url,
                     r.account_name, r.account_type, r.platform, int(r.score)])
        for col, w in zip("ABCDEFGHI", [6, 25, 22, 45, 48, 25, 19, 18, 14]):
            s.column_dimensions[col].width = w
    out = BytesIO()
    wb.save(out)
    return out.getvalue()
