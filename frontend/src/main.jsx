import React    from "react";
import ReactDOM from "react-dom/client";
import App      from "./App";
import "./index.css";

console.log("main.jsx loading...");
console.log("React version:", React.version);
console.log("Document root element:", document.getElementById("root"));

try {
  const root = ReactDOM.createRoot(document.getElementById("root"));
  console.log("React root created successfully");
  
  root.render(
    <React.StrictMode>
      <App />
    </React.StrictMode>
  );
  console.log("React render() called");
} catch (err) {
  console.error("Error mounting React:", err);
  document.getElementById("root").innerHTML = `<p style="color: red; font-family: monospace; padding: 20px;">Error: ${err.message}</p>`;
}
