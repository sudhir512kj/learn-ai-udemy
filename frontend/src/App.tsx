import { BrowserRouter, Routes, Route } from "react-router-dom";
import Home from "./pages/Home";
import ChatPage from "./pages/ChatPage";

function GridIcon() {
  return (
    <svg width={19} height={19} viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" strokeLinejoin="round">
      <rect x="3" y="3" width="7" height="7" rx="1" /><rect x="14" y="3" width="7" height="7" rx="1" />
      <rect x="3" y="14" width="7" height="7" rx="1" /><rect x="14" y="14" width="7" height="7" rx="1" />
    </svg>
  );
}

function CompassIcon() {
  return (
    <svg width={19} height={19} viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" strokeLinejoin="round">
      <circle cx="12" cy="12" r="9" /><path d="m15.5 8.5-2 5-5 2 2-5 5-2Z" />
    </svg>
  );
}

export default function App() {
  return (
    <BrowserRouter>
      <Routes>
        <Route path="/" element={<Home />} />
        <Route
          path="/dbms"
          element={
            <ChatPage
              subject="dbms"
              title="DBMS Learning Assistant"
              agentName="Dr. Query"
              agentRole="Database systems tutor"
              color="#d85835"
              tint="#fff0e8"
              icon={<GridIcon />}
              starters={[
                "What is normalization?",
                "Create a workbook on SQL joins",
                "Generate flashcards on indexing",
                "Explain the difference between 2NF and 3NF",
              ]}
            />
          }
        />
        <Route
          path="/networking"
          element={
            <ChatPage
              subject="networking"
              title="Networking Learning Assistant"
              agentName="Nexus"
              agentRole="Computer networks tutor"
              color="#358080"
              tint="#e5f3f1"
              icon={<CompassIcon />}
              starters={[
                "Explain the OSI model",
                "Calculate subnets for 192.168.1.0/24 split into /26",
                "Create a workbook on subnetting",
                "Generate flashcards on TCP/IP",
              ]}
            />
          }
        />
      </Routes>
    </BrowserRouter>
  );
}
