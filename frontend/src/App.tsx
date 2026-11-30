import { BrowserRouter, Routes, Route } from "react-router-dom";
import Home from "./pages/Home";
import ChatPage from "./pages/ChatPage";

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
              icon="🗄️"
              starters={[
                "What is normalization?",
                "Create a workbook on SQL joins",
                "Generate flashcards on indexing",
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
              icon="🌐"
              starters={[
                "Explain the OSI model",
                "Calculate subnets for 192.168.1.0/24 split into /26",
                "Create a workbook on subnetting",
              ]}
            />
          }
        />
      </Routes>
    </BrowserRouter>
  );
}
