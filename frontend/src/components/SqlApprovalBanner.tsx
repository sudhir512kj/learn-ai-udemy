import { Prism as SyntaxHighlighter } from "react-syntax-highlighter";
import { oneDark } from "react-syntax-highlighter/dist/esm/styles/prism";

interface Props {
  sql: string;
  onApprove: () => void;
  onReject: () => void;
}

export default function SqlApprovalBanner({ sql, onApprove, onReject }: Props) {
  return (
    <div
      style={{
        margin: "12px 0",
        padding: 16,
        borderRadius: 12,
        border: "1px solid #92400e",
        background: "#1c1008",
      }}
    >
      <p style={{ color: "#fbbf24", fontWeight: 600, margin: "0 0 10px" }}>
        ⚠️ Agent wants to run a mutating SQL statement
      </p>
      <SyntaxHighlighter
        language="sql"
        style={oneDark}
        customStyle={{ borderRadius: 8, fontSize: 13, margin: "0 0 12px" }}
      >
        {sql}
      </SyntaxHighlighter>
      <div style={{ display: "flex", gap: 10 }}>
        <button
          onClick={onApprove}
          style={{
            flex: 1,
            padding: "10px",
            borderRadius: 8,
            border: "none",
            background: "#166534",
            color: "white",
            cursor: "pointer",
            fontWeight: 600,
            fontSize: 14,
          }}
        >
          ✅ Approve & Run
        </button>
        <button
          onClick={onReject}
          style={{
            flex: 1,
            padding: "10px",
            borderRadius: 8,
            border: "1px solid #334155",
            background: "#0f172a",
            color: "#94a3b8",
            cursor: "pointer",
            fontSize: 14,
          }}
        >
          ❌ Reject
        </button>
      </div>
    </div>
  );
}
