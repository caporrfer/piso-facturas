import sqlite3
from datetime import datetime
from pathlib import Path

from fastapi import FastAPI, Form, Request, UploadFile, File
from fastapi.responses import HTMLResponse, RedirectResponse, FileResponse
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates

APP_DIR = Path(__file__).resolve().parent
CSS_VERSION = int((APP_DIR / "static" / "styles.css").stat().st_mtime)
DATA_DIR = Path("/data")
UPLOAD_DIR = DATA_DIR / "uploads"
DB_PATH = DATA_DIR / "facturas.db"

UPLOAD_DIR.mkdir(parents=True, exist_ok=True)
DATA_DIR.mkdir(parents=True, exist_ok=True)

app = FastAPI(title="Piso Facturas")

app.mount("/static", StaticFiles(directory=str(APP_DIR / "static")), name="static")
templates = Jinja2Templates(directory=str(APP_DIR / "templates"))

SERVICES = [
    {"key": "alquiler", "label": "Alquiler"},
    {"key": "luz", "label": "Luz"},
    {"key": "agua", "label": "Agua"},
    {"key": "gas", "label": "Gas"},
]

MONTHS = [
    ("01", "Enero"),
    ("02", "Febrero"),
    ("03", "Marzo"),
    ("04", "Abril"),
    ("05", "Mayo"),
    ("06", "Junio"),
    ("07", "Julio"),
    ("08", "Agosto"),
    ("09", "Septiembre"),
    ("10", "Octubre"),
    ("11", "Noviembre"),
    ("12", "Diciembre"),
]

DEFAULT_AMOUNTS = {
    "alquiler": 850.0,
    "luz": 60.0,
    "agua": 35.0,
    "gas": 45.0,
}


def get_conn():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn


def init_db():
    conn = get_conn()
    cur = conn.cursor()

    cur.execute("""
        CREATE TABLE IF NOT EXISTS settings (
            key TEXT PRIMARY KEY,
            value TEXT NOT NULL
        )
    """)

    cur.execute("""
        CREATE TABLE IF NOT EXISTS bills (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            month TEXT NOT NULL,
            service TEXT NOT NULL,
            expected_amount REAL,
            paid INTEGER NOT NULL DEFAULT 0,
            pdf_filename TEXT,
            uploaded_at TEXT,
            UNIQUE(month, service)
        )
    """)

    for key, value in DEFAULT_AMOUNTS.items():
        cur.execute(
            "INSERT OR IGNORE INTO settings (key, value) VALUES (?, ?)",
            (f"amount_{key}", str(value))
        )

    conn.commit()
    conn.close()


def get_amount(service_key: str) -> float:
    conn = get_conn()
    row = conn.execute(
        "SELECT value FROM settings WHERE key = ?",
        (f"amount_{service_key}",)
    ).fetchone()
    conn.close()
    return float(row["value"]) if row else 0.0


def is_applicable(service_key: str, month_str: str) -> bool:
    _, month = map(int, month_str.split("-"))
    if service_key != "gas":
        return True
    return month % 2 == 0


def ensure_month_records(month_str: str):
    conn = get_conn()

    for service in SERVICES:
        applicable = is_applicable(service["key"], month_str)
        amount = get_amount(service["key"]) if applicable else 0.0

        conn.execute("""
            INSERT OR IGNORE INTO bills (month, service, expected_amount, paid)
            VALUES (?, ?, ?, 0)
        """, (month_str, service["key"], amount))

        conn.execute("""
            UPDATE bills
            SET expected_amount = ?
            WHERE month = ? AND service = ? AND paid = 0
        """, (amount, month_str, service["key"]))

    conn.commit()
    conn.close()


def get_year_data(year: int):
    months_data = []
    yearly_expected = 0.0
    yearly_paid = 0.0

    for month_num, month_name in MONTHS:
        month_str = f"{year}-{month_num}"
        ensure_month_records(month_str)

        conn = get_conn()
        rows = conn.execute("""
            SELECT *
            FROM bills
            WHERE month = ?
        """, (month_str,)).fetchall()
        conn.close()

        by_service = {row["service"]: dict(row) for row in rows}

        items = []
        total_expected = 0.0
        total_paid = 0.0

        for service in SERVICES:
            row = by_service[service["key"]]
            applicable = is_applicable(service["key"], month_str)

            status = "no_aplica"
            if applicable:
                status = "pagado" if row["paid"] else "pendiente"

            amount = row["expected_amount"] or 0.0
            total_expected += amount
            if row["paid"]:
                total_paid += amount

            items.append({
                "service": service["key"],
                "label": service["label"],
                "status": status,
                "paid": bool(row["paid"]),
                "expected_amount": amount,
                "month": month_str,
                "pdf_filename": row["pdf_filename"],
            })

        months_data.append({
            "month_name": month_name,
            "month_str": month_str,
            "items": items,
            "total_expected": round(total_expected, 2),
            "total_paid": round(total_paid, 2),
        })

        yearly_expected += total_expected
        yearly_paid += total_paid

    return months_data, round(yearly_expected, 2), round(yearly_paid, 2), round(yearly_expected - yearly_paid, 2)


@app.on_event("startup")
def startup():
    init_db()


@app.get("/", response_class=HTMLResponse)
async def index(request: Request, year: int | None = None):
    if not year:
        year = datetime.now().year

    months_data, yearly_expected, yearly_paid, yearly_pending = get_year_data(year)

    return templates.TemplateResponse("index.html", {
        "request": request,
        "year": year,
        "months_data": months_data,
        "yearly_expected": yearly_expected,
        "yearly_paid": yearly_paid,
        "yearly_pending": yearly_pending,
        "version": CSS_VERSION,
    })


@app.post("/upload")
async def upload_bill(
    month: str = Form(...),
    service: str = Form(...),
    pdf: UploadFile = File(...)
):
    if not pdf.filename.lower().endswith(".pdf"):
        year = month.split("-")[0]
        return RedirectResponse(url=f"/?year={year}", status_code=303)

    ensure_month_records(month)

    timestamp = datetime.now().strftime("%Y%m%d%H%M%S")
    safe_name = f"{month}_{service}_{timestamp}.pdf"
    file_path = UPLOAD_DIR / safe_name

    content = await pdf.read()
    with open(file_path, "wb") as f:
        f.write(content)

    conn = get_conn()
    conn.execute("""
        UPDATE bills
        SET paid = 1,
            pdf_filename = ?,
            uploaded_at = ?
        WHERE month = ? AND service = ?
    """, (safe_name, datetime.now().isoformat(), month, service))
    conn.commit()
    conn.close()

    year = month.split("-")[0]
    return RedirectResponse(url=f"/?year={year}", status_code=303)


@app.get("/pdf/{filename}")
async def get_pdf(filename: str):
    path = UPLOAD_DIR / filename
    if path.exists():
        return FileResponse(path, media_type="application/pdf", filename=filename)
    return RedirectResponse(url="/", status_code=303)