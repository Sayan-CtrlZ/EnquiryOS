import { StrictMode } from "react";
import { createRoot } from "react-dom/client";
import App from "./App";
import { BrandIntroGate } from "./components/brand/BrandIntro";
import "./index.css";

createRoot(document.getElementById("root")!).render(
  <StrictMode>
    <BrandIntroGate>
      <App />
    </BrandIntroGate>
  </StrictMode>,
);
