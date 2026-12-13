import { useState } from "react";
import { useNavigate } from "react-router-dom";

type Subject = {
  id: string;
  path: string;
  name: string;
  role: string;
  description: string;
  icon: React.ReactNode;
  color: string;
  tint: string;
  tags: string[];
  popular?: boolean;
};

const subjects: Subject[] = [
  {
    id: "dbms",
    path: "/dbms",
    name: "Dr. Query",
    role: "Database systems tutor",
    description: "Makes SQL, normalization, transactions, and database design clear through practical examples and live PostgreSQL evaluation.",
    icon: <GridIcon />,
    color: "#d85835",
    tint: "#fff0e8",
    tags: ["Databases", "Core CS"],
    popular: true,
  },
  {
    id: "networking",
    path: "/networking",
    name: "Nexus",
    role: "Computer networks tutor",
    description: "Explains protocols, routing, subnetting, and the OSI model with visual, step-by-step lessons and a live subnet calculator.",
    icon: <CompassIcon />,
    color: "#358080",
    tint: "#e5f3f1",
    tags: ["Networks", "Core CS"],
    popular: true,
  },
];

const ALL_TAGS = ["All", "Core CS", "Databases", "Networks"];

function GridIcon() {
  return (
    <svg width={21} height={21} viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" strokeLinejoin="round">
      <rect x="3" y="3" width="7" height="7" rx="1" /><rect x="14" y="3" width="7" height="7" rx="1" />
      <rect x="3" y="14" width="7" height="7" rx="1" /><rect x="14" y="14" width="7" height="7" rx="1" />
    </svg>
  );
}

function CompassIcon() {
  return (
    <svg width={21} height={21} viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" strokeLinejoin="round">
      <circle cx="12" cy="12" r="9" /><path d="m15.5 8.5-2 5-5 2 2-5 5-2Z" />
    </svg>
  );
}

function ArrowIcon({ size = 19 }: { size?: number }) {
  return (
    <svg width={size} height={size} viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" strokeLinejoin="round">
      <path d="M5 12h14M13 6l6 6-6 6" />
    </svg>
  );
}

function SparkIcon({ size = 13 }: { size?: number }) {
  return (
    <svg width={size} height={size} viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" strokeLinejoin="round">
      <path d="M12 2c.6 5.8 3.2 8.4 9 9-5.8.6-8.4 3.2-9 9-.6-5.8-3.2-8.4-9-9 5.8-.6 8.4-3.2 9-9Z" />
    </svg>
  );
}

function SearchIcon() {
  return (
    <svg width={19} height={19} viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" strokeLinejoin="round">
      <circle cx="11" cy="11" r="7" /><path d="m20 20-4-4" />
    </svg>
  );
}

export default function Home() {
  const navigate = useNavigate();
  const [query, setQuery] = useState("");
  const [filter, setFilter] = useState("All");

  const filtered = subjects.filter((s) => {
    const matchesQuery = `${s.name} ${s.role} ${s.tags.join(" ")}`.toLowerCase().includes(query.toLowerCase());
    return matchesQuery && (filter === "All" || s.tags.includes(filter));
  });

  return (
    <div style={{ minHeight: "100vh", background: "#f7f6f1", color: "#27332b" }}>
      {/* Header */}
      <header style={{ borderBottom: "1px solid #deded4", background: "rgba(251,250,246,.9)", backdropFilter: "blur(8px)", position: "sticky", top: 0, zIndex: 10 }}>
        <div style={{ maxWidth: 1200, margin: "0 auto", padding: "0 24px", height: 72, display: "flex", alignItems: "center", justifyContent: "space-between" }}>
          <div style={{ display: "flex", alignItems: "center", gap: 10 }}>
            <span className="logo-mark"><i /><i /><i /></span>
            <span className="font-display" style={{ fontSize: 20, letterSpacing: "-0.03em", color: "#233128" }}>Techwise</span>
          </div>
          <div style={{ display: "flex", alignItems: "center", gap: 8 }}>
            <div style={{ display: "flex", height: 40, alignItems: "center", gap: 8, borderRadius: 9999, border: "1px solid #d8d9cf", background: "white", padding: "0 14px 0 6px", fontSize: 14, fontWeight: 500, boxShadow: "0 1px 2px rgba(35,49,40,.04)" }}>
              <span style={{ display: "grid", height: 28, width: 28, placeItems: "center", borderRadius: "50%", background: "#d9e4d2", fontSize: 11, fontWeight: 700, color: "#4f6747" }}>AK</span>
              Alex Kim
            </div>
          </div>
        </div>
      </header>

      <main style={{ maxWidth: 1200, margin: "0 auto", padding: "56px 24px 80px" }}>
        {/* Hero */}
        <section style={{ position: "relative", overflow: "hidden", borderRadius: 28, background: "#243c32", padding: "64px 48px", color: "white", marginBottom: 56 }}>
          <div className="hero-rings" />
          <div style={{ position: "relative", maxWidth: 560 }}>
            <div style={{ display: "inline-flex", alignItems: "center", gap: 8, borderRadius: 9999, border: "1px solid rgba(255,255,255,.15)", background: "rgba(255,255,255,.08)", padding: "6px 12px", fontSize: 12, fontWeight: 500, color: "#d9e5dd", marginBottom: 20 }}>
              <SparkIcon /> Learn technology with AI tutors
            </div>
            <h1 className="font-display" style={{ fontSize: "clamp(36px, 5vw, 52px)", lineHeight: 1.05, letterSpacing: "-0.04em", marginBottom: 20 }}>
              What do you want to understand today?
            </h1>
            <p style={{ fontSize: 15, lineHeight: 1.75, color: "#cbd7d0", marginBottom: 32, maxWidth: 440 }}>
              Choose a subject expert, ask questions at your own pace, and build practical technology skills one concept at a time.
            </p>
            <label style={{ display: "flex", height: 52, maxWidth: 480, alignItems: "center", gap: 12, borderRadius: 12, background: "white", padding: "0 16px", color: "#5b655e", boxShadow: "0 12px 30px rgba(11,30,22,.4)", cursor: "text" }}>
              <SearchIcon />
              <input
                value={query}
                onChange={(e) => setQuery(e.target.value)}
                style={{ flex: 1, background: "transparent", border: "none", outline: "none", fontSize: 14, color: "#26332a" }}
                placeholder="Search a subject, topic, or tutor..."
              />
            </label>
          </div>
        </section>

        {/* Tutors section */}
        <section>
          <div style={{ display: "flex", flexWrap: "wrap", alignItems: "flex-end", justifyContent: "space-between", gap: 20, marginBottom: 28 }}>
            <div>
              <p style={{ fontSize: 11, fontWeight: 700, letterSpacing: "0.18em", textTransform: "uppercase", color: "#718073", marginBottom: 8 }}>Subject tutors</p>
              <h2 className="font-display" style={{ fontSize: 30, letterSpacing: "-0.03em" }}>Choose your learning guide</h2>
            </div>
            <div style={{ display: "flex", flexWrap: "wrap", gap: 6 }}>
              {ALL_TAGS.map((tag) => (
                <button key={tag} onClick={() => setFilter(tag)} className={`filter-pill${filter === tag ? " active" : ""}`}>{tag}</button>
              ))}
            </div>
          </div>

          <div style={{ display: "grid", gridTemplateColumns: "repeat(auto-fill, minmax(300px, 1fr))", gap: 16 }}>
            {filtered.map((s) => (
              <button key={s.id} onClick={() => navigate(s.path)} className="agent-card">
                <div style={{ display: "flex", alignItems: "flex-start", justifyContent: "space-between" }}>
                  <span style={{ height: 48, width: 48, borderRadius: 15, display: "grid", placeItems: "center", color: s.color, background: s.tint, flexShrink: 0 }}>
                    {s.icon}
                  </span>
                  {s.popular
                    ? <span style={{ borderRadius: 9999, background: "#f0eee6", padding: "4px 10px", fontSize: 10, fontWeight: 700, letterSpacing: "0.1em", textTransform: "uppercase", color: "#7b7c71" }}>Popular</span>
                    : <span style={{ color: "#94a3a0" }}><ArrowIcon /></span>
                  }
                </div>
                <div style={{ marginTop: 28 }}>
                  <h3 className="font-display" style={{ fontSize: 24, letterSpacing: "-0.025em", color: "#253229" }}>{s.name}</h3>
                  <p style={{ marginTop: 2, fontSize: 11, fontWeight: 700, letterSpacing: "0.11em", textTransform: "uppercase", color: s.color }}>{s.role}</p>
                  <p style={{ marginTop: 16, fontSize: 14, lineHeight: 1.65, color: "#657068", minHeight: 50 }}>{s.description}</p>
                </div>
                <div style={{ marginTop: 24, display: "flex", alignItems: "center", justifyContent: "space-between", borderTop: "1px solid #e6e5dd", paddingTop: 16 }}>
                  <div style={{ display: "flex", gap: 6 }}>
                    {s.tags.map((tag) => <span key={tag} className="tag-chip">{tag}</span>)}
                  </div>
                  <span style={{ color: "#34483c" }}><ArrowIcon size={16} /></span>
                </div>
              </button>
            ))}
          </div>

          {filtered.length === 0 && (
            <div style={{ marginTop: 24, borderRadius: 16, border: "1px dashed #d7d8ce", padding: "64px 24px", textAlign: "center", fontSize: 14, color: "#747c75" }}>
              No tutors found. Try another topic.
            </div>
          )}
        </section>
      </main>
    </div>
  );
}
