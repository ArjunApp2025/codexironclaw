import React from "react";
import ReactDOM from "react-dom/client";
import App from "./App";
import "./styles.css";

class ErrorBoundary extends React.Component {
  constructor(props) {
    super(props);
    this.state = { error: null };
  }

  static getDerivedStateFromError(error) {
    return { error };
  }

  componentDidCatch(error) {
    console.error("React dashboard render failed:", error);
  }

  render() {
    if (this.state.error) {
      return (
        <div style={{ padding: "24px", color: "#ffd1d1", fontFamily: "IBM Plex Sans, Segoe UI, sans-serif" }}>
          <h1 style={{ marginTop: 0 }}>Industrial UI failed to render</h1>
          <p>{String(this.state.error?.message || this.state.error)}</p>
        </div>
      );
    }

    return this.props.children;
  }
}

const rootElement = document.getElementById("root");

if (rootElement) {
  rootElement.innerHTML =
    '<div style="padding:24px;color:#e6edf3;font-family:IBM Plex Sans,Segoe UI,sans-serif">Loading industrial dashboard...</div>';
}

window.addEventListener("error", (event) => {
  if (rootElement) {
    rootElement.innerHTML = `<div style="padding:24px;color:#ffd1d1;font-family:IBM Plex Sans,Segoe UI,sans-serif"><h1 style="margin-top:0">JavaScript error</h1><p>${String(event.message || "Unknown error")}</p></div>`;
  }
});

window.addEventListener("unhandledrejection", (event) => {
  if (rootElement) {
    rootElement.innerHTML = `<div style="padding:24px;color:#ffd1d1;font-family:IBM Plex Sans,Segoe UI,sans-serif"><h1 style="margin-top:0">Unhandled promise rejection</h1><p>${String(event.reason || "Unknown rejection")}</p></div>`;
  }
});

ReactDOM.createRoot(rootElement).render(
  <React.StrictMode>
    <ErrorBoundary>
      <App />
    </ErrorBoundary>
  </React.StrictMode>
);
