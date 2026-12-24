import { NavLink, Outlet } from "react-router-dom";
import "../pages/Home.css";


const NAV_ITEMS = [
  ["/dashboard", "Dashboard"],
  ["/upload", "Upload Meeting"],
  ["/summary", "Meeting Summary"],
  ["/transcript", "Transcript"],
  ["/key-points", "Key Discussion Points"],
  ["/decisions", "Meeting Decisions"],
  ["/action-items", "Action Items"],
  ["/speaker-analytics", "Speaker Analytics"],
  ["/history", "Meeting History"],
  ["/download", "Download Report"],
];

function AppLayout() {
  return (
    <div className="app-shell">
      <aside className="sidebar">
        <div className="brand">
          <div className="brand-mark">MI</div>
          <div><strong>Meeting Intel</strong><span>AI workspace</span></div>
        </div>
        <nav aria-label="Application navigation">
          {NAV_ITEMS.map(([path, label]) => (
            <NavLink
              key={path}
              to={path}
              className={({ isActive }) => isActive ? "nav-active" : ""}
            >
              {label}
            </NavLink>
          ))}
        </nav>
      </aside>

      <main className="dashboard">
        <Outlet />
      </main>
    </div>
  );
}

export default AppLayout;
