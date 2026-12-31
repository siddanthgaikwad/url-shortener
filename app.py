import os, secrets, string, sqlite3, sys
from datetime import datetime, timezone
from urllib.parse import urlparse
from flask import Flask, request, jsonify, redirect, abort

app = Flask(__name__)
RESERVED_CODES = {"health", "shorten", "stats", "api", "favicon.ico"}
SEEDS = [
    ("portfolio", "https://siddanthgaikwad.github.io/Personal_portfolio_website/"),
    ("github", "https://github.com/siddanthgaikwad"),
    ("linkedin", "https://www.linkedin.com/in/siddanthgaikwad"),
    ("instastay", "https://stayinsta.vercel.app"),
    ("jharkhand", "https://jharkhandgo.vercel.app"),
]

_mongo_client = None

def _mongo():
    global _mongo_client
    uri = os.environ.get("MONGODB_URI")
    if not uri:
        return None
    if _mongo_client is None:
        from pymongo import MongoClient
        _mongo_client = MongoClient(uri, serverSelectionTimeoutMS=8000)
    return _mongo_client[os.environ.get("MONGODB_DB", "url_shortener")]["urls"]

def _sqlite():
    path = os.environ.get("SQLITE_PATH", "/tmp/urls.db")
    conn = sqlite3.connect(path)
    conn.row_factory = sqlite3.Row
    conn.execute("""CREATE TABLE IF NOT EXISTS urls(
        id INTEGER PRIMARY KEY AUTOINCREMENT, original_url TEXT NOT NULL,
        short_code TEXT UNIQUE NOT NULL, click_count INTEGER DEFAULT 0,
        created_at TEXT)""")
    return conn

def _ensure_seeds():
    col = _mongo()
    now = datetime.now(timezone.utc).isoformat()
    if col is not None:
        for code, url in SEEDS:
            col.update_one({"short_code": code},
                {"$set": {"original_url": url},
                 "$setOnInsert": {"short_code": code,
                 "click_count": 0, "created_at": now}}, upsert=True)
    else:
        conn = _sqlite()
        for code, url in SEEDS:
            conn.execute("INSERT INTO urls(original_url,short_code,click_count,created_at) VALUES(?,?,0,?) "
                         "ON CONFLICT(short_code) DO UPDATE SET original_url=excluded.original_url", (url, code, now))
        conn.commit(); conn.close()

def _find(code):
    col = _mongo()
    if col is not None:
        doc = col.find_one({"short_code": code}, {"_id": 0})
        return doc
    conn = _sqlite()
    row = conn.execute("SELECT original_url,short_code,click_count,created_at FROM urls WHERE short_code=?", (code,)).fetchone()
    conn.close()
    return dict(row) if row else None

def _insert(url, code):
    now = datetime.now(timezone.utc).isoformat()
    col = _mongo()
    if col is not None:
        col.insert_one({"original_url": url, "short_code": code, "click_count": 0, "created_at": now})
    else:
        conn = _sqlite()
        conn.execute("INSERT INTO urls(original_url,short_code,click_count,created_at) VALUES(?,?,0,?)", (url, code, now))
        conn.commit(); conn.close()

def _click(code):
    col = _mongo()
    if col is not None:
        col.update_one({"short_code": code}, {"$inc": {"click_count": 1}})
    else:
        conn = _sqlite()
        conn.execute("UPDATE urls SET click_count=click_count+1 WHERE short_code=?", (code,))
        conn.commit(); conn.close()

def _recent(limit=10):
    col = _mongo()
    if col is not None:
        return list(col.find({}, {"_id": 0}).sort("created_at", -1).limit(limit))
    conn = _sqlite()
    rows = conn.execute("SELECT original_url,short_code,click_count,created_at FROM urls ORDER BY id DESC LIMIT ?", (limit,)).fetchall()
    conn.close(); return [dict(r) for r in rows]

try:
    _ensure_seeds()
except Exception as exc:  # keep serving; /health reports storage state
    print(f"Seed check failed: {exc}", file=sys.stderr)

HTML = """<!doctype html><html lang=en><head><meta charset=utf-8>
<meta name=viewport content='width=device-width,initial-scale=1'><title>URL Shortener</title>
<style>body{font-family:system-ui;margin:0;background:#0f172a;color:#e2e8f0}main{max-width:760px;margin:8vh auto;padding:24px}
.card{background:#1e293b;border-radius:16px;padding:28px}input{width:100%;padding:14px;border-radius:10px;border:1px solid #475569;box-sizing:border-box}
button{margin-top:12px;background:#f97316;color:white;border:0;padding:13px 22px;border-radius:10px;font-weight:700;cursor:pointer}
a{color:#fdba74}li{margin:8px 0;word-break:break-all}.muted{color:#94a3b8}</style></head><body><main><div class=card>
<h1>🔗 URL Shortener</h1><p class=muted>Flask API + MongoDB Atlas. Create a short link, open it, and track clicks.</p>
<input id=url placeholder='Paste a long https:// URL'><button onclick=createLink()>Shorten URL</button>
<p id=result></p><h3>Recent links</h3><ul id=recent></ul></div></main>
<script>
async function load(){const r=await fetch('/api/recent');const d=await r.json();
const ul=document.getElementById('recent');ul.replaceChildren(...d.links.map(x=>{const li=document.createElement('li');const a=document.createElement('a');a.href='/'+encodeURIComponent(x.short_code);a.textContent='/'+x.short_code;const s=document.createElement('span');s.className='muted';s.textContent=` (${x.click_count} clicks)`;li.append(a,document.createTextNode(' → '+x.original_url),s);return li}))}
async function createLink(){const url=document.getElementById('url').value;
const r=await fetch('/shorten',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({url})});
const d=await r.json();document.getElementById('result').innerHTML=r.ok?`Short link: <a href='${d.short_url}'>${d.short_url}</a>`:(d.error||'Failed');load()}
load();
</script></body></html>"""

@app.route("/")
def home():
    return HTML

@app.route("/health")
def health():
    storage = "mongodb" if os.environ.get("MONGODB_URI") else "sqlite-ephemeral"
    try:
        col = _mongo()
        if col is not None:
            col.database.client.admin.command("ping")
        else:
            conn = _sqlite(); conn.execute("SELECT 1"); conn.close()
    except Exception:
        return jsonify({"success": False, "status": "degraded", "storage": storage}), 503
    return jsonify({"success": True, "status": "ok", "storage": storage})

@app.route("/shorten", methods=["POST"])
def shorten_url():
    data = request.get_json(silent=True) or {}
    url = (data.get("url") or "").strip()
    parsed = urlparse(url)
    if len(url) > 2048 or parsed.scheme not in ("http", "https") or not parsed.netloc:
        return jsonify({"error": "Enter a valid http:// or https:// URL (max 2048 characters)"}), 400
    for _ in range(20):
        code = "".join(secrets.choice(string.ascii_letters + string.digits) for _ in range(6))
        if code.lower() in RESERVED_CODES:
            continue
        if not _find(code):
            _insert(url, code)
            return jsonify({"short_code": code, "short_url": request.host_url.rstrip("/") + "/" + code, "original_url": url}), 201
    return jsonify({"error": "Could not generate a unique code, try again"}), 500

@app.route("/api/recent")
def recent():
    return jsonify({"links": _recent()})

@app.route("/stats/<short_code>")
def get_stats(short_code):
    doc = _find(short_code)
    if not doc:
        return jsonify({"error": "Not found"}), 404
    return jsonify(doc)

@app.route("/<short_code>")
def redirect_url(short_code):
    if short_code in ("favicon.ico",):
        abort(404)
    doc = _find(short_code)
    if not doc:
        return jsonify({"error": "URL not found"}), 404
    _click(short_code)
    return redirect(doc["original_url"])

@app.errorhandler(404)
def not_found(_error):
    return jsonify({"error": "Not found"}), 404

@app.errorhandler(500)
def server_error(_error):
    return jsonify({"error": "Internal server error"}), 500

if __name__ == "__main__":
    app.run(host="0.0.0.0", port=int(os.environ.get("PORT", 5000)))
