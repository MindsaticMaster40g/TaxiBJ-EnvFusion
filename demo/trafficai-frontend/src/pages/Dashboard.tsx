import { useEffect, useState } from "react";
import {
  ArrowUpRight,
  BrainCircuit,
  Camera,
  Clock3,
  Clapperboard,
  Cpu,
  Gauge,
  RefreshCw,
  Server,
} from "lucide-react";
import { Link } from "react-router-dom";
import PageHeader from "../components/PageHeader";
import StatCard from "../components/StatCard";
import { getHealth } from "../services/traffic";
import type { FeatureStatus, HealthResponse } from "../types/api";
import { getFeatureStatusBadge, pillClassForTone } from "../utils/modelStatus";

function formatUptime(seconds: number): string {
  if (seconds < 60) return `${Math.floor(seconds)} sn`;
  if (seconds < 3600) return `${Math.floor(seconds / 60)} dk`;
  return `${Math.floor(seconds / 3600)} sa`;
}

export default function Dashboard() {
  const [health, setHealth] = useState<HealthResponse | null>(null);
  const [error, setError] = useState("");
  const [loading, setLoading] = useState(true);

  const loadHealth = async () => {
    setLoading(true);
    setError("");
    try {
      setHealth(await getHealth());
    } catch (e) {
      setHealth(null);
      setError(e instanceof Error ? e.message : "Backend durumu alınamadı.");
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    void loadHealth();
  }, []);

  const features = health?.features;
  const featureCards: { key: string; title: string; subtitle: string; to: string; status?: FeatureStatus }[] = [
    {
      key: "photo",
      title: "Fotoğraf Analizi",
      subtitle: "Anlık araç sayımı, kutular ve doluluk",
      to: "/photo",
      status: features?.photo,
    },
    {
      key: "video",
      title: "Video Analizi",
      subtitle: "5 saniyelik gözlenen doluluk ve araç özetleri",
      to: "/video",
      status: features?.video,
    },
    {
      key: "m1",
      title: "Tahmin Modeli M1",
      subtitle: "Yalnızca geçmiş 4 trafik haritası (32×32)",
      to: "/forecast",
      status: features?.forecast.models.m1,
    },
    {
      key: "m3",
      title: "Tahmin Modeli M3 EnvFusion",
      subtitle: "Trafik + 4'lü meteoroloji + takvim + hava senaryosu",
      to: "/forecast",
      status: features?.forecast.models.m3,
    },
  ];

  const readyCount = featureCards.filter((c) => c.status?.ready).length;

  const systemPill = !health
    ? { label: "Bağlantı yok", cls: "pill-red" }
    : health.status === "ok"
      ? { label: "Tüm aktif özellikler hazır", cls: "pill-green" }
      : { label: "Kısmi çalışma (Degraded)", cls: "pill-amber" };

  return (
    <>
      <PageHeader
        eyebrow="GENEL BAKIŞ"
        title="Trafik kontrol merkezi"
        description="Sistem sağlığını ve her yapay zekâ bileşeninin bağımsız çalışma durumunu canlı olarak izleyin."
        action={
          <button className="btn btn-secondary" onClick={() => void loadHealth()} disabled={loading}>
            <RefreshCw size={15} className={loading ? "spin" : ""} /> Durumu yenile
          </button>
        }
      />

      <div className="welcome-banner">
        <div className="welcome-copy">
          <span className="banner-kicker">
            SAKARYA UYGULAMALI BİLİMLER ÜNİVERSİTESİ · 4BYTE.EXE
          </span>
          <h2>
            Kentsel trafik analizini
            <br />
            <em>gerçek veriyle</em> yönetin.
          </h2>
          <p>
            Fotoğraf ve videolardan anlık doluluk ölçün; TaxiBJ zaman kesitleri üzerinde M1 ve M3 EnvFusion trafik tahminlerini karşılaştırın.
          </p>
          <div className="banner-actions">
            <Link to="/forecast" className="btn btn-primary">
              <BrainCircuit size={16} /> Tahmin ekranına git
            </Link>
            <Link to="/photo" className="btn btn-ghost">
              Fotoğraf analizi <ArrowUpRight size={15} />
            </Link>
            <Link to="/video" className="btn btn-ghost">
              Video analizi <ArrowUpRight size={15} />
            </Link>
          </div>
        </div>
        <div className="banner-telemetry" aria-label="Sistem telemetri özeti">
          <div className="telemetry-head">
            <span>ÇALIŞMA ORTAMI ÖZETİ</span>
            <span className={`telemetry-badge ${!health ? "offline" : health.status === "ok" ? "online" : "degraded"}`}>
              {!health ? "ÇEVRİMDIŞI" : health.status === "ok" ? "HAZIR" : "KISMİ"}
            </span>
          </div>
          <div className="telemetry-row">
            <span>API Şeması</span>
            <b>v{health?.schema_version || "—"}</b>
          </div>
          <div className="telemetry-row">
            <span>Bölgesel Izgara</span>
            <b>TaxiBJ 32×32 · UTC+8</b>
          </div>
          <div className="telemetry-row">
            <span>Aktif Modüller</span>
            <b>{health ? `${readyCount} / ${featureCards.length} hazır` : "Bağlantı bekleniyor"}</b>
          </div>
          <div className="telemetry-row">
            <span>Tahmin Modelleri</span>
            <b>SwinLSTM M1 &amp; M3 EnvFusion</b>
          </div>
        </div>
      </div>

      <div className="section-title">
        <div>
          <h2>Sistem özeti</h2>
          <p>GET /health üzerinden alınan güncel sunucu bilgileri</p>
        </div>
        <span className={`pill ${systemPill.cls}`}>
          <span className="pill-dot" /> {systemPill.label}
        </span>
      </div>

      <div className="stats-grid">
        <StatCard
          label="Sistem durumu"
          value={!health ? "Bağlantı yok" : health.status === "ok" ? "Aktif" : "Kısmi (Degraded)"}
          note={health ? `Backend v${health.app_version} · Şema v${health.schema_version}` : "/health yanıt vermiyor"}
          icon={<Server size={19} />}
          tone="green"
        />
        <StatCard
          label="Hazır bileşenler"
          value={health ? `${readyCount} / ${featureCards.length}` : "—"}
          note="Fotoğraf, Video, M1 ve M3 bağımsız izlenir"
          icon={<BrainCircuit size={19} />}
          tone="purple"
        />
        <StatCard
          label="Aktif video işleri"
          value={health ? String(health.active_jobs) : "—"}
          note="Arka planda işlenen video görevleri"
          icon={<Clapperboard size={19} />}
          tone="orange"
        />
        <StatCard
          label="Çalışma süresi"
          value={health ? formatUptime(health.uptime_seconds) : "—"}
          note="Sunucu çalışma süresi"
          icon={<Gauge size={19} />}
          tone="blue"
        />
      </div>

      {error && (
        <div className="alert alert-error">
          {error} — Backend çalıştırıldığında bileşen durumları otomatik olarak güncellenir.
        </div>
      )}

      {health?.status === "degraded" && (
        <div className="alert alert-warning">
          Sistem kısmi (degraded) durumda: hazır olmayan özellikler kapalı kalırken, hazır olan özellikler normal şekilde kullanılabilir.
        </div>
      )}

      <div className="dashboard-grid">
        {/* Bağımsız bileşen/model durumları (F06 — sahte grafik yok!) */}
        <section className="panel">
          <div className="panel-heading">
            <div>
              <h3>
                <Cpu size={17} /> Bağımsız bileşen ve model durumları
              </h3>
              <p>Her özellik kendi model durumu ve türüyle (Gerçek / Simülasyon - Mock / Devre dışı) ayrı raporlanır</p>
            </div>
            <span className="date-chip">
              <Clock3 size={13} /> Canlı /health
            </span>
          </div>

          <div className="feature-status-grid">
            {featureCards.map((item) => {
              const badge = getFeatureStatusBadge(item.status);
              return (
                <Link to={item.to} className="feature-status-card" key={item.key}>
                  <div className="feature-status-top">
                    <b>{item.title}</b>
                    <span className={`pill ${pillClassForTone(badge.tone)}`}>
                      <span className="pill-dot" /> {badge.label}
                    </span>
                  </div>
                  <p>{item.subtitle}</p>
                  <div className="feature-status-meta">
                    <span>Sürüm: <b>{item.status?.model_version || "—"}</b></span>
                    {item.status?.error && item.status.backend !== "off" && (
                      <span className="text-red-soft">{item.status.error}</span>
                    )}
                  </div>
                </Link>
              );
            })}
          </div>
        </section>

        <section className="panel quick-panel">
          <div className="panel-heading">
            <div>
              <h3>Hızlı işlemler</h3>
              <p>Analiz ve tahmin modüllerine geçiş yapın</p>
            </div>
          </div>
          <div className="quick-list">
            <Link to="/photo" className="quick-item">
              <div className="quick-icon cyan">
                <Camera size={19} />
              </div>
              <div>
                <b>Fotoğraf analizi</b>
                <small>ROI seç, araç kutularını ve doluluğu ölç</small>
              </div>
              <ArrowUpRight size={16} />
            </Link>
            <Link to="/video" className="quick-item">
              <div className="quick-icon violet">
                <Clapperboard size={19} />
              </div>
              <div>
                <b>Video analizi</b>
                <small>5 sn pencerelerle gözlenen doluluk grafiği</small>
              </div>
              <ArrowUpRight size={16} />
            </Link>
            <Link to="/forecast" className="quick-item">
              <div className="quick-icon amber">
                <BrainCircuit size={19} />
              </div>
              <div>
                <b>Trafik tahmini (M1 / M3)</b>
                <small>32×32 ısı haritaları, karşılaştırma ve hava senaryosu</small>
              </div>
              <ArrowUpRight size={16} />
            </Link>
          </div>
        </section>
      </div>
    </>
  );
}
