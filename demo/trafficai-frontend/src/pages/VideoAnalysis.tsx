import { useCallback, useEffect, useRef, useState } from "react";
import { Clapperboard, FileVideo, Loader2, Play, RefreshCw, RotateCcw, Square, UploadCloud } from "lucide-react";
import {
  Area,
  CartesianGrid,
  ComposedChart,
  Line,
  ReferenceArea,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import PageHeader from "../components/PageHeader";
import ROICanvas, { type Point } from "../components/ROICanvas";
import { ApiRequestError } from "../services/api";
import { cancelVideoJob, getHealth, getVideoJob, startVideo } from "../services/traffic";
import type { FeatureStatus, VideoJob } from "../types/api";
import { getFeatureStatusBadge, getResultBackendBadge, pillClassForTone } from "../utils/modelStatus";

function samePoints(a: Point[], b: Point[]): boolean {
  if (a.length !== b.length) return false;
  for (let i = 0; i < a.length; i++) {
    if (a[i].x !== b[i].x || a[i].y !== b[i].y) return false;
  }
  return true;
}

export default function VideoAnalysis() {
  const [file, setFile] = useState<File | null>(null);
  const [preview, setPreview] = useState("");
  const [points, setPoints] = useState<Point[]>([]);
  const [job, setJob] = useState<VideoJob | null>(null);
  const [busy, setBusy] = useState(false);
  const [canceling, setCanceling] = useState(false);
  const [error, setError] = useState("");
  const [videoStatus, setVideoStatus] = useState<FeatureStatus | null>(null);
  const [healthOffline, setHealthOffline] = useState(false);

  // F01 & F02: Eski HTTP isteklerinin veya busy değişiminin yeni ekranı/sonucu silmesini önleyen referanslar
  const timerRef = useRef<number | null>(null);
  const pollAbortRef = useRef<AbortController | null>(null);
  const activeJobIdRef = useRef<string | null>(null);
  const requestSeqRef = useRef(0);
  const pointsRef = useRef<Point[]>([]);
  const fileInputRef = useRef<HTMLInputElement | null>(null);

  const stopPolling = useCallback(() => {
    if (timerRef.current !== null) {
      window.clearTimeout(timerRef.current);
      timerRef.current = null;
    }
    if (pollAbortRef.current) {
      pollAbortRef.current.abort();
      pollAbortRef.current = null;
    }
  }, []);

  useEffect(() => {
    getHealth()
      .then((h) => {
        setHealthOffline(false);
        setVideoStatus(h.features?.video ?? null);
      })
      .catch(() => {
        setHealthOffline(true);
        setVideoStatus(null);
      });
  }, []);

  useEffect(() => {
    return () => {
      if (preview) URL.revokeObjectURL(preview);
    };
  }, [preview]);

  useEffect(() => {
    return () => {
      requestSeqRef.current += 1;
      activeJobIdRef.current = null;
      stopPolling();
    };
  }, [stopPolling]);

  // F01: Sabit referanslı geri çağrı — yalnızca ROI gerçekten değiştiğinde sonucu temizler.
  const onRoiChange = useCallback((next: Point[]) => {
    if (samePoints(pointsRef.current, next)) return;
    pointsRef.current = next;
    setPoints(next);
    setJob(null);
  }, []);

  const clearVideoState = useCallback(() => {
    requestSeqRef.current += 1;
    activeJobIdRef.current = null;
    stopPolling();
    pointsRef.current = [];
    setBusy(false);
    setCanceling(false);
    setError("");
    setJob(null);
    setPoints([]);
  }, [stopPolling]);

  const choose = (f?: File) => {
    if (!f || busy || canceling) return;
    if (fileInputRef.current) {
      fileInputRef.current.value = "";
    }
    if (f.type !== "video/mp4") {
      setError("Yalnızca MP4 video yükleyebilirsiniz.");
      return;
    }
    if (f.size > 100 * 1024 * 1024) {
      setError("Video en fazla 100 MB olabilir.");
      return;
    }
    clearVideoState();
    setFile(f);
    setPreview(URL.createObjectURL(f));
  };

  const removeVideo = () => {
    if (busy || canceling) return;
    if (fileInputRef.current) {
      fileInputRef.current.value = "";
    }
    clearVideoState();
    setFile(null);
    setPreview("");
  };

  const poll = useCallback(
    async (id: string, seq: number) => {
      if (activeJobIdRef.current !== id || requestSeqRef.current !== seq) return;
      pollAbortRef.current?.abort();
      const ctrl = new AbortController();
      pollAbortRef.current = ctrl;

      try {
        const current = await getVideoJob(id, ctrl.signal);
        if (ctrl.signal.aborted || activeJobIdRef.current !== id || requestSeqRef.current !== seq) return;
        setJob(current);
        if (current.poll_after_ms !== null && ["queued", "running"].includes(current.status)) {
          timerRef.current = window.setTimeout(() => void poll(id, seq), Math.max(500, current.poll_after_ms));
        } else {
          activeJobIdRef.current = null;
          setBusy(false);
        }
      } catch (e) {
        if (e instanceof ApiRequestError && e.aborted) return;
        if (activeJobIdRef.current !== id || requestSeqRef.current !== seq) return;
        setError(e instanceof Error ? e.message : "İş durumu alınamadı.");
        activeJobIdRef.current = null;
        setBusy(false);
      }
    },
    []
  );

  const start = async () => {
    if (!file || points.length < 3 || busy || canceling) return;
    stopPolling();
    const seq = ++requestSeqRef.current;
    activeJobIdRef.current = null;
    setBusy(true);
    setError("");
    setJob(null);
    try {
      const created = await startVideo(file, points);
      if (requestSeqRef.current !== seq) return;
      setJob(created);
      if (created.poll_after_ms !== null && ["queued", "running"].includes(created.status)) {
        activeJobIdRef.current = created.job_id;
        void poll(created.job_id, seq);
      } else {
        setBusy(false);
      }
    } catch (e) {
      if (requestSeqRef.current !== seq) return;
      setError(e instanceof Error ? e.message : "Video analizi başlatılamadı.");
      setBusy(false);
    }
  };

  const cancel = async () => {
    if (!job || canceling) return;
    const cancelingId = job.job_id;
    const seq = ++requestSeqRef.current;
    activeJobIdRef.current = null;
    stopPolling();
    setCanceling(true);
    try {
      const canceledJob = await cancelVideoJob(cancelingId);
      if (requestSeqRef.current !== seq) return;
      setJob(canceledJob);
    } catch (e) {
      if (requestSeqRef.current !== seq) return;
      setError(e instanceof Error ? e.message : "İptal başarısız.");
    } finally {
      if (requestSeqRef.current === seq) {
        setBusy(false);
        setCanceling(false);
      }
    }
  };

  const featureBadge = getFeatureStatusBadge(videoStatus);
  const jobBackendBadge = job?.model_backend ? getResultBackendBadge(job.model_backend) : null;

  // F08: Geçersiz/belirsiz pencereler 0 değil null; gerçek 0 korunur; video bittikten sonra tahmin çizilmez.
  const chartData = (job?.result?.timeline ?? []).map((point) => {
    const isOk = point.status === "ok";
    return {
      t_seconds: point.t_seconds,
      end_seconds: point.t_seconds + (point.window_seconds || 5),
      window_seconds: point.window_seconds || 5,
      status: point.status,
      uncertain_reason: point.uncertain_reason,
      vehicle_count: isOk ? point.vehicle_count : null,
      coverage_percent:
        isOk && point.coverage_ratio !== null ? Number((point.coverage_ratio * 100).toFixed(1)) : null,
    };
  });

  const invalidBands = chartData.filter((d) => d.status !== "ok");

  return (
    <>
      <PageHeader
        eyebrow="VİDEO İŞLEME"
        title="Video analizi"
        description="Trafik videosunu yükleyin, analiz alanını seçin ve 5 saniyelik gözlenen doluluk/araç özetlerini takip edin."
        action={
          !healthOffline ? (
            <span className={`pill ${pillClassForTone(featureBadge.tone)}`}>
              <span className="pill-dot" /> Video modeli: {featureBadge.label}
            </span>
          ) : (
            <span className="pill pill-red">
              <span className="pill-dot" /> Backend bağlantısı yok
            </span>
          )
        }
      />

      {videoStatus && !videoStatus.ready && (
        <div className="alert alert-warning">
          Video analizi özelliği şu an hazır değil ({featureBadge.label}). İstek gönderildiğinde sunucu 503 döndürecektir.
        </div>
      )}

      <div className="analysis-layout">
        <section className="panel upload-panel">
          <div className="panel-heading">
            <div>
              <h3>
                <FileVideo size={17} /> Video kaynağı
              </h3>
              <p>MP4 / H.264 video dosyası (video sonrası gelecek tahmini çizilmez)</p>
            </div>
          </div>

          <input
            ref={fileInputRef}
            type="file"
            accept="video/mp4"
            style={{ display: "none" }}
            disabled={busy || canceling}
            onChange={(e) => choose(e.target.files?.[0])}
          />

          {!preview ? (
            <label className="dropzone">
              <input type="file" accept="video/mp4" onChange={(e) => choose(e.target.files?.[0])} />
              <div className="drop-icon">
                <UploadCloud size={25} />
              </div>
              <b>Videoyu buraya sürükleyin</b>
              <span>veya bilgisayarınızdan seçin</span>
              <small>MP4 / H.264 · 5–60 saniye · Maksimum 100 MB · Maks. 1920×1080</small>
            </label>
          ) : (
            <>
              <div className="video-preview">
                <video src={preview} controls />
                <div className="video-preview-bar">
                  <span className="video-file-name">
                    {file?.name} {file ? `(${(file.size / 1024 / 1024).toFixed(2)} MB)` : ""}
                  </span>
                  <div className="video-preview-actions">
                    <button
                      type="button"
                      className="btn btn-secondary btn-compact"
                      disabled={busy || canceling}
                      onClick={() => fileInputRef.current?.click()}
                      title={busy ? "Analiz sürerken video değiştirilemez" : "Başka bir MP4 video seç"}
                    >
                      <RefreshCw size={13} /> Videoyu değiştir
                    </button>
                    <button
                      type="button"
                      className="icon-button"
                      disabled={busy || canceling}
                      onClick={removeVideo}
                      title={busy ? "Analiz sürerken video kaldırılamaz" : "Videoyu kaldır"}
                    >
                      <RotateCcw size={14} />
                    </button>
                  </div>
                </div>
              </div>
              <ROICanvas src={preview} mediaType="video" onChange={onRoiChange} disabled={busy || canceling} />
            </>
          )}

          {error && <div className="alert alert-error">{error}</div>}

          <div className="button-row">
            <button
              className="btn btn-primary"
              disabled={!file || points.length < 3 || busy || canceling || (videoStatus !== null && !videoStatus.ready)}
              onClick={() => void start()}
            >
              {busy ? (
                <>
                  <Loader2 size={16} className="spin" /> İşleniyor
                </>
              ) : (
                <>
                  <Play size={16} /> Analizi başlat
                </>
              )}
            </button>
            {job && ["queued", "running"].includes(job.status) && (
              <button className="btn btn-danger" onClick={() => void cancel()} disabled={canceling}>
                <Square size={15} /> {canceling ? "İptal ediliyor..." : "İptal et"}
              </button>
            )}
          </div>
        </section>

        <section className="panel result-panel">
          <div className="panel-heading">
            <div>
              <h3>
                <Clapperboard size={17} /> İşlem durumu ve gözlem özeti
              </h3>
              <p>Arka plan video görevi (5 saniyelik özet pencereleri)</p>
            </div>
            {jobBackendBadge && (
              <span className={`pill ${pillClassForTone(jobBackendBadge.tone)}`}>
                <span className="pill-dot" /> {jobBackendBadge.label}
              </span>
            )}
          </div>

          {!job ? (
            <div className="empty-result">
              <div className="empty-orbit">
                <Clapperboard size={27} />
              </div>
              <b>Bekleyen video görevi yok</b>
              <p>Video analizi başlatıldığında ilerleme ve 5 saniyelik gözlem grafiği burada gösterilecek.</p>
            </div>
          ) : (
            <>
              <div className="job-status">
                <span className={`status-light ${job.status === "succeeded" ? "online" : ""}`} />
                <b>
                  {
                    {
                      queued: "Sırada bekliyor",
                      running: "Video analiz ediliyor",
                      succeeded: "Analiz tamamlandı",
                      failed: "Analiz başarısız",
                      canceled: "İptal edildi",
                    }[job.status]
                  }
                </b>
                <strong>{job.progress}%</strong>
              </div>
              <div className="progress-track">
                <div style={{ width: `${job.progress}%` }} />
              </div>
              <div className="job-id">
                İş kimliği <code>{job.job_id}</code>
              </div>

              {job.error && <div className="alert alert-error">{job.error.message}</div>}

              {job.status === "succeeded" && job.result?.status === "uncertain" && (
                <div className="alert alert-warning">
                  Belirsiz video sonucu: {job.result.uncertain_reason || "Yeterli geçerli ölçüm penceresi bulunamadı."}
                </div>
              )}

              {job.status === "succeeded" && job.result && (
                <>
                  <div className="result-metrics">
                    <div>
                      <small>Ortalama araç sayısı</small>
                      <strong>
                        {job.result.vehicle_count_avg === null
                          ? "Ölçülemedi"
                          : job.result.vehicle_count_avg === 0
                            ? "0 (Boş)"
                            : job.result.vehicle_count_avg.toFixed(1)}
                      </strong>
                    </div>
                    <div>
                      <small>Maksimum araç sayısı</small>
                      <strong>
                        {job.result.vehicle_count_max === null ? "Ölçülemedi" : String(job.result.vehicle_count_max)}
                      </strong>
                    </div>
                    <div>
                      <small>Geçerli analiz oranı</small>
                      <strong>%{Math.round(job.result.valid_ratio * 100)}</strong>
                    </div>
                    <div>
                      <small>Ölçülemeyen süre</small>
                      <strong>{job.result.uncertain_seconds.toFixed(1)} sn</strong>
                    </div>
                  </div>

                  {chartData.length > 0 && (
                    <div className="timeline-chart">
                      <div className="timeline-chart-head">
                        <h4>Gözlenen doluluk ve araç sayısı (5 sn pencereler)</h4>
                        {invalidBands.length > 0 && (
                          <span className="pill pill-gray">Gri alanlar: ölçülemeyen aralıklar</span>
                        )}
                      </div>
                      <div style={{ width: "100%", height: 240 }}>
                        <ResponsiveContainer>
                          <ComposedChart data={chartData}>
                            <CartesianGrid stroke="#DFC7A7" strokeDasharray="3 4" />
                            <XAxis
                              dataKey="t_seconds"
                              type="number"
                              domain={["dataMin", "dataMax"]}
                              tickFormatter={(v) => `${v} sn`}
                              tick={{ fill: "#5A453B", fontSize: 11 }}
                            />
                            <YAxis
                              yAxisId="left"
                              domain={[0, 100]}
                              unit="%"
                              tick={{ fill: "#5A453B", fontSize: 11 }}
                            />
                            <YAxis
                              yAxisId="right"
                              orientation="right"
                              allowDecimals={false}
                              tick={{ fill: "#5A453B", fontSize: 11 }}
                            />
                            <Tooltip
                              contentStyle={{
                                background: "#1B110E",
                                border: "1px solid #4B0F0B",
                                borderRadius: 8,
                                color: "#FBF4E8",
                                fontSize: 12,
                                boxShadow: "0 8px 24px rgba(33, 22, 18, 0.2)",
                              }}
                              itemStyle={{ color: "#F4E5CE" }}
                              labelStyle={{ color: "#E49655", fontWeight: 700, marginBottom: 4 }}
                              labelFormatter={(v) => {
                                const pt = chartData.find((d) => d.t_seconds === Number(v));
                                if (!pt) return `${v} sn`;
                                const statusLabel =
                                  pt.status === "ok"
                                    ? "Geçerli"
                                    : pt.status === "uncertain"
                                      ? "Belirsiz"
                                      : "Geçersiz";
                                return `${pt.t_seconds}–${pt.end_seconds} sn (${pt.window_seconds} sn pencere · ${statusLabel})`;
                              }}
                              formatter={(value, name) => [
                                value == null ? "Ölçülemedi" : name === "Doluluk oranı" ? `%${value}` : `${value} araç`,
                                name,
                              ]}
                            />
                            {invalidBands.map((band) => (
                              <ReferenceArea
                                key={`band-${band.t_seconds}`}
                                yAxisId="left"
                                x1={band.t_seconds}
                                x2={band.end_seconds}
                                fill="#9A8577"
                                fillOpacity={0.24}
                              />
                            ))}
                            <Area
                              yAxisId="left"
                              type="monotone"
                              dataKey="coverage_percent"
                              name="Doluluk oranı"
                              stroke="#A61C14"
                              fill="#A61C14"
                              fillOpacity={0.18}
                              strokeWidth={2.2}
                              connectNulls={false}
                            />
                            <Line
                              yAxisId="right"
                              type="monotone"
                              dataKey="vehicle_count"
                              name="Araç sayısı"
                              stroke="#C87528"
                              strokeWidth={2.2}
                              dot={{ r: 3.5, fill: "#E49655", stroke: "#4B0F0B", strokeWidth: 1.5 }}
                              connectNulls={false}
                            />
                          </ComposedChart>
                        </ResponsiveContainer>
                      </div>
                    </div>
                  )}
                </>
              )}

              <div className="result-detail">
                <span>Model sürümü</span>
                <b>{job.model_version || "—"}</b>
              </div>
              <div className="result-detail">
                <span>Model türü (yanıttan)</span>
                <b>{jobBackendBadge?.label || "—"}</b>
              </div>
              <div className="result-detail">
                <span>Yoğunluk seviyesi</span>
                <b className="density">{job.result?.density_level || "—"}</b>
              </div>
              <div className="result-detail">
                <span>İncelenen kare sayısı</span>
                <b>{job.result?.frames_analyzed ?? "—"}</b>
              </div>
              <div className="result-detail">
                <span>Video süresi</span>
                <b>{job.video.duration_seconds.toFixed(1)} sn</b>
              </div>
              <div className="result-detail">
                <span>Çözünürlük</span>
                <b>
                  {job.video.width} × {job.video.height}
                </b>
              </div>
            </>
          )}
        </section>
      </div>
    </>
  );
}
