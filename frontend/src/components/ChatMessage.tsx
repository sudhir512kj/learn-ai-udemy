import ReactMarkdown from "react-markdown";
import remarkGfm from "remark-gfm";
import { Prism as SyntaxHighlighter } from "react-syntax-highlighter";
import { oneLight } from "react-syntax-highlighter/dist/esm/styles/prism";
import FlashcardCarousel from "./FlashcardCarousel";
import type { Message, FlashcardData } from "../types";

interface Props {
  message: Message;
  agentColor?: string;
  agentTint?: string;
  agentIcon?: React.ReactNode;
  onSaveNote?: () => void;
}

function FileIcon() {
  return <svg width={13} height={13} viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" strokeLinejoin="round"><path d="M6 2h8l4 4v16H6Z" /><path d="M14 2v5h5M9 13h6M9 17h6" /></svg>;
}

function extractFlashcards(content: string): FlashcardData | null {
  // Strip markdown code fences if present
  const stripped = content.replace(/```(?:json)?\s*([\s\S]*?)```/g, "$1");
  // Find the outermost JSON object containing a "cards" array
  const match = stripped.match(/\{[\s\S]*?"cards"\s*:\s*\[[\s\S]*?\]\s*\}/);
  if (!match) return null;
  try {
    const data = JSON.parse(match[0]);
    if (data && Array.isArray(data.cards) && data.cards.length > 0) return data;
  } catch { /* not JSON */ }
  return null;
}

export default function ChatMessage({ message, agentColor = "#d85835", agentTint = "#fff0e8", agentIcon, onSaveNote }: Props) {
  const isUser = message.role === "user";
  const flashcards = !isUser ? extractFlashcards(message.content) : null;
  // Strip the raw JSON blob from the displayed text so only the intro sentence shows
  const displayContent = flashcards
    ? message.content.replace(/```(?:json)?\s*[\s\S]*?```/g, "").replace(/\{[\s\S]*?"cards"\s*:\s*\[[\s\S]*?\]\s*\}/, "").trim()
    : message.content;

  return (
    <div style={{ display: "flex", gap: 14, justifyContent: isUser ? "flex-end" : "flex-start" }}>
      {!isUser && (
        <span style={{ height: 36, width: 36, borderRadius: 12, display: "grid", placeItems: "center", color: agentColor, background: agentTint, flexShrink: 0, alignSelf: "flex-start", marginTop: 4 }}>
          {agentIcon}
        </span>
      )}

      <div style={{
        maxWidth: isUser ? "78%" : (flashcards ? "100%" : 640),
        ...(isUser ? {
          borderRadius: "16px 4px 16px 16px",
          background: "#e8eee8",
          padding: "12px 16px",
          fontSize: 14,
          lineHeight: 1.65,
          color: "#36443a",
        } : {
          paddingTop: 4,
          fontSize: 14,
          lineHeight: 1.75,
          color: "#465149",
          minWidth: 0,
        }),
      }}>
        {isUser ? (
          <p>{message.content}</p>
        ) : (
          <>
            {displayContent && (
              <ReactMarkdown
                remarkPlugins={[remarkGfm]}
                components={{
                  code({ className, children, ...props }: any) {
                    const match = /language-(\w+)/.exec(className || "");
                    return !match ? (
                      <code style={{ background: "#f0f1eb", padding: "2px 6px", borderRadius: 4, fontSize: 13, fontFamily: "monospace", color: "#3d4f44" }} {...props}>
                        {children}
                      </code>
                    ) : (
                      <SyntaxHighlighter style={oneLight} language={match[1]} PreTag="div" customStyle={{ borderRadius: 10, fontSize: 13, margin: "10px 0", border: "1px solid #e4e5dd" }}>
                        {String(children).replace(/\n$/, "")}
                      </SyntaxHighlighter>
                    );
                  },
                  table: ({ children }) => (
                    <div style={{ overflowX: "auto", margin: "10px 0" }}>
                      <table style={{ borderCollapse: "collapse", width: "100%", fontSize: 13 }}>{children}</table>
                    </div>
                  ),
                  th: ({ children }) => <th style={{ border: "1px solid #dde0d7", padding: "8px 12px", background: "#f3f4ee", color: "#3d4f44", textAlign: "left", fontWeight: 600 }}>{children}</th>,
                  td: ({ children }) => <td style={{ border: "1px solid #dde0d7", padding: "8px 12px", color: "#465149" }}>{children}</td>,
                  p: ({ children }) => <p style={{ margin: "4px 0" }}>{children}</p>,
                  ul: ({ children }) => <ul style={{ paddingLeft: 20, margin: "6px 0" }}>{children}</ul>,
                  ol: ({ children }) => <ol style={{ paddingLeft: 20, margin: "6px 0" }}>{children}</ol>,
                  strong: ({ children }) => <strong style={{ color: "#2d3931", fontWeight: 600 }}>{children}</strong>,
                }}
              >
                {displayContent}
              </ReactMarkdown>
            )}
            {flashcards && <FlashcardCarousel data={flashcards} color={agentColor} />}
            <div style={{ marginTop: 10 }}>
              <button className="note-action" onClick={onSaveNote}>
                <FileIcon /> Save as note
              </button>
            </div>
          </>
        )}
      </div>

      {isUser && (
        <span style={{ display: "grid", height: 32, width: 32, placeItems: "center", borderRadius: "50%", background: "#d8e4d2", fontSize: 10, fontWeight: 700, color: "#526b4a", flexShrink: 0, alignSelf: "flex-start" }}>
          AK
        </span>
      )}
    </div>
  );
}
