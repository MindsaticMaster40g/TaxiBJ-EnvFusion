import { useCallback, useEffect, useState } from "react";
import { Camera, Check, FileImage, Loader2, RotateCcw, UploadCloud } from "lucide-react";
import PageHeader from "../components/PageHeader";
import ROICanvas, { type Point } from "../components/ROICanvas";
import { analyzePhoto, getHealth } from "../services/traffic";
import type { FeatureStatus, PhotoResult } from "../types/api";
import { getFeatureStatusBadge, getResultBackendBadge, pillClassForTone } from "../utils/modelStatus";

export default function PhotoAnalysis() {
  const [file, setFile] = useState<File | null>(null);
  const [preview, setPreview] = useState("");
  const [points, setPoints] = useState<Point[]>([]);
  const [result, setResult] = useState<PhotoResult | null>(null);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const [photoStatus, setPhotoStatus] = useState<FeatureStatus | null>(null);
  const [healthOffline, setHealthOffline] = useState(false);

  useEffect(() => {
    getHealth()
      .then((h) => {
        setHealthOffline(false);
        setPhotoStatus(h.features?.photo ?? null);
      })
      .catch(() => {
        setHealthOffline(true);
        setPhotoStatus(null);
      });
  }, []);

  useEffect(() => () => { if (preview) URL.revokeObjectURL(preview); }, [preview]);

  const chooseFile = (f?: File) => {
    if (!f) return;
    setError("");
    setResult(null);
    setPoints([]);
    if (!["image/jpeg", "image/png"].includes(f.type)) {
      setError("Yalnızca JPEG veya PNG fotoğraf yükleyebilirsiniz.");
      return;
    }
    if (f.size > 10 * 1024 * 1024) {
      setError("Fotoğraf en fazla 10 MB olabilir.");
      return;
    }
    setFile(f);
    setPreview(URL.createObjectURL(f));
  };

  const onPoints = useCallback((p: Point[]) => {
    setPoints(p);
    setResult(null);
  }, []);

  const submit = async () => {
    if (!file || points.length < 3) return;
    setBusy(true);
    setError("");
    setResult(null);
    try {
      setResult(await analyzePhoto(file, points));
    } catch (e) {
      setError(e instanceof Error ? e.message : "Analiz başarısız.");
    } finally {
      setBusy(false);
    }
  };

  const reset = () => {
    if (busy) return;
    setFile(null);
    setPreview("");
    setPoints([]);
    setResult(null);
    setError("");
  };

  const featureBadge = getFeatureStatusBadge(photoStatus);
  const resultBackendBadge = result ? getResultBackendBadge(result.model_backend) : null;

  const renderVehicleCount = (res: PhotoResult) => {
    if (res.vehicle_count === null) {
      return "Ölçülemedi (Belirsiz)";
    }
    if (res.vehicle_count === 0) {
      return "0 (Boş yol)";
    }
    return String(res.vehicle_count);
  };

  return (
    <>
      <PageHeader
        eyebrow="GÖRÜNTÜ İŞLEME"
        title="Fotoğraf analizi"
        description="Yol fotoğrafı yükleyin, normalize ROI alanını belirleyin; anlık araç sayımı, araç kutuları ve doluluk oranını görüntüleyin."
        action={
          !healthOffline ? (
            <span className={`pill ${pillClassForTone(featureBadge.tone)}`}>
              <span className="pill-dot" /> Fotoğraf modeli: {featureBadge.label}
            </span>
          ) : (
            <span className="pill pill-red">
              <span className="pill-dot" /> Backend bağlantısı yok
            </span>
          )
        }
      />

      {photoStatus && !photoStatus.ready && (
        <div className="alert alert-warning">
          Fotoğraf analizi özelliği şu an hazır değil ({featureBadge.label}). İstek gönderildiğinde sunucu 503 döndürecektir.
        </div>
      )}

      <div className="workflow-steps">
        <span className={file ? "step done" : "step current"}>
          <i>1</i> Görsel yükle
        </span>
        <span className={points.length >= 3 ? "step done" : file ? "step current" : "step"}>
          <i>2</i> ROI alanını seç
        </span>
        <span className={result ? "step done" : "step"}>
          <i>3</i> Sonuçları incele
        </span>
      </div>

      <div className="analysis-layout">
        <section className="panel upload-panel">
          <div className="panel-heading">
            <div>
              <h3>
                <FileImage size={17} /> Görsel kaynağı
              </h3>
              <p>Analiz edilecek yol fotoğrafını seçin (fotoğraftan ileri zaman tahmini yapılmaz)</p>
            </div>
          </div>

          {!preview ? (
            <label className="dropzone">
              <input type="file" accept="image/jpeg,image/png" onChange={(e) => chooseFile(e.target.files?.[0])} />
              <div className="drop-icon">
                <UploadCloud size={25} />
              </div>
              <b>Fotoğrafı buraya sürükleyin</b>
              <span>veya bilgisayarınızdan seçin</span>
              <small>JPEG / PNG · Maksimum 10 MB · Maksimum 20 MP</small>
            </label>
          ) : (
            <>
              <ROICanvas
                src={preview}
                onChange={onPoints}
                disabled={busy}
                detections={result?.detections || []}
                showDetections={!!result}
              />
              <div className="file-row">
                <div className="file-badge">
                  <FileImage size={17} />
                </div>
                <div>
                  <b>{file?.name}</b>
                  <small>{file ? `${(file.size / 1024 / 1024).toFixed(2)} MB` : ""}</small>
                </div>
                <button
                  className="icon-button"
                  onClick={reset}
                  disabled={busy}
                  title={busy ? "Analiz bitince kullanılabilir" : "Dosyayı kaldır"}
                >
                  <RotateCcw size={15} />
                </button>
              </div>

              {points.length > 0 && (
                <div className="roi-coords-box">
                  <small>Normalize ROI koordinatları (0–1):</small>
                  <code>
                    {points.map((p, idx) => `P${idx + 1}(${p.x.toFixed(2)}, ${p.y.toFixed(2)})`).join(" · ")}
                  </code>
                </div>
              )}
            </>
          )}

          {error && <div className="alert alert-error">{error}</div>}

          <button
            className="btn btn-primary btn-full"
            disabled={!file || points.length < 3 || busy || (photoStatus !== null && !photoStatus.ready)}
            onClick={() => void submit()}
          >
            {busy ? (
              <>
                <Loader2 className="spin" size={17} /> Analiz ediliyor...
              </>
            ) : (
              <>
                <Camera size={17} /> Fotoğrafı analiz et
              </>
            )}
          </button>
          <p className="helper-text">
            ROI alanını oluşturmak için görsel üzerinde en az 3 noktaya tıklayın. Koordinatlar 0–1 aralığında normalize olarak gönderilir.
          </p>
        </section>

        <section className="panel result-panel">
          <div className="panel-heading">
            <div>
              <h3>
                <Check size={17} /> Analiz sonuçları
              </h3>
              <p>Anlık araç sayımı, kutular ve doluluk özeti</p>
            </div>
            {resultBackendBadge && (
              <span className={`pill ${pillClassForTone(resultBackendBadge.tone)}`}>
                <span className="pill-dot" /> {resultBackendBadge.label}
              </span>
            )}
          </div>

          {!result ? (
            <div className="empty-result">
              <div className="empty-orbit">
                <Camera size={27} />
              </div>
              <b>Henüz analiz sonucu yok</b>
              <p>Fotoğraf yükleyip ROI seçtikten sonra anlık tespit sonuçları burada görüntülenecek.</p>
            </div>
          ) : (
            <>
              <div className="result-status">
                <span className={`pill ${result.status === "ok" ? "pill-green" : "pill-amber"}`}>
                  {result.status === "ok" ? "Analiz başarılı" : "Belirsiz analiz"}
                </span>
                <small>Model: {result.model_version}</small>
              </div>

              {result.status === "uncertain" && (
                <div className="alert alert-warning">
                  Belirsiz analiz uyarısı: {result.uncertain_reason || "Model bu görüntü hakkında kesin karar veremedi."} (Ölçülemeyen değer 0 olarak gösterilmez.)
                </div>
              )}

              <div className="result-metrics">
                <div>
                  <small>Tespit edilen araç</small>
                  <strong>{renderVehicleCount(result)}</strong>
                </div>
                <div>
                  <small>Doluluk yüzdesi</small>
                  <strong>
                    {result.coverage_ratio == null ? "Ölçülemedi" : `%${(result.coverage_ratio * 100).toFixed(1)}`}
                  </strong>
                </div>
                <div>
                  <small>Yoğunluk seviyesi</small>
                  <strong className="density">{result.density_level || "Belirsiz"}</strong>
                </div>
                <div>
                  <small>İşlem süresi</small>
                  <strong>{result.inference_ms == null ? "—" : `${result.inference_ms.toFixed(1)} ms`}</strong>
                </div>
              </div>

              <div className="result-detail">
                <span>Model türü (yanıttan)</span>
                <b>{resultBackendBadge?.label}</b>
              </div>
              <div className="result-detail">
                <span>Model sürümü</span>
                <b>{result.model_version}</b>
              </div>
              <div className="result-detail">
                <span>Araç kutusu sayısı</span>
                <b>{result.detections?.length ?? 0}</b>
              </div>
              <div className="result-detail">
                <span>Öneri kodu</span>
                <b>{result.advice_code || "—"}</b>
              </div>
              <div className="result-detail">
                <span>Görsel boyutu (EXIF düzeltilmiş)</span>
                <b>
                  {result.image.width} × {result.image.height}
                </b>
              </div>
              <div className="result-detail">
                <span>İstek kimliği</span>
                <b className="mono">{result.request_id.slice(0, 15)}…</b>
              </div>
            </>
          )}
        </section>
      </div>
    </>
  );
}
