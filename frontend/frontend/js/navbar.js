// Renders the top navbar into #navbar-root based on current auth state
function renderNavbar(activePage) {
  const root = document.getElementById("navbar-root");
  if (!root) return;
  const user = Auth.getUser();

  const brand = `
    <a href="index.html" class="brand">
      <svg width="22" height="22" viewBox="0 0 24 24" fill="none"><circle cx="12" cy="12" r="5" fill="#F2A93B"/><g stroke="#F2A93B" stroke-width="2" stroke-linecap="round"><line x1="12" y1="1" x2="12" y2="4"/><line x1="12" y1="20" x2="12" y2="23"/><line x1="1" y1="12" x2="4" y2="12"/><line x1="20" y1="12" x2="23" y2="12"/><line x1="4.2" y1="4.2" x2="6.3" y2="6.3"/><line x1="17.7" y1="17.7" x2="19.8" y2="19.8"/><line x1="4.2" y1="19.8" x2="6.3" y2="17.7"/><line x1="17.7" y1="6.3" x2="19.8" y2="4.2"/></g></svg>
      Smart Solar
    </a>`;

  let right = "";
  if (user) {
    const dashLink = user.role === "admin" ? "admin.html" : user.role === "vendor" ? "vendor.html" : "dashboard.html";
    right = `
      <a href="input.html" class="${activePage === "input" ? "active" : ""}">Get recommendation</a>
      <a href="${dashLink}" class="${activePage === "dashboard" ? "active" : ""}">Dashboard</a>
      <span class="user-chip">${user.name} (${user.role}) <a href="#" id="nav-logout" style="margin-left:4px;">Log out</a></span>`;
  } else {
    right = `<a href="auth.html?tab=signup" class="btn btn-secondary btn-sm" style="margin-right:8px;">Sign up</a><a href="auth.html" class="btn btn-primary btn-sm">Log in</a>`;
  }

  root.innerHTML = `<div class="navbar"><div class="container flex" style="width:100%;justify-content:space-between;">${brand}<nav>${right}</nav></div></div>`;

  const logoutBtn = document.getElementById("nav-logout");
  if (logoutBtn) {
    logoutBtn.addEventListener("click", (e) => {
      e.preventDefault();
      Auth.clear();
      window.location.href = "index.html";
    });
  }
}