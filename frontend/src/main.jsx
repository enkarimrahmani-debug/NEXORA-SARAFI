import React from "react";
import { createRoot } from "react-dom/client";
import "./styles.css";

function App() {
  return (
    <main className="welcome">
      <div className="mark">N</div>
      <p className="eyebrow">NEXORA SARAFI</p>
      <h1>به سیستم مدیریت صرافی خوش آمدید</h1>
      <p>اسکلت اولیه رابط کاربری با موفقیت آماده شده است.</p>
      <span className="status">مرحله آماده‌سازی پروژه</span>
    </main>
  );
}

createRoot(document.getElementById("root")).render(<App />);
