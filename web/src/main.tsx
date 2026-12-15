import React from "react";
import { createRoot } from "react-dom/client";
import App from "./App";
import "./style.css";
import "./console.css";
import "./shell/shell.css";
import "./pages/task-workspace.css";
import "./pages/results.css";

createRoot(document.getElementById("root")!).render(
  <React.StrictMode>
    <App />
  </React.StrictMode>,
);
