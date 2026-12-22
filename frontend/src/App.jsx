import { useEffect, useRef, useState } from "react";
import { API_BASE, api, setToken } from "./api.js";

const CATS = ["Event", "Exam", "Deadline", "Workshop", "Notice"];
const EMPTY = { title: "", cat: "Event", date: "", time: "", venue: "", streams: "All", years: "All", club: "General", dept: "General", summary: "" };
const label = (g) => (g === "College" ? "College-wide" : g);

function Card({ n, children, showSource = true }) {
  return (
    <div className={"card cat-" + n.cat.toLowerCase()}>
      <span className={"tag t-" + n.cat.toLowerCase()}>{n.cat}</span>
      {n.club !== "General" && <span className="tag t-club">{n.club}</span>}
      {n.updated ? <span className="tag t-ok">Updated</span> : null}
      {n.status === "pending" && <span className="tag t-warn">Pending review</span>}
      {showSource && n.source && <span className="tag">via {n.source}</span>}
      <span className="tag">For: {n.streams.split(",").join(", ")}{n.years && n.years !== "All" ? ` · Year ${n.years.split(",").join(", ")}` : ""}</span>
      <h2 style={{ marginTop: 6 }}>{n.title}</h2>
      <div>{n.summary}</div>
      <div className="meta">{n.date ? `${n.date}${n.time ? " at " + n.time : ""}` : "Date not detected"} · {n.venue} · {n.dept}</div>
      {children}
    </div>
  );
}

function Announcements({ clubs }) {
  const [list, setList] = useState([]);
  const [group, setGroup] = useState("");
  const [club, setClub] = useState("");
  const [q, setQ] = useState("");
  useEffect(() => {
    const load = () => api("/notices").then(setList);
    const refreshWhenVisible = () => {
      if (document.visibilityState === "visible") load();
    };
    load();
    const updates = new EventSource(`${API_BASE}/notices/updates`);
    updates.onopen = load;
    updates.onmessage = load;
    window.addEventListener("focus", refreshWhenVisible);
    document.addEventListener("visibilitychange", refreshWhenVisible);
    return () => {
      updates.close();
      window.removeEventListener("focus", refreshWhenVisible);
      document.removeEventListener("visibilitychange", refreshWhenVisible);
    };
  }, []);
  const groups = [...new Set(clubs.map((c) => c.grp)), "College"];
  const shown = list.filter((n) => (!group || n.group === group) && (!club || n.club === club) && (n.title + n.summary + n.venue).toLowerCase().includes(q.toLowerCase()));
  return (
    <div className="grid">
      <div>
        <h2>{group ? label(group) : "All announcements"}</h2>
        {group && group !== "College" && (
          <div className="chips">
            <button className={!club ? "on" : ""} onClick={() => setClub("")}>All clubs</button>
            {clubs.filter((c) => c.grp === group).map((c) => (
              <button key={c.id} className={club === c.name ? "on" : ""} onClick={() => setClub(c.name)}>{c.name}</button>
            ))}
          </div>
        )}
        <input type="search" placeholder="Search announcements…" value={q} onChange={(e) => setQ(e.target.value)} style={{ marginBottom: 12 }} />
        {shown.map((n) => <Card key={n.id} n={n} showSource={false} />)}
        {!shown.length && <div className="card empty">No announcements here yet.</div>}
      </div>
      <aside className="side">
        <div className="card">
          <h2>Clubs</h2>
          {["", ...groups].map((g) => (
            <button key={g} className={"btn g side-btn" + (group === g ? " on" : "")} onClick={() => { setGroup(g); setClub(""); }}>
              <span><i className={"dot g-" + (g || "all").toLowerCase()} />{g ? label(g) : "All announcements"}</span>
              <span>{list.filter((n) => !g || n.group === g).length}</span>
            </button>
          ))}
        </div>
      </aside>
    </div>
  );
}

function BotIcon({ size = 28 }) {
  return (
    <svg width={size} height={size} viewBox="0 0 32 32" fill="none" aria-hidden="true">
      <line x1="16" y1="3.5" x2="16" y2="8" stroke="currentColor" strokeWidth="2" strokeLinecap="round" />
      <circle cx="16" cy="3.2" r="1.9" fill="currentColor" />
      <rect x="5" y="8" width="22" height="17" rx="6" fill="currentColor" />
      <rect x="1.5" y="13" width="2.5" height="6" rx="1.2" fill="currentColor" />
      <rect x="28" y="13" width="2.5" height="6" rx="1.2" fill="currentColor" />
      <circle cx="12" cy="16" r="2.6" fill="var(--primary)" />
      <circle cx="20" cy="16" r="2.6" fill="var(--primary)" />
      <rect x="12" y="20.4" width="8" height="1.8" rx=".9" fill="var(--primary)" />
    </svg>
  );
}

function ChatWidget({ open, setOpen }) {
  const [msgs, setMsgs] = useState([{ me: false, t: "Hi! I'm the CampusConnect assistant. Ask me about events, exams, deadlines or workshops." }]);
  const [text, setText] = useState("");
  const [busy, setBusy] = useState(false);
  const end = useRef();
  useEffect(() => { end.current?.scrollIntoView(); }, [msgs, open, busy]);
  const send = async (t = text) => {
    if (!t.trim() || busy) return;
    setText("");
    setBusy(true);
    setMsgs((m) => [...m, { me: true, t }]);
    try {
      const r = await api("/chat", "POST", { text: t });
      setMsgs((m) => [...m, { me: false, t: r.answer }]);
    } catch (e) {
      setMsgs((m) => [...m, { me: false, t: "Sorry, I couldn't reach the server. Please try again." }]);
    }
    setBusy(false);
  };
  return (
    <>
      {open && (
        <div className="widget">
          <div className="widget-head">
            <span className="bot-badge"><BotIcon size={24} /></span>
            <div><b>College Assistant</b><small>Ask about any campus activity</small></div>
            <button className="x" onClick={() => setOpen(false)} aria-label="Close chat">&times;</button>
          </div>
          <div className="chat">
            {msgs.map((m, i) => <div key={i} className={"b" + (m.me ? " me" : "")}>{m.t}</div>)}
            {busy && <div className="b typing"><i /><i /><i /></div>}
            <div ref={end} />
          </div>
          <div className="chips" style={{ padding: "0 12px" }}>
            {["When is the hackathon?", "What exams are coming up?", "Where is the football match?"].map((s) => <button key={s} onClick={() => send(s)}>{s}</button>)}
          </div>
          <div className="widget-input">
            <input value={text} placeholder="Type your question…" onChange={(e) => setText(e.target.value)} onKeyDown={(e) => e.key === "Enter" && send()} />
            <button className="btn" onClick={() => send()}>Send</button>
          </div>
        </div>
      )}
      <button className="fab" onClick={() => setOpen(!open)} aria-label="Open chat assistant" title="Ask the assistant">
        {open ? <span style={{ fontSize: 26, lineHeight: 1 }}>&times;</span> : <BotIcon />}
      </button>
    </>
  );
}

function Complaints({ user, setView }) {
  const [list, setList] = useState([]);
  const [f, setF] = useState({ cat: "Academic", subject: "", text: "", anon: false });
  const [msg, setMsg] = useState("");
  const admin = user?.role === "admin";
  const load = () => user && api("/complaints").then(setList);
  useEffect(() => { load(); }, [user]);
  if (!user) return <div className="card">Please <a href="#" onClick={(e) => { e.preventDefault(); setView("login"); }}>log in</a> to submit or track a complaint.</div>;
  const submit = async (e) => {
    e.preventDefault();
    await api("/complaints", "POST", f);
    setF({ ...f, subject: "", text: "" });
    setMsg("Complaint submitted.");
    load();
  };
  const cards = list.map((c) => (
    <div className="card" key={c.id}>
      <span className="tag">{c.cat}</span><span className={"tag st-" + c.status.replace(" ", "").toLowerCase()}>{c.status}</span>
      <h2 style={{ marginTop: 6 }}>{c.subject}</h2><div>{c.text}</div>
      <div className="meta">{admin ? c.name + " · " : ""}{c.date}{c.anon && !admin ? " · submitted anonymously" : ""}</div>
      {admin && (
        <select style={{ marginTop: 8, width: "auto" }} value={c.status} onChange={(e) => api(`/admin/complaints/${c.id}`, "PUT", { status: e.target.value }).then(load)}>
          {["Open", "In review", "Resolved"].map((s) => <option key={s}>{s}</option>)}
        </select>
      )}
    </div>
  ));
  if (admin) return <><h2>Complaints ({list.length})</h2>{cards}{!list.length && <div className="card empty">No complaints yet.</div>}</>;
  return (
    <div className="grid">
      <div><h2>Your complaints</h2>{cards}{!list.length && <div className="card empty">No complaints submitted.</div>}</div>
      <aside>
        <form className="card" onSubmit={submit}>
          <h2>Complaint box</h2>
          <label>Category<select value={f.cat} onChange={(e) => setF({ ...f, cat: e.target.value })}>{["Academic", "Facilities", "Hostel", "Canteen", "Other"].map((c) => <option key={c}>{c}</option>)}</select></label>
          <label>Subject<input required value={f.subject} onChange={(e) => setF({ ...f, subject: e.target.value })} /></label>
          <label>Details<textarea required rows="4" value={f.text} onChange={(e) => setF({ ...f, text: e.target.value })} /></label>
          <label className="check"><input type="checkbox" checked={f.anon} onChange={(e) => setF({ ...f, anon: e.target.checked })} /> Submit anonymously</label>
          <button className="btn" style={{ width: "100%", marginTop: 12 }}>Submit</button>
          {msg && <div className="meta">{msg}</div>}
        </form>
      </aside>
    </div>
  );
}

function Login({ onLogin }) {
  const [signup, setSignup] = useState(false);
  const [f, setF] = useState({ name: "", email: "", password: "", stream: "CSE", year: "1" });
  const [err, setErr] = useState("");
  const b = (k) => ({ value: f[k], onChange: (e) => setF({ ...f, [k]: e.target.value }) });
  const submit = async (e) => {
    e.preventDefault();
    try { onLogin(await api(signup ? "/signup" : "/login", "POST", f)); } catch (x) { setErr(x.message); }
  };
  return (
    <form className="card" style={{ maxWidth: 420, margin: "0 auto" }} onSubmit={submit}>
      <h2>{signup ? "Create student account" : "Login"}</h2>
      {signup && <label>Full name<input required {...b("name")} /></label>}
      <label>Email<input type="email" required {...b("email")} /></label>
      <label>Password<input type="password" required {...b("password")} /></label>
      {signup && <label>Stream<select {...b("stream")}>{["BCA", "CSE", "ECE", "Mechanical", "Civil"].map((s) => <option key={s}>{s}</option>)}</select></label>}
      {signup && <label>Academic year<select {...b("year")}>{["1", "2", "3", "4"].map((y) => <option key={y} value={y}>Year {y}</option>)}</select></label>}
      {err && <div className="meta">{err}</div>}
      <button className="btn" style={{ width: "100%", marginTop: 14 }}>{signup ? "Sign up" : "Log in"}</button>
      <div className="meta">{signup ? "Have an account?" : "New here?"} <a href="#" onClick={(e) => { e.preventDefault(); setSignup(!signup); setErr(""); }}>{signup ? "Log in" : "Sign up"}</a></div>
    </form>
  );
}

function NoticeForm({ n, setN, clubs, onSubmit, text, onCancel }) {
  const b = (k) => ({ value: n[k] ?? "", onChange: (e) => setN({ ...n, [k]: e.target.value }) });
  return (
    <form className="card" onSubmit={(e) => { e.preventDefault(); onSubmit(); }}>
      <label>Title<input required {...b("title")} /></label>
      <label>Category<select {...b("cat")}>{CATS.map((c) => <option key={c}>{c}</option>)}</select></label>
      <label>Date<input type="date" {...b("date")} /></label>
      <label>Time<input {...b("time")} /></label>
      <label>Venue<input {...b("venue")} /></label>
      <label>Streams (comma separated, or All)<input {...b("streams")} /></label>
      <label>Academic years (1-4, comma separated, or All)<input {...b("years")} /></label>
      <label>Club<select {...b("club")}>{["General", ...clubs.map((c) => c.name)].map((c) => <option key={c}>{c}</option>)}</select></label>
      <label>Details<textarea rows="3" {...b("summary")} /></label>
      <div className="row" style={{ marginTop: 12 }}>
        <button className="btn">{text}</button>
        {onCancel && <button type="button" className="btn g" onClick={onCancel}>Cancel</button>}
      </div>
    </form>
  );
}

function Admin({ clubs }) {
  const [list, setList] = useState([]);
  const [edit, setEdit] = useState(null);
  const load = () => api("/admin/notices").then(setList);
  useEffect(() => { load(); }, []);
  const act = (p, m, b) => api(p, m, b).then(load);
  return (
    <>
      {edit && <NoticeForm n={edit} setN={setEdit} clubs={clubs} text="Save changes" onCancel={() => setEdit(null)} onSubmit={async () => { await api(`/admin/notices/${edit.id}`, "PUT", edit); setEdit(null); load(); }} />}
      <h2>Notices ({list.length})</h2>
      {list.map((n) => (
        <Card key={n.id} n={n}>
          <div className="row" style={{ marginTop: 10 }}>
            {n.status === "pending"
              ? <button className="btn s" onClick={() => act(`/admin/notices/${n.id}/status`, "POST", { status: "published" })}>Approve &amp; publish</button>
              : <button className="btn s g" onClick={() => act(`/admin/notices/${n.id}/status`, "POST", { status: "pending" })}>Unpublish</button>}
            <button className="btn s g" onClick={() => { setEdit(n); window.scrollTo(0, 0); }}>Edit</button>
            <button className="btn s g" onClick={() => act(`/admin/notices/${n.id}`, "DELETE")}>Delete</button>
          </div>
        </Card>
      ))}
    </>
  );
}

const SAMPLE = (() => {
  const f = (k) => { const d = new Date(Date.now() + k * 864e5); return `${String(d.getDate()).padStart(2, "0")}/${String(d.getMonth() + 1).padStart(2, "0")}/${d.getFullYear()}`; };
  return `12/10/2026, 9:15 am - HOD CSE: Hackathon CodeSprint for CSE & BCA students on ${f(10)} at 9:30 AM. Venue: Lab Block A\n12/10/2026, 10:02 am - Rahul: ok thanks sir\n13/10/2026, 8:00 am - Exam Cell: Lab exam timetable released, exam starts ${f(15)} at 10:00 AM. Venue: Respective labs`;
})();

function Import({ clubs, go, admin }) {
  const [wa, setWa] = useState("");
  const [txt, setTxt] = useState("");
  const [draft, setDraft] = useState(null);
  const [msg, setMsg] = useState("");
  useEffect(() => { if (msg) window.scrollTo(0, 0); }, [msg]);
  const run = async (fn) => { try { await fn(); } catch (e) { setMsg(e.message); } };
  return (
    <div className="grid">
      <div>
        {msg && <div className="card">{msg}</div>}
        <div className="card">
          <h2>Import from WhatsApp</h2>
          <div className="meta">WhatsApp group → Export chat (without media), then upload the .txt or paste it.</div>
          <input type="file" accept=".txt" onChange={(e) => e.target.files[0]?.text().then(setWa)} />
          <textarea rows="5" value={wa} onChange={(e) => setWa(e.target.value)} style={{ marginTop: 8 }} />
          <button className="btn" style={{ marginTop: 8 }} onClick={() => run(async () => { const r = await api("/admin/import-whatsapp", "POST", { text: wa }); if (r.added) { if (admin) go("admin"); else setMsg(r.added + " draft(s) sent for admin review."); } else setMsg("No announcements detected. Each message needs a date or time (for example 25/10/2026 at 9:30 AM) or words like exam, hackathon or workshop."); })}>Import notices</button>
          <button className="btn g" style={{ marginTop: 8, marginLeft: 8 }} onClick={() => setWa(SAMPLE)}>Load sample chat</button>
        </div>
        <div className="card">
          <h2>Detect details from a poster, PDF or text</h2>
          <input type="file" accept="image/*,.pdf" onChange={(e) => run(async () => { const f = new FormData(); f.append("file", e.target.files[0]); const r = await api(e.target.files[0].name.toLowerCase().endsWith(".pdf") ? "/admin/pdf" : "/admin/ocr", "POST", f); setTxt(r.raw); setDraft({ ...EMPTY, ...r }); })} />
          <label>Or paste text</label>
          <textarea rows="4" value={txt} onChange={(e) => setTxt(e.target.value)} />
          <button className="btn" style={{ marginTop: 8 }} onClick={() => run(async () => setDraft({ ...EMPTY, ...(await api("/admin/extract", "POST", { text: txt })) }))}>Extract details</button>
        </div>
      </div>
      <aside>
        {draft
          ? <NoticeForm n={draft} setN={setDraft} clubs={clubs} text="Save as draft" onSubmit={() => run(async () => { await api("/admin/notices", "POST", { ...draft, source: "OCR/Text" }); setDraft(null); setMsg("Saved as draft. Review it in Admin."); })} />
          : <div className="card empty">Detected date, time, venue and stream appear here.</div>}
      </aside>
    </div>
  );
}

function ClubsAdmin({ clubs, setClubs }) {
  const [f, setF] = useState({ name: "", grp: "Tech", about: "" });
  return (
    <div className="grid">
      <div>{clubs.map((c) => <div className="card" key={c.id}><span className="tag">{c.grp}</span><h2 style={{ marginTop: 6 }}>{c.name}</h2><div>{c.about}</div></div>)}</div>
      <aside>
        <form className="card" onSubmit={async (e) => { e.preventDefault(); setClubs(await api("/admin/clubs", "POST", f)); setF({ ...f, name: "", about: "" }); }}>
          <h2>Add club</h2>
          <label>Name<input required value={f.name} onChange={(e) => setF({ ...f, name: e.target.value })} /></label>
          <label>Group<select value={f.grp} onChange={(e) => setF({ ...f, grp: e.target.value })}>{["Tech", "Cultural", "Sports", "Academic", "Social"].map((g) => <option key={g}>{g}</option>)}</select></label>
          <label>About<textarea rows="3" value={f.about} onChange={(e) => setF({ ...f, about: e.target.value })} /></label>
          <button className="btn" style={{ width: "100%", marginTop: 12 }}>Add club</button>
        </form>
      </aside>
    </div>
  );
}

function Notifications() {
  const [l, setL] = useState([]);
  useEffect(() => { api("/notifications").then(setL); }, []);
  return (
    <>
      <h2>Notifications</h2>
      {l.map((n) => <div className="card" key={n.id}><span className="tag">{n.kind === "Soon" ? "Upcoming" : "Updated"}</span> {n.text}</div>)}
      {!l.length && <div className="card empty">Nothing new for your stream.</div>}
    </>
  );
}

const ICONS = {
  doc: <><path d="M14 2H6a2 2 0 0 0-2 2v16a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V8z" /><polyline points="14 2 14 8 20 8" /><line x1="16" y1="13" x2="8" y2="13" /><line x1="16" y1="17" x2="8" y2="17" /></>,
  users: <><path d="M17 21v-2a4 4 0 0 0-4-4H5a4 4 0 0 0-4 4v2" /><circle cx="9" cy="7" r="4" /><path d="M23 21v-2a4 4 0 0 0-3-3.87" /><path d="M16 3.13a4 4 0 0 1 0 7.75" /></>,
  chat: <path d="M21 11.5a8.38 8.38 0 0 1-.9 3.8 8.5 8.5 0 0 1-7.6 4.7 8.38 8.38 0 0 1-3.8-.9L3 21l1.9-5.7a8.38 8.38 0 0 1-.9-3.8 8.5 8.5 0 0 1 4.7-7.6 8.38 8.38 0 0 1 3.8-.9h.5a8.48 8.48 0 0 1 8 8v.5z" />,
  edit: <><path d="M12 20h9" /><path d="M16.5 3.5a2.121 2.121 0 0 1 3 3L7 19l-4 1 1-4L16.5 3.5z" /></>,
  bell: <><path d="M18 8a6 6 0 0 0-12 0c0 7-3 9-3 9h18s-3-2-3-9" /><path d="M13.73 21a2 2 0 0 1-3.46 0" /></>,
};
function Icon({ name }) {
  return <svg width="22" height="22" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.7" strokeLinecap="round" strokeLinejoin="round">{ICONS[name]}</svg>;
}

function Home({ user, clubs, setView, openChat }) {
  const [list, setList] = useState([]);
  useEffect(() => { api("/notices").then(setList); }, []);
  const today = new Date().toISOString().slice(0, 10);
  const soon = list.filter((n) => n.date >= today).slice(0, 3);
  const go = (t) => (t === "chat" ? openChat() : t === "notifications" && !user ? setView("login") : setView(t));
  const features = [
    ["doc", "Announcements", "Every notice in one place, filtered for your stream.", "announcements"],
    ["users", "Clubs & groups", "Tech, Cultural and Sports announcements, grouped by club.", "announcements"],
    ["chat", "AI assistant", "Ask about events, exams and deadlines in plain language.", "chat"],
    ["edit", "Complaint box", "Raise a complaint, even anonymously, and track its status.", "complaints"],
    ["bell", "Notifications", "Upcoming events and venue changes for your stream.", "notifications"],
  ];
  return (
    <>
      <section className="hero">
        <span className="eyebrow">AI-powered college communication</span>
        <div className="hero-title">Everything happening on campus, in one place.</div>
        <p>{user ? `Welcome back, ${user.name}. ` : ""}Announcements, clubs, complaints and an AI assistant, all filtered for your stream so you only see what matters to you.</p>
        <div className="row">
          <button className="btn light" onClick={() => setView("announcements")}>View announcements</button>
          <button className="btn ghost-light" onClick={openChat}>Ask the assistant</button>
          {!user && <button className="btn ghost-light" onClick={() => setView("login")}>Log in</button>}
        </div>
        <div className="stats">
          <div><b>{list.length}</b><span>announcements for you</span></div>
          <div><b>{clubs.length}</b><span>clubs</span></div>
          <div><b>{new Set(clubs.map((c) => c.grp)).size}</b><span>club groups</span></div>
        </div>
      </section>
      <span className="eyebrow dark">Features</span>
      <h2 className="section">Everything you need, in one place</h2>
      <div className="features">
        {features.map(([icon, title, text, target]) => (
          <button key={title} className="feature" onClick={() => go(target)}>
            <span className="ficon"><Icon name={icon} /></span><b>{title}</b><span>{text}</span>
          </button>
        ))}
      </div>
      <span className="eyebrow dark">How it works</span>
      <h2 className="section">Three simple steps</h2>
      <div className="steps">
        {[["Log in", "Sign in with your stream so we know what is relevant to you."], ["Stay informed", "See only the announcements, clubs and alerts meant for you."], ["Ask anything", "Use the assistant for dates, venues and deadlines."]].map(([t, d], i) => (
          <div className="step" key={t}><span className="num">{i + 1}</span><div><b>{t}</b><p>{d}</p></div></div>
        ))}
      </div>
      {soon.length > 0 && (
        <>
          <div className="row" style={{ justifyContent: "space-between", alignItems: "baseline", marginTop: 28 }}>
            <h2>Coming up</h2>
            <a href="#" onClick={(e) => { e.preventDefault(); setView("announcements"); }}>See all announcements</a>
          </div>
          {soon.map((n) => <Card key={n.id} n={n} showSource={false} />)}
        </>
      )}
    </>
  );
}

export default function App() {
  const [user, setUser] = useState(null);
  const [view, setView] = useState("home");
  const [chatOpen, setChatOpen] = useState(false);
  const [clubs, setClubs] = useState([]);
  useEffect(() => {
    api("/clubs").then(setClubs);
    api("/me").then(setUser).catch(() => setToken(""));
  }, []);
  const admin = user?.role === "admin";
  const staff = admin || user?.role === "faculty";
  const tabs = [["home", "Home"], ["announcements", "Announcements"], ["complaints", "Complaints"], ...(user ? [["notifications", "Notifications"]] : []), ...(admin ? [["clubs", "Clubs"]] : []), ...(staff ? [["import", "Add / Import"]] : []), ...(admin ? [["admin", "Admin"]] : [])];
  const onLogin = (r) => { setToken(r.token); setUser(r.user); setView(r.user.role === "admin" ? "admin" : "home"); };
  const logout = () => { setToken(""); setUser(null); setView("home"); };
  const page = { home: <Home key={user?.id} user={user} clubs={clubs} setView={setView} openChat={() => setChatOpen(true)} />, announcements: <Announcements key={user?.id} clubs={clubs} />, complaints: <Complaints user={user} setView={setView} />, login: <Login onLogin={onLogin} /> };
  if (user) page.notifications = <Notifications key={user.id} />;
  if (staff) page.import = <Import clubs={clubs} go={setView} admin={admin} />;
  if (admin) Object.assign(page, { clubs: <ClubsAdmin clubs={clubs} setClubs={setClubs} />, admin: <Admin clubs={clubs} /> });
  return (
    <>
      <header>
        <h1 onClick={() => setView("home")} style={{ cursor: "pointer" }}><span className="logo">C</span>CampusConnect</h1>
        <nav>
          {tabs.map(([k, t]) => <button key={k} className={view === k ? "on" : ""} onClick={() => setView(k)}>{t}</button>)}
          {user
            ? <><span className="meta" style={{ margin: "0 4px" }}>{user.name}{staff ? "" : ` · ${user.stream}${user.year && user.year !== "All" ? " · Yr " + user.year : ""}`}</span><button onClick={logout}>Logout</button></>
            : <button className={view === "login" ? "on" : ""} onClick={() => setView("login")}>Login</button>}
        </nav>
      </header>
      <main>{page[view] || page.home}</main>
      <footer className="foot">CampusConnect &middot; AI-powered college communication platform</footer>
      <ChatWidget open={chatOpen} setOpen={setChatOpen} />
    </>
  );
}
