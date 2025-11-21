/* =========================================
   OTT Studio — Global JS
   Handles sidebar toggles, toasts, etc.
   ========================================= */

console.log("📺 OTT Studio UI initialized.");

// Toast utility for quick notifications
function showToast(message, type = "info") {
  const toast = document.createElement("div");
  toast.className = `toast ${type}`;
  toast.textContent = message;
  Object.assign(toast.style, {
    position: "fixed",
    bottom: "20px",
    right: "20px",
    background: type === "error" ? "#dc3545" :
                type === "success" ? "#28a745" :
                "#06b6d4",
    color: "white",
    padding: "10px 16px",
    borderRadius: "8px",
    fontWeight: "600",
    zIndex: "9999",
    boxShadow: "0 2px 6px rgba(0,0,0,0.3)",
    opacity: "0",
    transition: "opacity 0.3s ease"
  });
  document.body.appendChild(toast);
  setTimeout(() => (toast.style.opacity = "1"), 10);
  setTimeout(() => {
    toast.style.opacity = "0";
    setTimeout(() => toast.remove(), 400);
  }, 2800);
}

// Sidebar toggle (for mobile)
document.addEventListener("DOMContentLoaded", () => {
  const sidebar = document.querySelector(".sidebar");
  const toggleBtn = document.createElement("button");
  toggleBtn.innerHTML = "☰";
  Object.assign(toggleBtn.style, {
    position: "fixed",
    top: "10px",
    left: "10px",
    background: "linear-gradient(90deg,#06b6d4,#7c3aed)",
    border: "none",
    color: "white",
    borderRadius: "8px",
    padding: "6px 10px",
    cursor: "pointer",
    display: "none",
    zIndex: "10000"
  });

  document.body.appendChild(toggleBtn);
  toggleBtn.addEventListener("click", () => {
    sidebar.style.display = sidebar.style.display === "none" ? "flex" : "none";
  });

  // Enable toggle on small screens
  if (window.innerWidth <= 900) toggleBtn.style.display = "block";

  window.addEventListener("resize", () => {
    if (window.innerWidth <= 900) toggleBtn.style.display = "block";
    else toggleBtn.style.display = "none";
  });
});
