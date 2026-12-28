import { StrictMode } from "react";
import { createRoot } from "react-dom/client";
import App from "./App";
import { BrandIntro } from "./components/brand/BrandIntro";
import "./index.css";

createRoot(document.getElementById("root")!).render(
  <StrictMode>
    <App />
    {window.location.pathname === "/" && !window.location.hash && <BrandIntro />}
  </StrictMode>,
);
