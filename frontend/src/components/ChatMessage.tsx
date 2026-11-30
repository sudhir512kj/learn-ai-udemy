import ReactMarkdown from "react-markdown";
import remarkGfm from "remark-gfm";
import { Prism as SyntaxHighlighter } from "react-syntax-highlighter";
import { oneDark } from "react-syntax-highlighter/dist/esm/styles/prism";
import FlashcardCarousel from "./FlashcardCarousel";
import type { Message, FlashcardData } from "../types";

interface Props {
  message: Message;
}

function extractFlashcards(content: string): FlashcardData | null {
  const match = content.match(/\{[\s\S]*\}/);
  if (!match) return null;
  try {
    const data = JSON.parse(match[0]);
    if (data && Array.isArray(data.cards) && data.cards.length > 0) return data;
  } catch {
    // not JSON
  }
  return null;
}

export default function ChatMessage({ message }: Props) {
  const isUser = message.role === "user";

  if (!isUser) {
    const flashcards = extractFlashcards(message.content);
    if (flashcards) {
      return (
        <div style={{ display: "flex", justifyContent: "flex-start", marginBottom: 20 }}>
          <div
            style={{
              maxWidth: "80%",
              background: "#1e293b",
              borderRadius: "4px 16px 16px 16px",
              padding: "20px 24px",
              border: "1px solid #334155",
            }}
          >
            <FlashcardCarousel data={flashcards} />
          </div>
        </div>
      );
    }
  }

  return (
    <div
      style={{
        display: "flex",
        justifyContent: isUser ? "flex-end" : "flex-start",
        marginBottom: 16,
      }}
    >
      <div
        style={{
          maxWidth: "80%",
          background: isUser ? "#1d4ed8" : "#1e293b",
          borderRadius: isUser ? "16px 4px 16px 16px" : "4px 16px 16px 16px",
          padding: "12px 16px",
          border: isUser ? "none" : "1px solid #334155",
          color: "white",
          fontSize: 14,
          lineHeight: 1.6,
        }}
      >
        <ReactMarkdown
          remarkPlugins={[remarkGfm]}
          components={{
            code({ className, children, ...props }: any) {
              const match = /language-(\w+)/.exec(className || "");
              const inline = !match;
              return inline ? (
                <code
                  style={{
                    background: "#0f172a",
                    padding: "2px 6px",
                    borderRadius: 4,
                    fontSize: 13,
                    fontFamily: "monospace",
                  }}
                  {...props}
                >
                  {children}
                </code>
              ) : (
                <SyntaxHighlighter
                  style={oneDark}
                  language={match[1]}
                  PreTag="div"
                  customStyle={{ borderRadius: 8, fontSize: 13, margin: "8px 0" }}
                >
                  {String(children).replace(/\n$/, "")}
                </SyntaxHighlighter>
              );
            },
            p: ({ children }) => <p style={{ margin: "4px 0" }}>{children}</p>,
            ul: ({ children }) => <ul style={{ paddingLeft: 20, margin: "4px 0" }}>{children}</ul>,
            ol: ({ children }) => <ol style={{ paddingLeft: 20, margin: "4px 0" }}>{children}</ol>,
          }}
        >
          {message.content}
        </ReactMarkdown>
      </div>
    </div>
  );
}
