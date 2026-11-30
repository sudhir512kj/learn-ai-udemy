import { useNavigate } from "react-router-dom";

const subjects = [
  {
    path: "/dbms",
    icon: "🗄️",
    title: "DBMS Assistant",
    description: "SQL workbooks, query explanation, schema diagrams, live PostgreSQL evaluation",
    color: "#1d4ed8",
    border: "#1e40af",
  },
  {
    path: "/networking",
    icon: "🌐",
    title: "Networking Assistant",
    description: "OSI model, TCP/IP, subnetting calculator, routing, DNS, TLS workbooks",
    color: "#065f46",
    border: "#047857",
  },
];

export default function Home() {
  const navigate = useNavigate();
  return (
    <div
      style={{
        minHeight: "100vh",
        background: "#0f172a",
        display: "flex",
        flexDirection: "column",
        alignItems: "center",
        justifyContent: "center",
        fontFamily: "system-ui, sans-serif",
        color: "white",
        padding: 24,
      }}
    >
      <h1 style={{ fontSize: 36, fontWeight: 800, margin: "0 0 8px" }}>Learn AI</h1>
      <p style={{ color: "#64748b", fontSize: 16, margin: "0 0 48px" }}>
        Multi-agent learning platform — pick a subject to start
      </p>

      <div style={{ display: "flex", gap: 24, flexWrap: "wrap", justifyContent: "center" }}>
        {subjects.map((s) => (
          <div
            key={s.path}
            onClick={() => navigate(s.path)}
            style={{
              width: 280,
              padding: 28,
              borderRadius: 16,
              border: `1px solid ${s.border}`,
              background: "#1e293b",
              cursor: "pointer",
              transition: "transform 0.15s, box-shadow 0.15s",
            }}
            onMouseEnter={(e) => {
              (e.currentTarget as HTMLDivElement).style.transform = "translateY(-4px)";
              (e.currentTarget as HTMLDivElement).style.boxShadow = `0 8px 32px ${s.color}44`;
            }}
            onMouseLeave={(e) => {
              (e.currentTarget as HTMLDivElement).style.transform = "translateY(0)";
              (e.currentTarget as HTMLDivElement).style.boxShadow = "none";
            }}
          >
            <div style={{ fontSize: 40, marginBottom: 12 }}>{s.icon}</div>
            <h2 style={{ margin: "0 0 8px", fontSize: 20 }}>{s.title}</h2>
            <p style={{ color: "#64748b", fontSize: 13, margin: 0, lineHeight: 1.5 }}>{s.description}</p>
          </div>
        ))}
      </div>
    </div>
  );
}
