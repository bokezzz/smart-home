import React from "react";
import { createRoot } from "react-dom/client";
import "./styles/glass.css";
import { WorkspacePage } from "./pages/workspace/WorkspacePage.jsx";

createRoot(document.getElementById("root")).render(
  <React.StrictMode>
    <WorkspacePage />
  </React.StrictMode>
);
