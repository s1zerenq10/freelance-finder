from pathlib import Path
import os, sqlite3
from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel

BASE = Path(__file__).resolve().parent
DB_PATH = os.getenv("DATABASE_PATH", str(BASE / "freelance_finder.db"))
app = FastAPI(title="Freelance Finder")

SITES = ["Kwork", "FL.ru", "Freelance.ru", "Avito", "hh.ru", "Alot Pro"]

def db():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn

def init_db():
    with db() as c:
        c.execute("""CREATE TABLE IF NOT EXISTS jobs (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            title TEXT NOT NULL, description TEXT DEFAULT '',
            source TEXT DEFAULT '', url TEXT DEFAULT '',
            score INTEGER DEFAULT 0, rejected INTEGER DEFAULT 0,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )""")
        c.execute("""CREATE TABLE IF NOT EXISTS config (
            id INTEGER PRIMARY KEY CHECK(id=1),
            positive TEXT, negative TEXT, must TEXT
        )""")
        c.execute("INSERT OR IGNORE INTO config(id,positive,negative,must) VALUES(1,?,?,?)",
                  ("инфографика, Wildberries, Ozon, карточки товаров, заполнение описаний",
                   "продажи, холодные звонки, офис", ""))

@app.on_event("startup")
def startup():
    init_db()

class JobIn(BaseModel):
    title: str
    description: str = ""
    source: str = "Kwork"
    url: str = ""

class ConfigIn(BaseModel):
    positive: str
    negative: str
    must: str = ""

def terms(value):
    return [x.strip().lower() for x in value.replace(";", ",").replace("\n", ",").split(",") if x.strip()]

def evaluate(title, description, cfg):
    text = (title + " " + description).lower()
    positives, negatives, required = terms(cfg["positive"]), terms(cfg["negative"]), terms(cfg["must"])
    blocked = [x for x in negatives if x in text]
    unmet = [x for x in required if x not in text]
    hits = [x for x in positives if x in text]
    rejected = bool(blocked or unmet)
    score = 0 if rejected else round(len(hits) / len(positives) * 100) if positives else 0
    return score, rejected

@app.get("/")
def home():
    return FileResponse(BASE / "static" / "index.html")

app.mount("/static", StaticFiles(directory=BASE / "static"), name="static")

@app.get("/health")
def health():
    return {"status": "ok"}

@app.get("/api/sites")
def sites():
    return [{"name": s, "mode": "search_link", "automatic_import": False} for s in SITES]

@app.get("/api/config")
def get_config():
    with db() as c:
        row = c.execute("SELECT positive,negative,must FROM config WHERE id=1").fetchone()
        return dict(row)

@app.put("/api/config")
def put_config(data: ConfigIn):
    with db() as c:
        c.execute("UPDATE config SET positive=?,negative=?,must=? WHERE id=1",
                  (data.positive, data.negative, data.must))
    return {"saved": True}

@app.get("/api/jobs")
def get_jobs():
    with db() as c:
        rows = c.execute("SELECT * FROM jobs ORDER BY created_at DESC, id DESC").fetchall()
        return [dict(r) for r in rows]

@app.post("/api/jobs")
def add_job(data: JobIn):
    if not data.title.strip() and not data.description.strip():
        raise HTTPException(400, "Нужно добавить название или описание")
    cfg = get_config()
    score, rejected = evaluate(data.title, data.description, cfg)
    with db() as c:
        # Simple duplicate protection by URL, or title+source when URL is absent.
        if data.url:
            old = c.execute("SELECT id FROM jobs WHERE url=?", (data.url,)).fetchone()
        else:
            old = c.execute("SELECT id FROM jobs WHERE title=? AND source=?",
                            (data.title, data.source)).fetchone()
        if old:
            raise HTTPException(409, "Такое объявление уже есть")
        cur = c.execute("""INSERT INTO jobs(title,description,source,url,score,rejected)
                           VALUES(?,?,?,?,?,?)""",
                        (data.title, data.description, data.source, data.url, score, int(rejected)))
        job_id = cur.lastrowid
        row = c.execute("SELECT * FROM jobs WHERE id=?", (job_id,)).fetchone()
        return dict(row)

@app.delete("/api/jobs/{job_id}")
def delete_job(job_id: int):
    with db() as c:
        cur = c.execute("DELETE FROM jobs WHERE id=?", (job_id,))
        if not cur.rowcount:
            raise HTTPException(404, "Объявление не найдено")
    return {"deleted": True}

@app.post("/api/jobs/refresh")
def refresh_jobs():
    cfg = get_config()
    updated = 0
    with db() as c:
        rows = c.execute("SELECT id,title,description FROM jobs").fetchall()
        for row in rows:
            score, rejected = evaluate(row["title"], row["description"], cfg)
            c.execute("UPDATE jobs SET score=?,rejected=? WHERE id=?",
                      (score, int(rejected), row["id"]))
            updated += 1
    return {"updated": updated,
            "message": "Сохранённые объявления переоценены. Новые объявления с площадок пока не загружаются."}
