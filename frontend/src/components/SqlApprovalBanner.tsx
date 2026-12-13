import { Prism as SyntaxHighlighter } from "react-syntax-highlighter";
import { oneLight } from "react-syntax-highlighter/dist/esm/styles/prism";

interface Props {
  sql: string;
  onApprove: () => void;
  onReject: () => void;
}

export default function SqlApprovalBanner({ sql, onApprove, onReject }: Props) {
  return (
    <div style={{ borderRadius: 14, border: "1px solid #e8c97a", background: "#fefbf0", padding: 16 }}>
      <p style={{ fontWeight: 600, fontSize: 13, color: "#7a5c1e", marginBottom: 12 }}>
        ⚠️ Agent wants to run a mutating SQL statement — review before approving
      </p>
      <SyntaxHighlighter
        language="sql"
        style={oneLight}
        customStyle={{ borderRadius: 10, fontSize: 13, margin: "0 0 14px", border: "1px solid #e8e9e0" }}
      >
        {sql}
      </SyntaxHighlighter>
      <div style={{ display: "flex", gap: 10 }}>
        <button
          onClick={onApprove}
          style={{ flex: 1, padding: "10px", borderRadius: 10, border: "none", background: "#2d493b", color: "white", cursor: "pointer", fontWeight: 600, fontSize: 13, transition: "background 140ms ease" }}
        >
          ✅ Approve & Run
        </button>
        <button
          onClick={onReject}
          style={{ flex: 1, padding: "10px", borderRadius: 10, border: "1px solid #dde0d7", background: "white", color: "#657068", cursor: "pointer", fontSize: 13, fontWeight: 500, transition: "background 140ms ease" }}
        >
          ❌ Reject
        </button>
      </div>
    </div>
  );
}
