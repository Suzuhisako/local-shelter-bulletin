import html
import json
import os
import re
import socket
import sqlite3
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, urlparse

DB_PATH = os.environ.get("SHELTER_DB_PATH", "shelter_board.db")
PORT = int(os.environ.get("PORT", "8080"))

URL_PATTERN = re.compile(r"(https?://|www\.)", re.IGNORECASE)
EMAIL_PATTERN = re.compile(r"[A-Z0-9._%+-]+[@＠][A-Z0-9.-]+\.[A-Z]{2,}", re.IGNORECASE)
HANDLE_PATTERN = re.compile(r"(?:^|[\s(（\[「])[@＠][A-Za-z0-9_.-]{2,}")
LONG_DIGITS_PATTERN = re.compile(r"[0-9０-９]{7,}")

CATEGORY_TTL_HOURS = {
    "gas": 4,
    "water": 6,
    "store": 6,
    "road": 6,
}

ALLOWED_AREAS = [
    "茅ヶ崎駅北口",
    "茅ヶ崎駅南口",
    "国道1号沿い",
    "辻堂・浜見平方面",
    "海岸・サザン通り周辺",
    "鉄砲道沿い",
    "香川",
    "芹沢",
    "その他（市内）",
]

HTML_PAGE = r"""<!DOCTYPE html>
<html lang="ja">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1.0">
<title>地域災害メモ（オフライン共有）</title>
<style>
  :root { --bg:#f4f6f8; --card:#fff; --ink:#1f2933; --muted:#52606d; --accent:#0b69a3; --warn:#b45309; --border:#d9e2ec; }
  * { box-sizing: border-box; }
  body { margin:0; font-family: system-ui, -apple-system, sans-serif; background:var(--bg); color:var(--ink); padding-bottom:84px; }
  header { background:var(--accent); color:#fff; padding:12px 16px; position:sticky; top:0; z-index:10; }
  header h1 { margin:0; font-size:1.1rem; }
  header p { margin:4px 0 0; font-size:0.8rem; opacity:0.9; }
  .wrap { max-width:680px; margin:0 auto; padding:12px; }
  .chips { display:flex; gap:8px; overflow-x:auto; padding-bottom:8px; }
  .chip { border:1px solid var(--border); background:#fff; border-radius:999px; padding:6px 12px; font-size:0.85rem; white-space:nowrap; cursor:pointer; }
  .chip.active { background:var(--accent); color:#fff; border-color:var(--accent); }
  .filter-row { display:flex; gap:8px; align-items:center; margin-bottom:8px; }
  .filter-row label { margin:0; font-size:0.82rem; white-space:nowrap; }
  .filter-row select { margin:0; padding:6px 8px; font-size:0.85rem; background:#fff; }
  .card { background:var(--card); border:1px solid var(--border); border-radius:10px; padding:12px; margin-bottom:10px; }
  .card.dim { opacity:0.65; border-color:#f59e0b; }
  .meta { font-size:0.78rem; color:var(--muted); display:flex; justify-content:space-between; gap:8px; margin-bottom:4px; }
  .title { font-weight:700; font-size:0.98rem; margin:2px 0; }
  .note { font-size:0.9rem; margin:6px 0; white-space:pre-wrap; word-break:break-word; }
  .actions { display:flex; gap:8px; margin-top:8px; flex-wrap:wrap; }
  button.act { border:1px solid var(--border); background:#f8fafc; border-radius:6px; padding:6px 10px; font-size:0.82rem; cursor:pointer; }
  button.act:disabled { opacity:0.5; cursor:default; }
  .fab { position:fixed; right:16px; bottom:16px; background:var(--accent); color:#fff; border:none; border-radius:999px; padding:14px 18px; font-size:0.95rem; font-weight:700; box-shadow:0 4px 12px rgba(0,0,0,0.2); cursor:pointer; }
  dialog { width:min(96vw, 480px); border:none; border-radius:12px; padding:16px; box-shadow:0 12px 32px rgba(0,0,0,0.25); }
  dialog::backdrop { background:rgba(0,0,0,0.45); }
  label { display:block; font-size:0.82rem; font-weight:700; margin-top:10px; }
  input, select, textarea { width:100%; margin-top:4px; padding:8px; border:1px solid var(--border); border-radius:6px; font-size:0.95rem; }
  .err { color:#b91c1c; font-size:0.85rem; margin-top:8px; }
  .empty { text-align:center; color:var(--muted); padding:28px 12px; font-size:0.9rem; }
</style>
</head>
<body>
<header>
  <h1>地域災害メモ（ローカル共有）</h1>
  <p>インターネット不要・同じWi-Fi内の端末で共有</p>
</header>
<div class="wrap">
  <div class="chips" id="chips">
    <button class="chip active" data-cat="">すべて</button>
    <button class="chip" data-cat="gas">⛽ ガソリン</button>
    <button class="chip" data-cat="water">💧 給水</button>
    <button class="chip" data-cat="store">🏪 店舗・食料</button>
    <button class="chip" data-cat="road">🚧 道路状況</button>
  </div>
  <div class="filter-row">
    <label for="areaFilter">地区:</label>
    <select id="areaFilter">
      <option value="">すべての地区</option>
      <option value="茅ヶ崎駅北口">茅ヶ崎駅北口</option>
      <option value="茅ヶ崎駅南口">茅ヶ崎駅南口</option>
      <option value="国道1号沿い">国道1号沿い</option>
      <option value="辻堂・浜見平方面">辻堂・浜見平方面</option>
      <option value="海岸・サザン通り周辺">海岸・サザン通り周辺</option>
      <option value="鉄砲道沿い">鉄砲道沿い</option>
      <option value="香川">香川</option>
      <option value="芹沢">芹沢</option>
      <option value="その他（市内）">その他（市内）</option>
    </select>
  </div>
  <div id="feed"></div>
</div>
<button class="fab" id="openBtn">＋ 情報を投稿</button>

<dialog id="postDlg">
  <form id="postForm">
    <h2 style="margin:0 0 8px;font-size:1.05rem;">新しい情報を投稿</h2>
    <label>カテゴリ
      <select name="category" required>
        <option value="gas">⛽ ガソリン</option>
        <option value="water">💧 給水</option>
        <option value="store">🏪 店舗・食料</option>
        <option value="road">🚧 道路状況</option>
      </select>
    </label>
    <label>状況
      <input name="status" maxlength="20" required placeholder="例：給油可 / 待ち時間あり / 通行止め">
    </label>
    <label>地区
      <select name="area" required>
        <option value="茅ヶ崎駅北口">茅ヶ崎駅北口</option>
        <option value="茅ヶ崎駅南口">茅ヶ崎駅南口</option>
        <option value="国道1号沿い">国道1号沿い</option>
        <option value="辻堂・浜見平方面">辻堂・浜見平方面</option>
        <option value="海岸・サザン通り周辺">海岸・サザン通り周辺</option>
        <option value="鉄砲道沿い">鉄砲道沿い</option>
        <option value="香川">香川</option>
        <option value="芹沢">芹沢</option>
        <option value="その他（市内）">その他（市内）</option>
      </select>
    </label>
    <label>場所・店舗名（20文字まで）
      <input name="place_name" maxlength="20" required>
    </label>
    <label>メモ（50文字まで・URLや電話番号不可）
      <textarea name="note" rows="3" maxlength="50"></textarea>
    </label>
    <div id="formErr" class="err"></div>
    <div style="display:flex;gap:8px;margin-top:14px;justify-content:flex-end;">
      <button type="button" class="act" id="cancelBtn">キャンセル</button>
      <button type="submit" class="act" style="background:var(--accent);color:#fff;border-color:var(--accent);">投稿する</button>
    </div>
  </form>
</dialog>

<script>
let currentCat = "";
let currentArea = "";
const labels = { gas:"⛽ ガソリン", water:"💧 給水", store:"🏪 店舗・食料", road:"🚧 道路状況" };

function votedKey(id) { return "shelter_voted_" + id; }

async function loadFeed() {
  const params = new URLSearchParams();
  if (currentCat) params.set("category", currentCat);
  if (currentArea) params.set("area", currentArea);
  const q = params.toString() ? "?" + params.toString() : "";
  const res = await fetch("/api/reports" + q);
  const data = await res.json();
  const feed = document.getElementById("feed");
  if (!data.reports.length) {
    feed.innerHTML = '<div class="empty">現在表示できる情報はありません。</div>';
    return;
  }
  feed.innerHTML = data.reports.map(r => {
    const dim = r.change_count >= 2 ? " dim" : "";
    const voted = localStorage.getItem(votedKey(r.id)) ? "disabled" : "";
    const warn = r.change_count >= 2 ? '<div style="color:#b45309;font-size:0.8rem;font-weight:700;">⚠ 状況が変化した可能性があります</div>' : "";
    const t = new Date(r.created_at_ms).toLocaleTimeString("ja-JP", { hour:"2-digit", minute:"2-digit" });
    return `
      <div class="card${dim}">
        <div class="meta"><span>${labels[r.category] || r.category} ・ ${escapeHtml(r.area)}</span><span>${t}</span></div>
        <div class="title">${escapeHtml(r.place_name)}（${escapeHtml(r.status)}）</div>
        <div class="note">${escapeHtml(r.note)}</div>
        ${warn}
        <div class="actions">
          <button class="act" ${voted} onclick="vote(${r.id}, 'confirm')">✓ 正確・確認済み (${r.confirm_count})</button>
          <button class="act" ${voted} onclick="vote(${r.id}, 'change')">⚠ 状況変化 (${r.change_count})</button>
        </div>
      </div>`;
  }).join("");
}

document.getElementById("areaFilter").addEventListener("change", e => {
  currentArea = e.target.value;
  loadFeed();
});

function escapeHtml(s) {
  return String(s || "").replace(/[&<>"']/g, m => ({ "&":"&amp;", "<":"&lt;", ">":"&gt;", '"':"&quot;", "'":"&#39;" }[m]));
}

async function vote(id, kind) {
  const res = await fetch(`/api/reports/${id}/${kind}`, { method: "POST" });
  if (res.ok) {
    localStorage.setItem(votedKey(id), kind);
    loadFeed();
  }
}

document.getElementById("chips").addEventListener("click", e => {
  if (!e.target.classList.contains("chip")) return;
  document.querySelectorAll(".chip").forEach(c => c.classList.remove("active"));
  e.target.classList.add("active");
  currentCat = e.target.dataset.cat;
  loadFeed();
});

const dlg = document.getElementById("postDlg");
document.getElementById("openBtn").onclick = () => { document.getElementById("formErr").textContent = ""; dlg.showModal(); };
document.getElementById("cancelBtn").onclick = () => dlg.close();

document.getElementById("postForm").onsubmit = async e => {
  e.preventDefault();
  const fd = new FormData(e.target);
  const payload = Object.fromEntries(fd.entries());
  const res = await fetch("/api/reports", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(payload),
  });
  const data = await res.json();
  if (!res.ok) {
    document.getElementById("formErr").textContent = data.error || "投稿に失敗しました。";
    return;
  }
  e.target.reset();
  dlg.close();
  loadFeed();
};

loadFeed();
</script>
</body>
</html>
"""


def get_db():
    conn = sqlite3.connect(DB_PATH, timeout=10.0)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA journal_mode=WAL;")
    conn.execute("PRAGMA synchronous=NORMAL;")
    return conn


def init_db():
    with get_db() as conn:
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS reports (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                category TEXT NOT NULL,
                status TEXT NOT NULL,
                area TEXT NOT NULL,
                place_name TEXT NOT NULL,
                note TEXT NOT NULL,
                created_at_ms INTEGER NOT NULL,
                expires_at_ms INTEGER NOT NULL,
                confirm_count INTEGER NOT NULL DEFAULT 0,
                change_count INTEGER NOT NULL DEFAULT 0
            )
            """
        )
        conn.execute("CREATE INDEX IF NOT EXISTS idx_reports_expires ON reports(expires_at_ms);")


def validate_note_text(note):
    if not note:
        return None
    if URL_PATTERN.search(note):
        return "メモ欄にURLやリンクは含めないでください。"
    if EMAIL_PATTERN.search(note):
        return "メモ欄にメールアドレスは含めないでください。"
    if HANDLE_PATTERN.search(note):
        return "メモ欄に@アカウント名やSNSのIDは含めないでください。"
    compact = re.sub(r"[\s\-ー−‐]+", "", note)
    if LONG_DIGITS_PATTERN.search(compact):
        return "メモ欄に電話番号や長い数字の列は含めないでください。"
    return None


def get_local_ip():
    try:
        s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        s.connect(("8.8.8.8", 80))
        ip = s.getsockname()[0]
        s.close()
        return ip
    except Exception:
        return "127.0.0.1"


class ShelterHandler(BaseHTTPRequestHandler):
    def send_json(self, code, data):
        body = json.dumps(data, ensure_ascii=False).encode("utf-8")
        self.send_response(code)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        parsed = urlparse(self.path)
        if parsed.path == "/":
            body = HTML_PAGE.encode("utf-8")
            self.send_response(200)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)
            return

        if parsed.path == "/api/reports":
            qs = parse_qs(parsed.query)
            cat = qs.get("category", [""])[0]
            area = qs.get("area", [""])[0]
            now_ms = int(time.time() * 1000)

            where = ["expires_at_ms > ?"]
            params = [now_ms]
            if cat in CATEGORY_TTL_HOURS:
                where.append("category = ?")
                params.append(cat)
            if area in ALLOWED_AREAS:
                where.append("area = ?")
                params.append(area)

            sql = (
                f"SELECT * FROM reports WHERE {' AND '.join(where)} "
                "ORDER BY created_at_ms DESC LIMIT 100"
            )
            with get_db() as conn:
                conn.execute("DELETE FROM reports WHERE expires_at_ms <= ?", (now_ms,))
                rows = conn.execute(sql, params).fetchall()
            self.send_json(200, {"reports": [dict(r) for r in rows]})
            return

        self.send_json(404, {"error": "Not found"})

    def do_POST(self):
        parsed = urlparse(self.path)
        if parsed.path == "/api/reports":
            length = int(self.headers.get("Content-Length", "0"))
            raw = self.rfile.read(length).decode("utf-8", errors="replace")
            try:
                payload = json.loads(raw)
            except json.JSONDecodeError:
                return self.send_json(400, {"error": "Invalid JSON"})

            category = str(payload.get("category", "")).strip()
            if category not in CATEGORY_TTL_HOURS:
                return self.send_json(400, {"error": "カテゴリが不正です。"})

            area = str(payload.get("area", "")).strip()
            if area not in ALLOWED_AREAS:
                return self.send_json(400, {"error": "地区を選択してください。"})

            status = str(payload.get("status", "")).strip()[:20]
            place_name = str(payload.get("place_name", "")).strip()[:20]
            note = str(payload.get("note", "")).strip()[:50]

            if not status or not place_name:
                return self.send_json(400, {"error": "必須項目を入力してください。"})

            note_err = validate_note_text(note)
            if note_err:
                return self.send_json(400, {"error": note_err})

            now_ms = int(time.time() * 1000)
            exp_ms = now_ms + CATEGORY_TTL_HOURS[category] * 3600 * 1000

            with get_db() as conn:
                cur = conn.execute(
                    """
                    INSERT INTO reports (category, status, area, place_name, note, created_at_ms, expires_at_ms)
                    VALUES (?, ?, ?, ?, ?, ?, ?)
                    """,
                    (category, status, area, place_name, note, now_ms, exp_ms),
                )
                row = conn.execute("SELECT * FROM reports WHERE id = ?", (cur.lastrowid,)).fetchone()
            return self.send_json(201, {"report": dict(row)})

        m = re.match(r"^/api/reports/(\d+)/(confirm|change)$", parsed.path)
        if m:
            rid, kind = int(m.group(1)), m.group(2)
            col = "confirm_count" if kind == "confirm" else "change_count"
            with get_db() as conn:
                conn.execute(f"UPDATE reports SET {col} = {col} + 1 WHERE id = ?", (rid,))
            return self.send_json(200, {"ok": True})

        self.send_json(404, {"error": "Not found"})


if __name__ == "__main__":
    init_db()
    ip = get_local_ip()
    print(f"Shelter Hub running locally:")
    print(f"  This PC: http://localhost:{PORT}")
    print(f"  Wi-Fi:   http://{ip}:{PORT}")
    ThreadingHTTPServer(("0.0.0.0", PORT), ShelterHandler).serve_forever()