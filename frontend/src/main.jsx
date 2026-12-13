import React from "react";
import { createRoot } from "react-dom/client";
import App from "./App.jsx";
import "./styles.css";

window.addEventListener("unhandledrejection", (e) => alert(e.reason?.message || "Something went wrong"));

createRoot(document.getElementById("root")).render(<App />);
