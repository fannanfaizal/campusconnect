"""CampusConnect API - FastAPI + SQLite. Run: uvicorn main:app --reload"""
import asyncio, hashlib, hmac, io, json, os, re, secrets, sqlite3
from datetime import date, timedelta
from fastapi import Depends, FastAPI, File, Header, HTTPException, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import StreamingResponse
from pydantic import BaseModel

DB = "campus.db"
app = FastAPI(title="CampusConnect API")
app.add_middleware(CORSMiddleware, allow_origins=["*"], allow_methods=["*"], allow_headers=["*"])
SECRET = os.getenv("SECRET_KEY", "change-me-in-production")  # signs login tokens, so logins survive server restarts
notice_subscribers = set()


async def notify_notice_update():
    for queue in tuple(notice_subscribers):
        try:
            queue.put_nowait("update")
        except asyncio.QueueFull:
            pass


async def notice_update_events():
    queue = asyncio.Queue(maxsize=1)
    notice_subscribers.add(queue)
    try:
        yield "retry: 3000\n\n"
        while True:
            try:
                await asyncio.wait_for(queue.get(), timeout=20)
                yield "data: update\n\n"
            except asyncio.TimeoutError:
                yield ": keep-alive\n\n"
    finally:
        notice_subscribers.discard(queue)


def D(k):
    return (date.today() + timedelta(days=k)).isoformat()


def q(sql, args=(), one=False, write=False):
    with sqlite3.connect(DB) as c:
        c.row_factory = sqlite3.Row
        cur = c.execute(sql, args)
        if write:
            return cur.lastrowid
        rows = [dict(r) for r in cur.fetchall()]
    return (rows[0] if rows else None) if one else rows


def hpw(p, email):
    return hashlib.pbkdf2_hmac("sha256", p.encode(), email.encode(), 100000).hex()


def migrate():  # upgrades an existing campus.db without losing data
    for table, col in (("users", "year"), ("notices", "years")):
        if col not in [r["name"] for r in q(f"PRAGMA table_info({table})")]:
            q(f"ALTER TABLE {table} ADD COLUMN {col} TEXT DEFAULT 'All'", write=True)


def demo_users():
    if not q("SELECT 1 FROM users WHERE email='faculty@college.edu'"):
        q("INSERT INTO users(name,email,pw,stream,role,year) VALUES(?,?,?,?,?,?)", ("Faculty", "faculty@college.edu", hpw("faculty123", "faculty@college.edu"), "All", "faculty", "All"), write=True)
    q("UPDATE users SET year='3' WHERE email='student@college.edu' AND (year IS NULL OR year='All')", write=True)


def init():
    q("""CREATE TABLE IF NOT EXISTS users(id INTEGER PRIMARY KEY, name TEXT, email TEXT UNIQUE, pw TEXT, stream TEXT, role TEXT, year TEXT DEFAULT 'All')""", write=True)
    q("""CREATE TABLE IF NOT EXISTS clubs(id INTEGER PRIMARY KEY, name TEXT UNIQUE, grp TEXT, about TEXT)""", write=True)
    q("""CREATE TABLE IF NOT EXISTS notices(id INTEGER PRIMARY KEY, title TEXT, cat TEXT, streams TEXT, club TEXT, dept TEXT, date TEXT, time TEXT, venue TEXT, summary TEXT, status TEXT, source TEXT, updated INTEGER DEFAULT 0, years TEXT DEFAULT 'All')""", write=True)
    q("""CREATE TABLE IF NOT EXISTS complaints(id INTEGER PRIMARY KEY, user_id INTEGER, name TEXT, anon INTEGER, cat TEXT, subject TEXT, text TEXT, status TEXT, date TEXT)""", write=True)
    migrate()
    if q("SELECT 1 FROM users"):
        demo_users()
        return
    for n, e, p, s, r in [("Admin", "admin@college.edu", "admin123", "All", "admin"), ("Student", "student@college.edu", "student123", "CSE", "student")]:
        q("INSERT INTO users(name,email,pw,stream,role) VALUES(?,?,?,?,?)", (n, e, hpw(p, e), s, r), write=True)
    for c in [("Coding Club", "Tech", "Hackathons and coding contests."), ("Robotics Club", "Tech", "Robotics and design challenges."),
              ("Dance Club", "Cultural", "Dance performances and auditions."), ("Music Club", "Cultural", "Concerts and jam sessions."),
              ("Drama Club", "Cultural", "Stage and street plays."), ("Sports Club", "Sports", "Inter-department tournaments.")]:
        q("INSERT INTO clubs(name,grp,about) VALUES(?,?,?)", c, write=True)
    for n in [("TechNova 2026", "Event", "BCA,CSE", "Coding Club", "Computer Applications", D(10), "10:00 AM", "Main Auditorium", "Two-day tech fest with coding contest and expo."),
              ("CodeSprint Hackathon", "Event", "CSE,BCA", "Coding Club", "Computer Science", D(14), "9:30 AM", "Lab Block A", "24-hour hackathon for CSE and BCA students."),
              ("Mechanical Design Challenge", "Event", "Mechanical", "Robotics Club", "Mechanical", D(6), "2:00 PM", "Workshop Hall", "Design contest for Mechanical students."),
              ("Semester 5 Internal Exam Timetable", "Exam", "All", "General", "All Departments", D(3), "9:30 AM", "Classrooms", "Internal exams begin 9 Oct."),
              ("Library Book Return Notice", "Notice", "All", "General", "Library", D(2), "", "Central Library", "Return books before the semester break."),
              ("Onam Cultural Night", "Event", "All", "Music Club", "Music Club", D(20), "6:00 PM", "Open Stage", "Music, dance and drama performances."),
              ("Dance Club Auditions", "Event", "All", "Dance Club", "Dance Club", D(4), "3:00 PM", "Open Stage", "Auditions open to all streams."),
              ("Inter-Department Football Tournament", "Event", "All", "Sports Club", "Sports Club", D(8), "4:00 PM", "Main Ground", "Knockout tournament.")]:
        q("INSERT INTO notices(title,cat,streams,club,dept,date,time,venue,summary,status) VALUES(?,?,?,?,?,?,?,?,?,'published')", n, write=True)
    demo_users()


# ---------- auth ----------
def sign(uid):
    return hmac.new(SECRET.encode(), str(uid).encode(), hashlib.sha256).hexdigest()


def user(authorization: str = Header(None)):
    uid, _, sig = (authorization or "").replace("Bearer ", "").partition(".")
    if not uid.isdigit() or not hmac.compare_digest(sig.encode(), sign(uid).encode()):
        return None
    return q("SELECT id,name,email,stream,role,year FROM users WHERE id=?", (int(uid),), one=True)


def need_user(u=Depends(user)):
    if not u:
        raise HTTPException(401, "Login required")
    return u


def need_admin(u=Depends(need_user)):
    if u["role"] != "admin":
        raise HTTPException(403, "Admin only")
    return u


def need_staff(u=Depends(need_user)):  # admin or faculty may upload; only admin publishes
    if u["role"] not in ("admin", "faculty"):
        raise HTTPException(403, "Staff only")
    return u


class Signup(BaseModel):
    name: str
    email: str
    password: str
    stream: str
    year: str = "All"


class Login(BaseModel):
    email: str
    password: str


class Notice(BaseModel):
    title: str
    cat: str = "Notice"
    streams: str = "All"
    club: str = "General"
    dept: str = "General"
    date: str = ""
    time: str = ""
    venue: str = "TBA"
    summary: str = ""
    source: str | None = ""
    years: str = "All"


class Club(BaseModel):
    name: str
    grp: str
    about: str = ""


class Complaint(BaseModel):
    cat: str
    subject: str
    text: str
    anon: bool = False


class Text(BaseModel):
    text: str


class Status(BaseModel):
    status: str


def session(row):
    return {"token": f"{row['id']}.{sign(row['id'])}", "user": {k: row[k] for k in ("id", "name", "email", "stream", "role", "year")}}


@app.post("/api/signup")
def signup(b: Signup):
    e = b.email.strip().lower()
    if q("SELECT 1 FROM users WHERE email=?", (e,)):
        raise HTTPException(400, "Email already registered")
    q("INSERT INTO users(name,email,pw,stream,role) VALUES(?,?,?,?,'student')", (b.name, e, hpw(b.password, e), b.stream), write=True)
    q("UPDATE users SET year=? WHERE email=?", (b.year, e), write=True)
    return session(q("SELECT * FROM users WHERE email=?", (e,), one=True))


@app.post("/api/login")
def login(b: Login):
    e = b.email.strip().lower()
    row = q("SELECT * FROM users WHERE email=? AND pw=?", (e, hpw(b.password, e)), one=True)
    if not row:
        raise HTTPException(401, "Wrong email or password")
    return session(row)


@app.get("/api/me")
def me(u=Depends(need_user)):
    return u


# ---------- notices & clubs ----------
def with_group(rows):
    g = {c["name"]: c["grp"] for c in q("SELECT * FROM clubs")}
    for n in rows:
        n["group"] = g.get(n["club"], "College")
    return rows


def visible_to(u, n):
    if not u or u["role"] in ("admin", "faculty"):
        return True
    s, y = n["streams"].split(","), (n.get("years") or "All").split(",")
    mine = u.get("year") or "All"
    return ("All" in s or u["stream"] in s) and ("All" in y or mine == "All" or mine in y)  # stream AND academic year


@app.get("/api/notices")
def list_notices(u=Depends(user)):
    rows = with_group(q("SELECT * FROM notices WHERE status='published' ORDER BY date"))
    # stream filter: a CSE student never sees Mechanical-only notices
    return [n for n in rows if visible_to(u, n)]


@app.get("/api/notices/updates")
async def notice_updates():
    return StreamingResponse(
        notice_update_events(),
        media_type="text/event-stream",
        headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"},
    )


@app.get("/api/clubs")
def clubs():
    return q("SELECT * FROM clubs")


@app.post("/api/admin/clubs")
def add_club(b: Club, _=Depends(need_admin)):
    q("INSERT OR IGNORE INTO clubs(name,grp,about) VALUES(?,?,?)", (b.name, b.grp, b.about), write=True)
    return clubs()


@app.get("/api/admin/notices")
def admin_notices(_=Depends(need_admin)):
    return with_group(q("SELECT * FROM notices ORDER BY id DESC"))


@app.post("/api/admin/notices")
def add_notice(b: Notice, _=Depends(need_staff)):
    return {"id": q("INSERT INTO notices(title,cat,streams,club,dept,date,time,venue,summary,status,source,years) VALUES(?,?,?,?,?,?,?,?,?,'pending',?,?)",
                    (b.title, b.cat, b.streams or "All", b.club, b.dept, b.date, b.time, b.venue or "TBA", b.summary, b.source, b.years or "All"), write=True)}


@app.put("/api/admin/notices/{nid}")
async def edit_notice(nid: int, b: Notice, _=Depends(need_admin)):
    old = q("SELECT * FROM notices WHERE id=?", (nid,), one=True)
    if not old:
        raise HTTPException(404, "Not found")
    changed = old["status"] == "published" and (old["venue"], old["date"], old["time"]) != (b.venue, b.date, b.time)
    q("UPDATE notices SET title=?,cat=?,streams=?,club=?,dept=?,date=?,time=?,venue=?,summary=?,updated=?,years=? WHERE id=?",
      (b.title, b.cat, b.streams or "All", b.club, b.dept, b.date, b.time, b.venue or "TBA", b.summary, 1 if changed else old["updated"], b.years or "All", nid), write=True)
    await notify_notice_update()
    return {"ok": True}


@app.post("/api/admin/notices/{nid}/status")
async def set_status(nid: int, b: Status, _=Depends(need_admin)):
    q("UPDATE notices SET status=? WHERE id=?", (b.status, nid), write=True)
    await notify_notice_update()
    return {"ok": True}


@app.delete("/api/admin/notices/{nid}")
async def del_notice(nid: int, _=Depends(need_admin)):
    q("DELETE FROM notices WHERE id=?", (nid,), write=True)
    await notify_notice_update()
    return {"ok": True}


# ---------- extraction (rule-based), WhatsApp import, OCR ----------
MON = "jan feb mar apr may jun jul aug sep oct nov dec".split()
STREAMS = {"CSE": r"\bcse\b|computer science", "BCA": r"\bbca\b|computer applications", "ECE": r"\bece\b|electronics",
           "Mechanical": r"\bmech(anical)?\b", "Civil": r"\bcivil\b"}


def iso(y, m, d):
    y = int(y) + (2000 if int(y) < 100 else 0)
    return f"{y}-{int(m):02d}-{int(d):02d}"


MONTH = r"(jan(?:uary)?|feb(?:ruary)?|mar(?:ch)?|apr(?:il)?|may|june?|july?|aug(?:ust)?|sep(?:t(?:ember)?)?|oct(?:ober)?|nov(?:ember)?|dec(?:ember)?)\b"
EVENT = r"hackathon|ideathon|fest|contest|competition|challenge|prize|quiz|conference|symposium|tournament|cultural|sports|event|presents|auditions"
VENUE_WORDS = r"hall|auditorium|block|lab|campus|room|ground|stadium|centre|center|library|seminar|amphitheatre|studio|arena"


def mon_no(s):
    return MON.index(s[:3].lower()) + 1


def find_date(t):
    m = re.search(r"\b(\d{4})-(\d{1,2})-(\d{1,2})\b", t)
    if m:
        return iso(m[1], m[2], m[3])
    m = re.search(r"(\d{1,2})[/\-.](\d{1,2})[/\-.](\d{2,4})", t)
    if m:
        return iso(m[3], m[2], m[1])
    m = re.search(r"\b(\d{1,2})\s*(?:st|nd|rd|th)?\s*(?:of\s+)?" + MONTH + r"\.?,?\s*(\d{4})?", t, re.I)
    if m:
        return iso(m[3] or date.today().year, mon_no(m[2]), m[1])
    m = re.search(r"\b" + MONTH + r"\.?\s+(\d{1,2})\b\s*(?:st|nd|rd|th)?(?:,?\s*(\d{4}))?", t, re.I)
    if m:
        return iso(m[3] or date.today().year, mon_no(m[1]), m[2])
    return ""


def find_time(t):
    m = re.search(r"\b(\d{1,2})(?:[:.](\d{2}))?\s*(am|pm)\b", t, re.I)
    if m:
        return f"{int(m[1])}:{m[2] or '00'} {m[3].upper()}"
    m = re.search(r"\b([01]?\d|2[0-3]):([0-5]\d)\b", t)  # 24-hour, e.g. 14:00
    if m:
        hh = int(m[1])
        return f"{(hh % 12) or 12}:{m[2]} {'PM' if hh >= 12 else 'AM'}"
    return ""


def find_venue(lines, t):
    m = re.search(r"(?i)\b(?:venue|location|place|where)\s*[:\-\u2013]\s*([^\n.|]+)", t)  # "Venue: Lab Block A"
    if m:
        return m[1].strip()
    for i, l in enumerate(lines):  # label alone on a line, venue on the next
        if re.fullmatch(r"(?i)\W*(venue|location|place|where)\W*", l) and i + 1 < len(lines):
            return lines[i + 1].strip(" :-")
    for l in lines:
        if len(l) <= 60 and re.search(r"(?i)\b(" + VENUE_WORDS + r")\b", l) and not re.search(r"(?i)present|school of|university|institute", l):
            return re.sub(r"(?i)^\W*(at|in|@)\s+", "", l).strip()
    m = re.search(r"(?i)\b(?:at|@)\s+((?:the\s+)?[a-z][^\n|;]{2,50})", t)
    return m[1].strip() if m and not re.match(r"(?i)\d|am\b|pm\b", m[1]) else ""


def clean_title(s):
    s = re.sub(r"(?i)^\W*(?:title|event|subject|topic)\s*[:\-]\s*", "", s)  # "Title: ..." label
    qm = re.search(r"[\"\u201c](.+?)[\"\u201d]", s)  # text inside quotes
    if qm:
        s = qm[1]
    pm = re.search(r"(?i)\bpresents\b\s*[:\-]?\s*(.+)", s)  # "<Organiser> presents <Title>"
    if pm:
        s = pm[1]
    return s.strip(" \"'\u201c\u201d")[:90]


def find_title(lines):
    return clean_title(_find_title(lines))


def _find_title(lines):
    for i, l in enumerate(lines):
        if re.search(r"(?i)\bpresent(s|ing)?\b\W*$", l) and i + 1 < len(lines):  # "<Organiser> PRESENTS" -> title follows
            title = lines[i + 1]
            if i + 2 < len(lines) and ":" not in lines[i + 2] and len(lines[i + 2]) <= 40 and len(title) <= 40:
                title += " " + lines[i + 2]  # two-line titles, e.g. CODESPRINT / HACKATHON 2026
            return re.split(r"\.\s| \| ", title)[0][:90]
    for l in lines[:8]:
        if len(l) > 6 and re.search(r"(?i)" + EVENT + r"|workshop|seminar|webinar|exam|lecture|training|orientation", l) \
                and not re.search(r"(?i)deadline|submi|for more", l):
            return re.split(r"\.\s| \| ", l)[0][:90]
    return re.split(r"\.\s| \| ", lines[0])[0][:90] if lines else ""


YEARS = {"1": r"\b(1st|first)[- ]?years?\b|\bfreshers?\b", "2": r"\b(2nd|second)[- ]?years?\b", "3": r"\b(3rd|third)[- ]?years?\b", "4": r"\b(4th|fourth|final)[- ]?years?\b"}
KEYS = ("title", "cat", "date", "time", "venue", "streams", "years", "summary")


def find_years(t):
    return ",".join(k for k, pat in YEARS.items() if re.search(pat, t, re.I)) or "All"


def summarize_rules(t):  # extractive summary: first two meaningful sentences
    sents = [s.strip() for s in re.split(r"(?<=[.!?])\s+|\n", t) if len(s.strip()) > 25]
    sents = [s for s in sents if not re.match(r"(?i)(date|time|venue|location)\s*[:\-]", s)]
    sents = [s for s in sents if s.endswith(".")] or sents  # full sentences beat headings
    return (" ".join(sents[:2]) or t.strip())[:240]


def ai_extract(text):  # LLM extraction; returns None (-> rule-based) if no API key or a bad reply
    out = llm('Extract college announcement details. Reply with JSON only: {"title","cat" (Event|Exam|Deadline|Workshop|Notice),"date" (YYYY-MM-DD or ""),"time" (like 9:30 AM or ""),"venue","streams" (comma list of CSE,BCA,ECE,Mechanical,Civil or All),"years" (comma list of 1-4 or All),"summary" (at most 2 short sentences)}.',
              f"Today is {date.today()}.\n\n{text[:4000]}")
    try:
        d = json.loads(re.search(r"\{.*\}", out, re.S)[0])
    except Exception:
        return None
    base = extract(text)
    r = {**base, **{k: str(v) for k, v in d.items() if k in KEYS and v not in (None, "")}}
    if r["cat"] not in ("Event", "Exam", "Deadline", "Workshop", "Notice"):
        r["cat"] = base["cat"]
    return r


def smart_extract(text):
    return ai_extract(text) or extract(text)


def extract(t):
    t = re.sub(r"(?i)\b([ap])\.\s?m\b\.?", lambda m: m[1].lower() + "m", t)  # A.M. -> am
    lines = [re.sub(r"\s+", " ", x).strip() for x in t.splitlines() if len(x.strip()) > 1]
    venue = find_venue(lines, t)
    body = t.replace(venue, "") if venue else t
    cat = ("Exam" if re.search(r"(?i)exam|timetable", body) else "Event" if re.search(r"(?i)" + EVENT, body)
           else "Workshop" if re.search(r"(?i)workshop|seminar|webinar|lecture|training", body)
           else "Deadline" if re.search(r"(?i)deadline|submi|last date", body) else "Notice")
    # streams only from audience lines ("for CSE students"), not from the organiser's name
    aud = " ".join(x for x in lines if re.search(r"(?i)\b(for|open to|eligible|students?|participants?)\b", x))
    st = [s for s, pat in STREAMS.items() if re.search(pat, aud, re.I)]
    return dict(title=find_title(lines), cat=cat, streams=",".join(st) or "All", date=find_date(t), time=find_time(t),
                venue=venue[:80], summary=summarize_rules(t), years=find_years(t))


WA = re.compile(r"^\[?(\d{1,4}[/.\-]\d{1,2}[/.\-]\d{1,4}),?\s+([^\]\-\u2013]*?)\s*[\]\-\u2013]\s*([^:]+?):\s*(.*)$")  # Android + iPhone exports


def parse_chat(t):
    t = re.sub(r"[\u200e\u200f\u202a-\u202e]", "", t).replace("\u202f", " ").replace("\u00a0", " ")  # hidden characters WhatsApp adds
    out = []
    for line in t.splitlines():
        m = WA.match(line.strip())
        if m:
            out.append({"who": m[3], "text": m[4]})
        elif out and line.strip():
            out[-1]["text"] += "\n" + line
    return out


def guess_club(t):
    for c in q("SELECT name FROM clubs"):
        if c["name"].lower() in t.lower():
            return c["name"]
    return "General"


@app.post("/api/admin/extract")
def extract_api(b: Text, _=Depends(need_staff)):
    return smart_extract(b.text) | {"club": guess_club(b.text)}


@app.post("/api/admin/import-whatsapp")
def import_wa(b: Text, _=Depends(need_staff)):
    added = 0
    for m in parse_chat(b.text):
        t = m["text"]
        if len(t) > 30 and "omitted" not in t.lower():
            d = extract(t)
            if d["date"] or d["time"] or re.search(r"(?i)exam|deadline|workshop|hackathon|event|fest", t):
                q("INSERT INTO notices(title,cat,streams,club,dept,date,time,venue,summary,status,source,years) VALUES(?,?,?,?,?,?,?,?,?,'pending','WhatsApp',?)",
                  (d["title"], d["cat"], d["streams"], guess_club(t), "General" if m["who"].strip().lower() == "you" else m["who"], d["date"], d["time"], d["venue"] or "TBA", d["summary"], d["years"]), write=True)
                added += 1
    return {"added": added}


@app.post("/api/admin/ocr")
async def ocr(file: UploadFile = File(...), _=Depends(need_staff)):
    try:
        import pytesseract
        from PIL import Image, ImageOps, ImageStat
        import shutil
        places = [os.getenv("TESSERACT_CMD"), shutil.which("tesseract"), r"C:\Program Files\Tesseract-OCR\tesseract.exe",
                  r"C:\Program Files (x86)\Tesseract-OCR\tesseract.exe", os.path.expandvars(r"%LOCALAPPDATA%\Programs\Tesseract-OCR\tesseract.exe")]
        found = next((x for x in places if x and os.path.exists(x)), None)
        if found:
            pytesseract.pytesseract.tesseract_cmd = found
        img = ImageOps.autocontrast(Image.open(io.BytesIO(await file.read())).convert("L"))
        if ImageStat.Stat(img).mean[0] < 110:  # light text on a dark poster
            img = ImageOps.invert(img)
        if img.width < 1600:
            img = img.resize((img.width * 2, img.height * 2))
        text = pytesseract.image_to_string(img)
    except Exception as e:
        raise HTTPException(500, f"OCR failed ({e}). Install the Tesseract engine and pytesseract.")
    return smart_extract(text) | {"raw": text, "club": guess_club(text)}


@app.post("/api/admin/pdf")
async def pdf_upload(file: UploadFile = File(...), _=Depends(need_staff)):
    try:
        from pypdf import PdfReader
        text = "\n".join((pg.extract_text() or "") for pg in PdfReader(io.BytesIO(await file.read())).pages)
    except Exception as e:
        raise HTTPException(500, f"Could not read the PDF ({e}).")
    if not text.strip():
        raise HTTPException(400, "No text found in this PDF. If it is a scan, upload it as an image so OCR can read it.")
    return smart_extract(text) | {"raw": text, "club": guess_club(text)}


# ---------- chatbot: retrieve relevant notices, then generate the answer (RAG) ----------
STOP = set("the and for what when where which who any about there tell give show does are is of to in on me my".split())


def llm(system, user_msg, tokens=400):
    """Calls the Claude API. Needs ANTHROPIC_API_KEY; returns None without it so the rule-based paths take over."""
    key = os.getenv("ANTHROPIC_API_KEY")
    if not key:
        return None
    try:
        import anthropic
        r = anthropic.Anthropic(api_key=key).messages.create(model=os.getenv("CLAUDE_MODEL", "claude-sonnet-5-5"), max_tokens=tokens,
                                                            system=system, messages=[{"role": "user", "content": user_msg}])
        return r.content[0].text
    except Exception:
        return None


def llm_answer(question, notes):
    ctx = "\n".join(f"- {n['title']} | {n['cat']} | {n['date']} {n['time']} | {n['venue']} | for {n['streams']} (years {n.get('years', 'All')}) | {n['summary']}" for n in notes)
    return llm("You are a college assistant. Answer only from the announcements provided. If the answer is not there, say so briefly.",
               f"Announcements:\n{ctx}\n\nQuestion: {question}", 300)


@app.post("/api/chat")
def chat(b: Text, u=Depends(user)):
    words = [w for w in re.findall(r"[a-z]+", b.text.lower()) if w not in STOP and len(w) > 2]
    scored = []
    for n in list_notices(u):  # already limited to what this student may see
        hay = " ".join(str(n[k]) for k in ("title", "cat", "summary", "dept", "venue", "streams", "club")).lower()
        k = sum(1 for w in words if w.rstrip("s") in hay)
        if k:
            scored.append((k, n))
    if not scored:
        return {"answer": "I couldn't find that in the college data yet. Try asking about events, exams, deadlines or workshops."}
    top = [n for _, n in sorted(scored, key=lambda x: -x[0])[:5]]  # 1) retrieve
    ans = llm_answer(b.text, top)  # 2) generate from the retrieved notices
    if ans:
        return {"answer": ans}
    return {"answer": "\n\n".join(f"{n['title']}\n{n['date'] or 'date TBA'} {n['time']} - {n['venue']}".replace("  ", " ") for n in top[:3])}


# ---------- personalized notifications ----------
@app.get("/api/notifications")
def notifications(u=Depends(need_user)):
    today, soon = D(0), D(7)
    out = []
    for n in list_notices(u):  # already filtered by the student's stream
        if n["updated"]:
            out.append({"id": n["id"], "kind": "Updated", "text": f"{n['title']}: details changed - now {n['date']} {n['time']} at {n['venue']}"})
        elif today <= n["date"] <= soon:
            out.append({"id": n["id"], "kind": "Soon", "text": f"{n['title']} on {n['date']} {n['time']} at {n['venue']}"})
    return out


# ---------- complaints ----------
@app.post("/api/complaints")
def add_complaint(b: Complaint, u=Depends(need_user)):
    q("INSERT INTO complaints(user_id,name,anon,cat,subject,text,status,date) VALUES(?,?,?,?,?,?,'Open',?)",
      (u["id"], u["name"], int(b.anon), b.cat, b.subject, b.text, date.today().isoformat()), write=True)
    return {"ok": True}


@app.get("/api/complaints")
def list_complaints(u=Depends(need_user)):
    if u["role"] == "admin":
        rows = q("SELECT * FROM complaints ORDER BY id DESC")
        for r in rows:
            r["name"] = "Anonymous" if r["anon"] else r["name"]  # admin never sees anonymous names
        return rows
    return q("SELECT * FROM complaints WHERE user_id=? ORDER BY id DESC", (u["id"],))


@app.put("/api/admin/complaints/{cid}")
def set_complaint(cid: int, b: Status, _=Depends(need_admin)):
    q("UPDATE complaints SET status=? WHERE id=?", (b.status, cid), write=True)
    return {"ok": True}


init()
