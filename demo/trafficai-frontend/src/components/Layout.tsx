import { NavLink, Outlet } from "react-router-dom";
import {
  Activity,
  BrainCircuit,
  Camera,
  ChevronRight,
  Clapperboard,
  LayoutDashboard,
  Settings,
  TrafficCone,
  Wifi,
} from "lucide-react";
import { useEffect, useState } from "react";
import { getHealth } from "../services/traffic";
import type { HealthResponse } from "../types/api";

// F09: Kalıcı rapor geçmişi bu teslimde kapsam dışı olduğu için Reports sayfası menüden gizlendi.
const nav = [
  { to: "/", label: "Genel Bakış", icon: LayoutDashboard, end: true },
  { to: "/photo", label: "Fotoğraf Analizi", icon: Camera },
  { to: "/video", label: "Video Analizi", icon: Clapperboard },
  { to: "/forecast", label: "Trafik Tahmini", icon: BrainCircuit },
];

function summarizeFeatures(health: HealthResponse | null): string {
  if (!health) return "Backend'e bağlanılamıyor";
  const f = health.features;
  if (!f) return health.model.ready ? "AI modeli hazır" : "Model hazır değil";
  const items = [f.photo, f.video, f.forecast.models.m1, f.forecast.models.m3].filter(Boolean);
  const readyCount = items.filter((x) => x.ready).length;
  return `${readyCount}/${items.length} özellik hazır · v${health.schema_version}`;
}

export default function Layout() {
  const [health, setHealth] = useState<HealthResponse | null>(null);

  useEffect(() => {
    let alive = true;
    const check = async () => {
      try {
        const data = await getHealth();
        if (alive) setHealth(data);
      } catch {
        if (alive) setHealth(null);
      }
    };
    void check();
    const timer = window.setInterval(check, 15000);
    return () => {
      alive = false;
      window.clearInterval(timer);
    };
  }, []);

  const statusText = !health
    ? "Bağlantı yok"
    : health.status === "ok"
      ? "Sistem aktif"
      : "Kısmi çalışma (Degraded)";

  const statusLightClass = !health
    ? "offline"
    : health.status === "ok"
      ? "online"
      : "degraded";

  return (
    <div className="app-shell">
      <aside className="sidebar">
        <div className="brand">
          <div className="brand-mark">
            <TrafficCone size={23} />
          </div>
          <div>
            <strong>
              Trafik<span>AI</span>
            </strong>
            <small>SMART TRAFFIC SYSTEM</small>
          </div>
        </div>
        <div className="nav-caption">ÇALIŞMA ALANI</div>
        <nav className="nav-list">
          {nav.map(({ to, label, icon: Icon, end }) => (
            <NavLink
              key={to}
              to={to}
              end={end}
              className={({ isActive }) => `nav-link ${isActive ? "active" : ""}`}
            >
              <Icon size={18} />
              <span>{label}</span>
            </NavLink>
          ))}
        </nav>
        <div className="sidebar-bottom">
          <div className="nav-caption">SİSTEM</div>
          <NavLink to="/settings" className={({ isActive }) => `nav-link ${isActive ? "active" : ""}`}>
            <Settings size={18} />
            <span>Ayarlar</span>
          </NavLink>
          <div className="sidebar-status">
            <div className="status-top">
              <span className={`status-light ${statusLightClass}`} />
              <b>{statusText}</b>
            </div>
            <small>{summarizeFeatures(health)}</small>
          </div>
          <div className="profile">
            <div className="avatar">TA</div>
            <div>
              <b>4BYTE.exe</b>
              <small>Trafik Analiz Paneli</small>
            </div>
            <ChevronRight size={16} />
          </div>
        </div>
      </aside>
      <main className="main-area">
        <header className="topbar">
          <div className="breadcrumb">
            <span>Çalışma Alanı</span>
            <ChevronRight size={14} />
            <b>Akıllı Trafik</b>
          </div>
          <div className="topbar-right">
            <span className="live-indicator">
              <Wifi size={15} /> {health ? (health.status === "ok" ? "Canlı sistem" : "Kısmi sistem") : "Çevrimdışı"}
            </span>
            <div className="top-avatar">TA</div>
          </div>
        </header>
        <div className="page-content">
          <Outlet />
        </div>
        <footer className="footer">
          <span>
            <Activity size={13} /> TrafikAI Platform
          </span>
          <span>4BYTE.exe · Veri odaklı trafik analizi ve tahmin</span>
        </footer>
      </main>
    </div>
  );
}
