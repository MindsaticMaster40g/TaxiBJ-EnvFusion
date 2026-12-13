import { useEffect, useMemo, useRef, useState } from "react";
import {
  AlertTriangle,
  BrainCircuit,
  Clock3,
  Cloud,
  Columns2,
  Database,
  GitCompare,
  Layers,
  Loader2,
  Play,
  RefreshCw,
} from "lucide-react";
import PageHeader from "../components/PageHeader";
import HeatmapGrid, { HeatmapLegend, computeGridRange } from "../components/HeatmapGrid";
import {
  createForecast,
  getFlowModels,
  getFlowSampleDetail,
  getFlowSamples,
  getFlowScenarios,
} from "../services/traffic";
import type {
  ContextMode,
  FlowForecastRequest,
  FlowForecastResponse,
  FlowModelId,
  FlowModelInfo,
  SampleDetailResponse,
  SampleSummary,
} from "../types/api";
import {
  formatBeijingDateTime,
  formatBeijingTime,
  formatNumber,
  getFeatureStatusBadge,
  getResultBackendBadge,
  getSampleSourceBadge,
  getTargetRowLabels,
  pillClassForTone,
} from "../utils/modelStatus";
import { ApiRequestError } from "../services/api";

const SCENARIO_LABELS: Record<string, string> = {
  clear: "Açık / Güneşli (clear)",
  rain: "Yağmurlu (rain)",
  snow: "Karlı (snow)",
  fog: "Sisli (fog)",
};

export default function Forecast() {
  const [models, setModels] = useState<FlowModelInfo[]>([]);
  const [samples, setSamples] = useState<SampleSummary[]>([]);
  const [scenarios, setScenarios] = useState<string[]>([]);

  const [selectedSampleId, setSelectedSampleId] = useState<string>("");
  const [selectedModel, setSelectedModel] = useState<FlowModelId>("m1");
  const [contextMode, setContextMode] = useState<ContextMode>("observed");
  const [selectedScenario, setSelectedScenario] = useState<string>("");
  const [channel, setChannel] = useState<0 | 1>(0);

  const [sampleDetail, setSampleDetail] = useState<SampleDetailResponse | null>(null);
  const [forecastResult, setForecastResult] = useState<FlowForecastResponse | null>(null);
  const [compareResult, setCompareResult] = useState<{
    m1: FlowForecastResponse;
    m3: FlowForecastResponse;
  } | null>(null);

  const [loadingInit, setLoadingInit] = useState(true);
  const [loadingSample, setLoadingSample] = useState(false);
  const [runningForecast, setRunningForecast] = useState(false);
  const [runningCompare, setRunningCompare] = useState(false);
  const [error, setError] = useState("");
  const [sampleError, setSampleError] = useState("");
  const [refreshNonce, setRefreshNonce] = useState(0);

  const requestAbortRef = useRef<AbortController | null>(null);

  const loadInitial = async () => {
    requestAbortRef.current?.abort();
    setLoadingInit(true);
    setError("");
    setForecastResult(null);
    setCompareResult(null);
    try {
      const [modelsRes, samplesRes] = await Promise.all([getFlowModels(), getFlowSamples()]);
      setModels(modelsRes.models || []);
      setSamples(samplesRes.samples || []);

      const firstSample = samplesRes.samples[0] || null;
      const readyM3 = modelsRes.models.find((m) => m.id === "m3" && m.ready);
      const readyM1 = modelsRes.models.find((m) => m.id === "m1" && m.ready);
      const readyAny = modelsRes.models.find((m) => m.ready);
      // İlk örnekte hava geçmişi yoksa ve M1 hazırsa M1 ile başla (F06)
      const defaultModel = (
        firstSample && !firstSample.has_context && readyM1
          ? "m1"
          : readyM3?.id || readyAny?.id || modelsRes.default || "m1"
      ) as FlowModelId;
      setSelectedModel(defaultModel);

      if (samplesRes.samples.length > 0) {
        setSelectedSampleId((prev) =>
          prev && samplesRes.samples.some((s) => s.id === prev) ? prev : samplesRes.samples[0].id
        );
      } else {
        setSelectedSampleId("");
      }
      setRefreshNonce((n) => n + 1);

      // M3 senaryolarını backend'den dinamik olarak al
      try {
        const scenRes = await getFlowScenarios("m3");
        const list = scenRes.scenarios || [];
        setScenarios(list);
        if (list.length > 0) {
          setSelectedScenario((prev) => (prev && list.includes(prev) ? prev : scenRes.default || list[0]));
        }
      } catch {
        const m3Info = modelsRes.models.find((m) => m.id === "m3");
        const fallback = m3Info?.supports.scenarios || [];
        setScenarios(fallback);
        if (fallback.length > 0) setSelectedScenario(fallback[0]);
      }
    } catch (e) {
      setError(e instanceof Error ? e.message : "Tahmin servisleri yüklenemedi.");
    } finally {
      setLoadingInit(false);
    }
  };

  useEffect(() => {
    void loadInitial();
    return () => {
      requestAbortRef.current?.abort();
    };
  }, []);

  // Seçilen örnek değişince eski tahmin/karşılaştırma sonuçlarını temizle ve örnek detayını getir
  useEffect(() => {
    requestAbortRef.current?.abort();
    setForecastResult(null);
    setCompareResult(null);
    setError("");
    setSampleError("");
    if (!selectedSampleId) {
      setSampleDetail(null);
      return;
    }
    const ctrl = new AbortController();
    setLoadingSample(true);
    getFlowSampleDetail(selectedSampleId, ctrl.signal)
      .then((detail) => {
        setSampleDetail(detail);
      })
      .catch((e) => {
        if (e instanceof ApiRequestError && e.aborted) return;
        setSampleDetail(null);
        setSampleError(e instanceof Error ? e.message : "Örnek detayı yüklenemedi.");
      })
      .finally(() => {
        if (!ctrl.signal.aborted) setLoadingSample(false);
      });
    return () => ctrl.abort();
  }, [selectedSampleId, refreshNonce]);

  const handleModelChange = (next: FlowModelId) => {
    requestAbortRef.current?.abort();
    setSelectedModel(next);
    setForecastResult(null);
    setCompareResult(null);
    setError("");
  };

  const handleModeChange = (next: ContextMode) => {
    setContextMode(next);
    setForecastResult(null);
    if (next === "scenario") {
      setCompareResult(null);
    }
    setError("");
  };

  const selectedModelInfo = useMemo(
    () => models.find((m) => m.id === selectedModel) || null,
    [models, selectedModel]
  );
  const m1Info = useMemo(() => models.find((m) => m.id === "m1") || null, [models]);
  const m3Info = useMemo(() => models.find((m) => m.id === "m3") || null, [models]);
  const selectedSampleSummary = useMemo(
    () => samples.find((s) => s.id === selectedSampleId) || null,
    [samples, selectedSampleId]
  );

  // F06: has_context=false veya 4 meteoroloji gözlemi eksikse M3 tahmini ve karşılaştırma kapatılır.
  const hasWeatherHistory = useMemo(() => {
    if (selectedSampleSummary && !selectedSampleSummary.has_context) return false;
    if (sampleDetail) {
      const wh = sampleDetail.context?.weather_history;
      if (!Array.isArray(wh) || wh.length !== 4) return false;
    }
    return true;
  }, [selectedSampleSummary, sampleDetail]);

  const usesContext = selectedModelInfo ? selectedModelInfo.requires.context : selectedModel === "m3";
  const isHypothetical = usesContext && contextMode === "scenario";
  const busy = runningForecast || runningCompare || loadingSample;

  // F04: Biri mock diğeri real ise karşılaştırmayı kapat; ikisi de mock ise simülasyon uyarısı göster.
  const compareBackendMismatch = Boolean(
    m1Info?.ready && m3Info?.ready && m1Info.backend !== m3Info.backend
  );
  const compareBothMock = Boolean(
    m1Info?.ready && m3Info?.ready && m1Info.backend === "mock" && m3Info.backend === "mock"
  );

  const m3BlockedByMissingContext = selectedModel === "m3" && !hasWeatherHistory;

  const canForecast =
    !busy &&
    Boolean(selectedSampleId) &&
    Boolean(selectedModelInfo?.ready) &&
    !m3BlockedByMissingContext &&
    (!isHypothetical || Boolean(selectedScenario));

  const canCompare =
    !busy &&
    Boolean(selectedSampleId) &&
    hasWeatherHistory &&
    !isHypothetical &&
    !compareBackendMismatch &&
    Boolean(m1Info?.ready) &&
    Boolean(m3Info?.ready);

  const compareDisabledReason = useMemo(() => {
    if (!hasWeatherHistory) {
      return "Bu örnekte dört geçmiş hava gözlemi eksik olduğu için M3 ve karşılaştırma kapalıdır.";
    }
    if (isHypothetical) {
      return "Varsayımsal hava senaryolarında başarı karşılaştırması ve hata haritası kapalıdır.";
    }
    if (compareBackendMismatch && m1Info && m3Info) {
      const m1Label = getFeatureStatusBadge(m1Info).label;
      const m3Label = getFeatureStatusBadge(m3Info).label;
      return `Karşılaştırma kapalı: M1 (${m1Label}) ve M3 (${m3Label}) farklı model türlerinde çalışıyor. Adil karşılaştırma için iki model aynı türde olmalıdır.`;
    }
    if (!m1Info?.ready || !m3Info?.ready) {
      return "Karşılaştırma için hem M1 hem de M3 modellerinin hazır olması gerekir.";
    }
    return "";
  }, [hasWeatherHistory, isHypothetical, compareBackendMismatch, m1Info, m3Info]);

  const runSingleForecast = async () => {
    if (!canForecast) return;
    requestAbortRef.current?.abort();
    const ctrl = new AbortController();
    requestAbortRef.current = ctrl;

    setRunningForecast(true);
    setError("");
    setCompareResult(null);

    const payload: FlowForecastRequest =
      selectedModel === "m1"
        ? { model: "m1", sample_id: selectedSampleId }
        : contextMode === "scenario"
          ? {
              model: "m3",
              sample_id: selectedSampleId,
              context: { mode: "scenario", scenario: selectedScenario },
            }
          : {
              model: "m3",
              sample_id: selectedSampleId,
              context: { mode: "observed" },
            };

    try {
      const res = await createForecast(payload, ctrl.signal);
      setForecastResult(res);
    } catch (e) {
      if (e instanceof ApiRequestError && e.aborted) return;
      setForecastResult(null);
      setError(e instanceof Error ? e.message : "Tahmin oluşturulamadı.");
    } finally {
      if (!ctrl.signal.aborted) setRunningForecast(false);
    }
  };

  const runCompare = async () => {
    if (!canCompare) return;
    requestAbortRef.current?.abort();
    const ctrl = new AbortController();
    requestAbortRef.current = ctrl;

    setRunningCompare(true);
    setError("");
    setForecastResult(null);

    try {
      const [m1Res, m3Res] = await Promise.all([
        createForecast({ model: "m1", sample_id: selectedSampleId }, ctrl.signal),
        createForecast(
          { model: "m3", sample_id: selectedSampleId, context: { mode: "observed" } },
          ctrl.signal
        ),
      ]);
      if (m1Res.model_backend !== m3Res.model_backend) {
        setCompareResult(null);
        setError(
          `Karşılaştırma iptal edildi: M1 (${getResultBackendBadge(m1Res.model_backend).label}) ve M3 (${getResultBackendBadge(m3Res.model_backend).label}) farklı model türlerinde yanıt verdi.`
        );
        return;
      }
      setCompareResult({ m1: m1Res, m3: m3Res });
    } catch (e) {
      if (e instanceof ApiRequestError && e.aborted) return;
      setCompareResult(null);
      setError(e instanceof Error ? e.message : "Model karşılaştırması başarısız oldu.");
    } finally {
      if (!ctrl.signal.aborted) setRunningCompare(false);
    }
  };

  // Ortak renk ölçeği: geçmiş + tahmin + hedef (ve varsa karşılaştırmadaki M1/M3 tahminleri)
  const trafficScale = useMemo(() => {
    const grids: (number[][] | undefined)[] = [];
    if (sampleDetail) {
      for (const h of sampleDetail.history) grids.push(h.channels[channel]);
      if (sampleDetail.actual) {
        for (const a of sampleDetail.actual) grids.push(a.channels[channel]);
      }
    }
    if (forecastResult) {
      for (const f of forecastResult.forecasts) grids.push(f.channels[channel]);
    }
    if (compareResult) {
      for (const f of compareResult.m1.forecasts) grids.push(f.channels[channel]);
      for (const f of compareResult.m3.forecasts) grids.push(f.channels[channel]);
    }
    return computeGridRange(grids);
  }, [sampleDetail, forecastResult, compareResult, channel]);

  // F03: Hata haritaları için M1 ve M3'ü kapsayan ayrı ortak renk ölçeği (0 .. maxError)
  const errorScale = useMemo(() => {
    const grids: (number[][] | undefined)[] = [];
    if (forecastResult) {
      for (const f of forecastResult.forecasts) {
        if (f.error) grids.push(f.error.channels[channel]);
      }
    }
    if (compareResult) {
      for (const f of compareResult.m1.forecasts) {
        if (f.error) grids.push(f.error.channels[channel]);
      }
      for (const f of compareResult.m3.forecasts) {
        if (f.error) grids.push(f.error.channels[channel]);
      }
    }
    const r = computeGridRange(grids);
    return { min: 0, max: Math.max(r.max, 0.1) };
  }, [forecastResult, compareResult, channel]);

  const activeSource = sampleDetail?.source ?? selectedSampleSummary?.source;
  const sampleSourceBadge = getSampleSourceBadge(activeSource);
  const targetRowLabels = getTargetRowLabels(activeSource);
  const channelLabel = channel === 0 ? "Inflow (Kanal 0)" : "Outflow (Kanal 1)";

  const warnings = useMemo(() => {
    if (forecastResult?.warnings?.length) return forecastResult.warnings;
    if (compareResult) {
      return [...(compareResult.m1.warnings || []), ...(compareResult.m3.warnings || [])];
    }
    return [];
  }, [forecastResult, compareResult]);

  const compareHasErrorMaps = Boolean(
    compareResult &&
      !isHypothetical &&
      sampleDetail?.actual &&
      compareResult.m1.forecasts.some((f) => f.error !== null) &&
      compareResult.m3.forecasts.some((f) => f.error !== null)
  );

  const compareResultIsMock = Boolean(
    compareResult &&
      compareResult.m1.model_backend === "mock" &&
      compareResult.m3.model_backend === "mock"
  );

  return (
    <>
      <PageHeader
        eyebrow="ÖNGÖRÜ ANALİTİĞİ"
        title="Trafik tahmini"
        description="TaxiBJ 32×32 trafik akış haritaları üzerinde M1 ve M3 EnvFusion modellerini çalıştırın, ısı haritalarını ve hata metriklerini karşılaştırın."
        action={
          <button className="btn btn-secondary" onClick={() => void loadInitial()} disabled={busy}>
            <RefreshCw size={15} className={loadingInit ? "spin" : ""} /> Verileri yenile
          </button>
        }
      />

      {/* Model durum özeti bandı */}
      <div className="forecast-models-strip">
        {models.map((m) => {
          const badge = getFeatureStatusBadge(m);
          return (
            <div className={`panel model-chip-card ${selectedModel === m.id ? "selected" : ""}`} key={m.id}>
              <div>
                <strong>{m.id.toUpperCase()}</strong>
                <small>{m.name}</small>
                <div className="model-chip-version">{m.model_version || m.error || "Sürüm yok"}</div>
              </div>
              <span className={`pill ${pillClassForTone(badge.tone)}`}>
                <span className="pill-dot" /> {badge.label}
              </span>
            </div>
          );
        })}
      </div>

      {/* Kontrol paneli */}
      <section className="panel forecast-controls-panel">
        <div className="panel-heading">
          <div>
            <h3>
              <BrainCircuit size={17} /> Tahmin parametreleri
            </h3>
            <p>
              Örnek kesit, model, kanal ve hava senaryosu seçin. Tüm zaman damgaları Pekin yerel saatine (UTC+8) göre gösterilir.
            </p>
          </div>
          {sampleDetail && (
            <div className="badge-group">
              <span className={`pill ${pillClassForTone(sampleSourceBadge.tone)}`}>
                <Database size={11} /> {sampleSourceBadge.label}
              </span>
              <span className="pill pill-purple">
                <Clock3 size={11} /> {formatBeijingDateTime(sampleDetail.reference_time)}
              </span>
            </div>
          )}
        </div>

        <div className="forecast-controls-grid">
          {/* 1. TaxiBJ örnek zaman seçimi (F05: aynı kaynak etiketi) */}
          <div className="control-field">
            <label className="field-label" htmlFor="sample-select">
              TaxiBJ örnek zaman kesiti
            </label>
            <div className="select-wrap">
              <Database size={16} />
              <select
                id="sample-select"
                value={selectedSampleId}
                disabled={busy || samples.length === 0}
                onChange={(e) => setSelectedSampleId(e.target.value)}
              >
                {samples.length === 0 ? (
                  <option value="">Örnek bulunamadı</option>
                ) : (
                  samples.map((s) => {
                    const srcLabel = getSampleSourceBadge(s.source).label;
                    const ctxNote = s.has_context ? "" : " · Hava geçmişi yok";
                    return (
                      <option key={s.id} value={s.id}>
                        {s.title} ({formatBeijingTime(s.reference_time)} · {srcLabel}{ctxNote})
                      </option>
                    );
                  })
                )}
              </select>
            </div>
          </div>

          {/* 2. M1 / M3 model seçimi (F06: hava geçmişi yoksa M3 kilitli, M1 erişilebilir) */}
          <div className="control-field">
            <label className="field-label" htmlFor="model-select">
              Tahmin modeli
            </label>
            <div className="select-wrap">
              <BrainCircuit size={16} />
              <select
                id="model-select"
                value={selectedModel}
                disabled={busy || models.length === 0}
                onChange={(e) => handleModelChange(e.target.value as FlowModelId)}
              >
                {models.map((m) => {
                  const blockedByContext = m.id === "m3" && !hasWeatherHistory;
                  const note = !m.ready
                    ? " (Hazır değil)"
                    : blockedByContext
                      ? " (4 hava gözlemi eksik)"
                      : "";
                  return (
                    <option key={m.id} value={m.id} disabled={!m.ready || blockedByContext}>
                      {m.id.toUpperCase()} — {m.name}
                      {note}
                    </option>
                  );
                })}
              </select>
            </div>
          </div>

          {/* 3. Inflow / Outflow kanal seçimi */}
          <div className="control-field">
            <label className="field-label">Trafik kanalı (ısı haritası görünümü)</label>
            <div className="segmented-control">
              <button
                type="button"
                className={channel === 0 ? "active" : ""}
                onClick={() => setChannel(0)}
              >
                <Layers size={14} /> Inflow (Kanal 0)
              </button>
              <button
                type="button"
                className={channel === 1 ? "active" : ""}
                onClick={() => setChannel(1)}
              >
                <Layers size={14} /> Outflow (Kanal 1)
              </button>
            </div>
          </div>

          {/* 4. Gerçek gözlem / varsayımsal hava senaryosu */}
          <div className="control-field">
            <label className="field-label">
              Hava bağlamı{" "}
              {!usesContext && <span className="text-muted">(M1 için devre dışı)</span>}
              {usesContext && !hasWeatherHistory && <span className="text-muted">(Hava geçmişi yok)</span>}
            </label>
            <div className="segmented-control">
              <button
                type="button"
                disabled={!usesContext || !hasWeatherHistory || busy}
                className={usesContext && hasWeatherHistory && contextMode === "observed" ? "active" : ""}
                onClick={() => handleModeChange("observed")}
              >
                Gerçek gözlem
              </button>
              <button
                type="button"
                disabled={!usesContext || !hasWeatherHistory || busy || scenarios.length === 0}
                className={usesContext && hasWeatherHistory && contextMode === "scenario" ? "active" : ""}
                onClick={() => handleModeChange("scenario")}
              >
                Varsayımsal senaryo
              </button>
            </div>
          </div>

          {/* 5. Dinamik senaryo seçici (yalnızca M3 + scenario + hava geçmişi varsa) */}
          <div className="control-field">
            <label className="field-label" htmlFor="scenario-select">
              Hava senaryosu (M3)
            </label>
            <div className={`select-wrap ${!isHypothetical || !hasWeatherHistory ? "disabled-field" : ""}`}>
              <Cloud size={16} />
              <select
                id="scenario-select"
                value={selectedScenario}
                disabled={!isHypothetical || !hasWeatherHistory || busy || scenarios.length === 0}
                onChange={(e) => {
                  setSelectedScenario(e.target.value);
                  setForecastResult(null);
                }}
              >
                {scenarios.length === 0 ? (
                  <option value="">Senaryo listesi yok</option>
                ) : (
                  scenarios.map((s) => (
                    <option key={s} value={s}>
                      {SCENARIO_LABELS[s] || s}
                    </option>
                  ))
                )}
              </select>
            </div>
          </div>
        </div>

        {/* F06: Hava geçmişi eksik uyarısı */}
        {!hasWeatherHistory && (
          <div className="alert alert-warning warning-row">
            <AlertTriangle size={15} />
            <span>
              Bu örnekte dört geçmiş hava gözlemi (<code>weather_history</code>) eksik olduğu için <b>M3 EnvFusion</b> tahmini ve iki modelin karşılaştırması kapatıldı.{" "}
              {m1Info?.ready ? (
                <>
                  <b>M1</b> modeli yalnızca trafik haritalarıyla kullanılabilir.
                  {selectedModel === "m3" && (
                    <>
                      {" "}
                      <button
                        type="button"
                        className="inline-link-btn"
                        onClick={() => handleModelChange("m1")}
                      >
                        M1'e geç
                      </button>
                    </>
                  )}
                </>
              ) : (
                "M1 modeli şu an hazır değil."
              )}
            </span>
          </div>
        )}

        <div className="forecast-actions-row">
          <button className="btn btn-primary" disabled={!canForecast} onClick={() => void runSingleForecast()}>
            {runningForecast ? (
              <>
                <Loader2 size={16} className="spin" /> Tahmin hesaplanıyor...
              </>
            ) : (
              <>
                <Play size={16} /> Tahmin Oluştur ({selectedModel.toUpperCase()})
              </>
            )}
          </button>

          <button
            className="btn btn-secondary"
            disabled={!canCompare}
            onClick={() => void runCompare()}
            title={compareDisabledReason || "Aynı örnek üzerinde M1 ve M3 modellerini karşılaştır"}
          >
            {runningCompare ? (
              <>
                <Loader2 size={16} className="spin" /> Karşılaştırılıyor...
              </>
            ) : (
              <>
                <GitCompare size={16} /> İki Modeli Karşılaştır (M1 vs M3)
              </>
            )}
          </button>

          {compareDisabledReason && <span className="helper-inline">{compareDisabledReason}</span>}
          {!compareDisabledReason && compareBothMock && (
            <span className="helper-inline">
              Simülasyon notu: M1 ve M3 şu an Mock modda çalışıyor; karşılaştırma yalnızca entegrasyon kontrolü içindir.
            </span>
          )}
        </div>

        {error && <div className="alert alert-error">{error}</div>}
        {sampleError && <div className="alert alert-error">{sampleError}</div>}
        {warnings.map((w, idx) => (
          <div className="alert alert-warning warning-row" key={`${w.code}-${idx}`}>
            <AlertTriangle size={15} />
            <span>
              <b>{w.code}:</b> {w.message}
            </span>
          </div>
        ))}
      </section>

      {/* Renk skalaları */}
      {sampleDetail && (
        <div className="legends-grid">
          <HeatmapLegend
            label={`Ortak trafik renk skalası — ${channelLabel}`}
            description="Geçmiş, tahmin ve hedef haritaları ham akış ölçeğinde aynı skalayla gösterilir."
            min={trafficScale.min}
            max={trafficScale.max}
            palette="traffic"
          />
          <HeatmapLegend
            label={`Mutlak hata renk skalası — ${channelLabel}`}
            description="|Tahmin − Hedef| ham akış farkı (M1 ve M3 hata haritalarında ortak skala)."
            min={errorScale.min}
            max={errorScale.max}
            palette="error"
          />
        </div>
      )}

      {/* Tekil tahmin sonucu özet metrikleri */}
      {forecastResult && (
        <section className="panel forecast-summary-panel">
          <div className="panel-heading">
            <div>
              <h3>{forecastResult.model_id.toUpperCase()} tahmin özeti</h3>
              <p>
                {forecastResult.context_mode === "scenario"
                  ? `Varsayımsal hava senaryosu: ${forecastResult.weather_scenario}`
                  : forecastResult.context_used
                    ? "Dört geçmiş zaman dilimine ait meteoroloji gözlemi kullanıldı"
                    : "Yalnızca geçmiş 4 trafik haritası kullanıldı"}
              </p>
            </div>
            <div className="badge-group">
              <span className={`pill ${pillClassForTone(getResultBackendBadge(forecastResult.model_backend).tone)}`}>
                <span className="pill-dot" /> {getResultBackendBadge(forecastResult.model_backend).label}
              </span>
              <span className={`pill ${pillClassForTone(sampleSourceBadge.tone)}`}>
                {sampleSourceBadge.label}
              </span>
              {forecastResult.context?.is_hypothetical && (
                <span className="pill pill-purple">Varsayımsal analiz</span>
              )}
            </div>
          </div>

          <div className="summary-metrics-strip">
            <div className="metric-box">
              <small>Model sürümü</small>
              <strong>{forecastResult.model_version}</strong>
            </div>
            <div className="metric-box">
              <small>Tahmin süresi</small>
              <strong>{forecastResult.inference_ms.toFixed(1)} ms</strong>
            </div>
            <div className="metric-box">
              <small>Genel MAE (iki kanal ortak)</small>
              <strong>{formatNumber(forecastResult.metrics?.overall.mae, 3)}</strong>
            </div>
            <div className="metric-box">
              <small>Genel RMSE (tüm hata kareleri)</small>
              <strong>{formatNumber(forecastResult.metrics?.overall.rmse, 3)}</strong>
            </div>
            {forecastResult.metrics?.by_channel && (
              <>
                <div className="metric-box">
                  <small>Inflow MAE / RMSE</small>
                  <strong>
                    {formatNumber(forecastResult.metrics.by_channel.inflow.mae, 2)} /{" "}
                    {formatNumber(forecastResult.metrics.by_channel.inflow.rmse, 2)}
                  </strong>
                </div>
                <div className="metric-box">
                  <small>Outflow MAE / RMSE</small>
                  <strong>
                    {formatNumber(forecastResult.metrics.by_channel.outflow.mae, 2)} /{" "}
                    {formatNumber(forecastResult.metrics.by_channel.outflow.rmse, 2)}
                  </strong>
                </div>
              </>
            )}
          </div>

          {/* F05: Hava özetinde örnek kaynak etiketi açıkça gösterilir */}
          {forecastResult.context?.weather_history && forecastResult.context.weather_history.length > 0 && (
            <div className="weather-strip">
              <div className="weather-strip-head">
                <span className="weather-strip-title">
                  Modele giren 4 meteoroloji gözlemi (Pekin yerel saati):
                </span>
                <span className={`pill ${pillClassForTone(sampleSourceBadge.tone)}`}>
                  {sampleSourceBadge.label}
                </span>
              </div>
              <div className="weather-chips">
                {forecastResult.context.weather_history.map((w, i) => (
                  <div
                    className={`weather-chip ${forecastResult.context?.is_hypothetical && i === 3 ? "overridden" : ""}`}
                    key={`${w.timestamp}-${i}`}
                  >
                    <b>{formatBeijingTime(w.timestamp)}</b>
                    <span>{w.category}</span>
                    <small>
                      {w.temperature_c.toFixed(1)} °C · {w.wind_speed_ms.toFixed(1)} m/s
                    </small>
                  </div>
                ))}
              </div>
            </div>
          )}
        </section>
      )}

      {/* M1 vs M3 Karşılaştırma Paneli (F03 + F04) */}
      {compareResult && (
        <section className="panel comparison-panel">
          <div className="panel-heading">
            <div>
              <h3>
                <Columns2 size={17} /> M1 ve M3 EnvFusion karşılaştırması
              </h3>
              <p>
                Bu ekran yalnızca seçilen tek örnek içindir; genel model başarısı olarak sunulmaz. Ufuk MAE/RMSE değerleri Inflow ve Outflow kanallarının ortak metriğidir.
              </p>
            </div>
            <div className="badge-group">
              <span className={`pill ${pillClassForTone(sampleSourceBadge.tone)}`}>{sampleSourceBadge.label}</span>
              <span className="pill pill-purple">Tek örnek karşılaştırması</span>
            </div>
          </div>

          {compareResultIsMock && (
            <div className="alert alert-warning warning-row">
              <AlertTriangle size={15} />
              <span>
                <b>Simülasyon uyarısı:</b> Hem M1 hem de M3 şu an <b>Simülasyon - Mock</b> arka ucunda çalışıyor. Bu tablo ve haritalar yalnızca entegrasyon doğrulaması içindir; gerçek akademik model başarısını göstermez.
              </span>
            </div>
          )}

          <div className="compare-meta-grid">
            <div className="compare-model-box">
              <div className="compare-model-head">
                <strong>M1 — Yalnızca trafik</strong>
                <span className={`pill ${pillClassForTone(getResultBackendBadge(compareResult.m1.model_backend).tone)}`}>
                  {getResultBackendBadge(compareResult.m1.model_backend).label}
                </span>
              </div>
              <div className="compare-model-stats">
                <span>Sürüm: <b>{compareResult.m1.model_version}</b></span>
                <span>Tahmin süresi: <b>{compareResult.m1.inference_ms.toFixed(1)} ms</b></span>
                {compareResult.m1.metrics && (
                  <span>
                    Genel MAE / RMSE: <b>{formatNumber(compareResult.m1.metrics.overall.mae, 3)}</b> /{" "}
                    <b>{formatNumber(compareResult.m1.metrics.overall.rmse, 3)}</b>
                  </span>
                )}
              </div>
            </div>

            <div className="compare-model-box">
              <div className="compare-model-head">
                <strong>M3 EnvFusion</strong>
                <span className={`pill ${pillClassForTone(getResultBackendBadge(compareResult.m3.model_backend).tone)}`}>
                  {getResultBackendBadge(compareResult.m3.model_backend).label}
                </span>
              </div>
              <div className="compare-model-stats">
                <span>Sürüm: <b>{compareResult.m3.model_version}</b></span>
                <span>Tahmin süresi: <b>{compareResult.m3.inference_ms.toFixed(1)} ms</b></span>
                {compareResult.m3.metrics && (
                  <span>
                    Genel MAE / RMSE: <b>{formatNumber(compareResult.m3.metrics.overall.mae, 3)}</b> /{" "}
                    <b>{formatNumber(compareResult.m3.metrics.overall.rmse, 3)}</b>
                  </span>
                )}
              </div>
            </div>
          </div>

          <div className="table-scroll">
            <table className="compare-table">
              <thead>
                <tr>
                  <th>Ufuk</th>
                  <th>Hedef saat (Pekin)</th>
                  <th>M1 MAE (ortak)</th>
                  <th>M3 MAE (ortak)</th>
                  <th>M1 RMSE (ortak)</th>
                  <th>M3 RMSE (ortak)</th>
                </tr>
              </thead>
              <tbody>
                {compareResult.m1.forecasts.map((f1, i) => {
                  const f3 = compareResult.m3.forecasts[i];
                  const m1Mae = f1.error?.mae ?? null;
                  const m3Mae = f3?.error?.mae ?? null;
                  const m1Rmse = f1.error?.rmse ?? null;
                  const m3Rmse = f3?.error?.rmse ?? null;
                  const m1MaeBetter = m1Mae != null && m3Mae != null && m1Mae < m3Mae;
                  const m3MaeBetter = m1Mae != null && m3Mae != null && m3Mae < m1Mae;
                  const m1RmseBetter = m1Rmse != null && m3Rmse != null && m1Rmse < m3Rmse;
                  const m3RmseBetter = m1Rmse != null && m3Rmse != null && m3Rmse < m1Rmse;
                  return (
                    <tr key={f1.horizon_minutes}>
                      <td><strong>+{f1.horizon_minutes} dk</strong></td>
                      <td>{formatBeijingTime(f1.target_time)}</td>
                      <td className={m1MaeBetter ? "metric-better" : ""}>{formatNumber(m1Mae, 3)}</td>
                      <td className={m3MaeBetter ? "metric-better" : ""}>{formatNumber(m3Mae, 3)}</td>
                      <td className={m1RmseBetter ? "metric-better" : ""}>{formatNumber(m1Rmse, 3)}</td>
                      <td className={m3RmseBetter ? "metric-better" : ""}>{formatNumber(m3Rmse, 3)}</td>
                    </tr>
                  );
                })}
              </tbody>
            </table>
          </div>
          <p className="helper-text">
            Not: Bu tablo yalnızca seçili tek örnek üzerindeki karşılaştırmadır ve genel model başarısı yerine geçmez. Düşük hata değeri yeşil vurgulanır; M3 daha yüksek hata verirse gerçek değer olduğu gibi gösterilir. Genel RMSE, ufuk RMSE'lerinin aritmetik ortalaması değil backend'in tüm hata kareleri üzerinden hesapladığı değerdir.
          </p>

          {/* M1 ve M3 tahmin ısı haritaları karşılaştırması */}
          <div className="heatmap-row-block">
            <div className="heatmap-row-label">
              <b>M1 Tahmin Haritaları</b>
              <span>{channelLabel}</span>
            </div>
            <div className="heatmap-grid-4">
              {compareResult.m1.forecasts.map((f) => (
                <HeatmapGrid
                  key={`cmp-m1-${f.horizon_minutes}`}
                  grid={f.channels[channel]}
                  min={trafficScale.min}
                  max={trafficScale.max}
                  title={`+${f.horizon_minutes} dk`}
                  subtitle={formatBeijingTime(f.target_time)}
                  footer={f.error ? `Ortak MAE ${f.error.mae.toFixed(2)} · RMSE ${f.error.rmse.toFixed(2)}` : undefined}
                />
              ))}
            </div>
          </div>

          <div className="heatmap-row-block">
            <div className="heatmap-row-label">
              <b>M3 EnvFusion Tahmin Haritaları</b>
              <span>{channelLabel}</span>
            </div>
            <div className="heatmap-grid-4">
              {compareResult.m3.forecasts.map((f) => (
                <HeatmapGrid
                  key={`cmp-m3-${f.horizon_minutes}`}
                  grid={f.channels[channel]}
                  min={trafficScale.min}
                  max={trafficScale.max}
                  title={`+${f.horizon_minutes} dk`}
                  subtitle={formatBeijingTime(f.target_time)}
                  footer={f.error ? `Ortak MAE ${f.error.mae.toFixed(2)} · RMSE ${f.error.rmse.toFixed(2)}` : undefined}
                />
              ))}
            </div>
          </div>

          {/* F03: Hem M1 hem M3 için dörder mutlak hata haritası (aynı ortak hata renk ölçeğiyle) */}
          {compareHasErrorMaps ? (
            <>
              <div className="heatmap-row-block">
                <div className="heatmap-row-label">
                  <b>M1 Mutlak Hata Haritaları</b>
                  <span>{channelLabel} · M1 ve M3 ortak hata ölçeği</span>
                </div>
                <div className="heatmap-grid-4">
                  {compareResult.m1.forecasts.map((f) =>
                    f.error ? (
                      <HeatmapGrid
                        key={`cmp-err-m1-${f.horizon_minutes}`}
                        grid={f.error.channels[channel]}
                        min={errorScale.min}
                        max={errorScale.max}
                        palette="error"
                        title={`M1 Hata +${f.horizon_minutes} dk`}
                        subtitle={formatBeijingTime(f.target_time)}
                        footer={`Ortak MAE ${f.error.mae.toFixed(2)} · RMSE ${f.error.rmse.toFixed(2)}`}
                      />
                    ) : null
                  )}
                </div>
              </div>

              <div className="heatmap-row-block">
                <div className="heatmap-row-label">
                  <b>M3 EnvFusion Mutlak Hata Haritaları</b>
                  <span>{channelLabel} · M1 ve M3 ortak hata ölçeği</span>
                </div>
                <div className="heatmap-grid-4">
                  {compareResult.m3.forecasts.map((f) =>
                    f.error ? (
                      <HeatmapGrid
                        key={`cmp-err-m3-${f.horizon_minutes}`}
                        grid={f.error.channels[channel]}
                        min={errorScale.min}
                        max={errorScale.max}
                        palette="error"
                        title={`M3 Hata +${f.horizon_minutes} dk`}
                        subtitle={formatBeijingTime(f.target_time)}
                        footer={`Ortak MAE ${f.error.mae.toFixed(2)} · RMSE ${f.error.rmse.toFixed(2)}`}
                      />
                    ) : null
                  )}
                </div>
              </div>
            </>
          ) : (
            <div className="alert alert-info">
              Bu örnekte hedef haritası (actual) bulunmadığı veya senaryo modu etkin olduğu için M1/M3 hata haritaları üretilmedi.
            </div>
          )}
        </section>
      )}

      {/* 4 Satırlı Gerçek 32x32 Isı Haritası Görünümü */}
      {loadingSample ? (
        <div className="panel loading-box">
          <Loader2 size={22} className="spin" /> Örnek kesit ve 32×32 haritalar yükleniyor...
        </div>
      ) : sampleDetail ? (
        <section className="panel heatmaps-section">
          <div className="panel-heading">
            <div>
              <h3>32×32 Trafik akış ısı haritaları — {sampleDetail.title}</h3>
              <p>
                Aktif kanal: {channelLabel} · Zamanlar Pekin yerel saatindedir (UTC+8) · Hücre değerini görmek için harita üzerine gelin.
              </p>
            </div>
            <span className={`pill ${pillClassForTone(sampleSourceBadge.tone)}`}>
              {sampleSourceBadge.label}
            </span>
          </div>

          {/* Örnekteki 4 meteoroloji gözlemi önizlemesi (F05: aynı kaynak etiketi) */}
          {sampleDetail.context?.weather_history && sampleDetail.context.weather_history.length > 0 && !forecastResult && (
            <div className="weather-strip weather-strip-top">
              <div className="weather-strip-head">
                <span className="weather-strip-title">
                  Örnekteki 4 geçmiş meteoroloji gözlemi (Pekin yerel saati):
                </span>
                <span className={`pill ${pillClassForTone(sampleSourceBadge.tone)}`}>
                  {sampleSourceBadge.label}
                </span>
              </div>
              <div className="weather-chips">
                {sampleDetail.context.weather_history.map((w, i) => (
                  <div className="weather-chip" key={`sample-wh-${w.timestamp}-${i}`}>
                    <b>{formatBeijingTime(w.timestamp)}</b>
                    <span>{w.category}</span>
                    <small>
                      {w.temperature_c.toFixed(1)} °C · {w.wind_speed_ms.toFixed(1)} m/s
                    </small>
                  </div>
                ))}
              </div>
            </div>
          )}

          {/* Satır 1: Geçmiş trafik */}
          <div className="heatmap-row-block">
            <div className="heatmap-row-label">
              <b>Geçmiş trafik</b>
              <span>4 × 30 dk gözlem · {sampleSourceBadge.label}</span>
            </div>
            <div className="heatmap-grid-4">
              {sampleDetail.history.map((item, idx) => (
                <HeatmapGrid
                  key={`hist-${idx}`}
                  grid={item.channels[channel]}
                  min={trafficScale.min}
                  max={trafficScale.max}
                  title={formatBeijingTime(item.timestamp)}
                  subtitle={`Gözlem ${idx + 1}/4`}
                />
              ))}
            </div>
          </div>

          {/* Satır 2: Tahmin (tekil tahmin oluşturulduysa) */}
          {forecastResult && (
            <div className="heatmap-row-block">
              <div className="heatmap-row-label">
                <b>Tahmin ({forecastResult.model_id.toUpperCase()})</b>
                <span>+30 / +60 / +90 / +120 dk</span>
              </div>
              <div className="heatmap-grid-4">
                {forecastResult.forecasts.map((item) => (
                  <HeatmapGrid
                    key={`pred-${item.horizon_minutes}`}
                    grid={item.channels[channel]}
                    min={trafficScale.min}
                    max={trafficScale.max}
                    title={`+${item.horizon_minutes} dk`}
                    subtitle={formatBeijingTime(item.target_time)}
                    footer={
                      item.error
                        ? `Ortak MAE ${item.error.mae.toFixed(2)} · RMSE ${item.error.rmse.toFixed(2)}`
                        : "Varsayımsal / hedefsiz"
                    }
                  />
                ))}
              </div>
            </div>
          )}

          {/* Satır 3: Hedef haritaları (F05: sentetik örnekte "Sentetik hedef" yazar) */}
          <div className="heatmap-row-block">
            <div className="heatmap-row-label">
              <b>{targetRowLabels.title}</b>
              <span>
                {sampleDetail.actual ? targetRowLabels.subtitle : "Bu örnekte hedef haritası yok"} · {sampleSourceBadge.label}
              </span>
            </div>
            {sampleDetail.actual ? (
              <div className="heatmap-grid-4">
                {sampleDetail.actual.map((item, idx) => (
                  <HeatmapGrid
                    key={`act-${idx}`}
                    grid={item.channels[channel]}
                    min={trafficScale.min}
                    max={trafficScale.max}
                    title={`+${(idx + 1) * 30} dk`}
                    subtitle={formatBeijingTime(item.timestamp)}
                  />
                ))}
              </div>
            ) : (
              <div className="alert alert-info">Bu örnek için hedef (actual) haritaları bulunmuyor.</div>
            )}
          </div>

          {/* Satır 4: Hata haritaları (error null ise hata vermez) */}
          {forecastResult && (
            <div className="heatmap-row-block">
              <div className="heatmap-row-label">
                <b>Hata haritaları</b>
                <span>|Tahmin − Hedef| (ayrı renk ölçeği)</span>
              </div>
              {forecastResult.forecasts.some((f) => f.error !== null) ? (
                <div className="heatmap-grid-4">
                  {forecastResult.forecasts.map((item) =>
                    item.error ? (
                      <HeatmapGrid
                        key={`err-${item.horizon_minutes}`}
                        grid={item.error.channels[channel]}
                        min={errorScale.min}
                        max={errorScale.max}
                        palette="error"
                        title={`+${item.horizon_minutes} dk`}
                        subtitle={formatBeijingTime(item.target_time)}
                        footer={`Ortak MAE ${item.error.mae.toFixed(2)} · RMSE ${item.error.rmse.toFixed(2)}`}
                      />
                    ) : (
                      <div className="heatmap-card empty-heatmap" key={`err-null-${item.horizon_minutes}`}>
                        <strong>+{item.horizon_minutes} dk</strong>
                        <span className="text-muted">Hata verisi yok</span>
                      </div>
                    )
                  )}
                </div>
              ) : (
                <div className="alert alert-info">
                  {forecastResult.context_mode === "scenario"
                    ? "Varsayımsal hava senaryosu modunda hedef değerlerle hata haritası hesaplanmaz."
                    : "Bu tahmin için hata haritası bulunmuyor (hedef yok)."}
                </div>
              )}
            </div>
          )}
        </section>
      ) : null}
    </>
  );
}
