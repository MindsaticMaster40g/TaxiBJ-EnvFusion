import type { FeatureStatus, ModelBackendType } from "../types/api";

export type BadgeTone = "green" | "amber" | "red" | "gray";

export interface StatusBadge {
  label: string;
  tone: BadgeTone;
}

/**
 * F06: Bağımsız özellik / model durum etiketi:
 * - backend === "off" -> Devre dışı (gri)
 * - ready === false   -> Model kullanılamıyor (kırmızı)
 * - backend === "mock"-> Simülasyon - Mock (turuncu)
 * - backend === "real"-> Gerçek model (yeşil)
 */
export function getFeatureStatusBadge(status?: Pick<FeatureStatus, "ready" | "backend"> | null): StatusBadge {
  if (!status) {
    return { label: "Model kullanılamıyor", tone: "red" };
  }
  if (status.backend === "off") {
    return { label: "Devre dışı", tone: "gray" };
  }
  if (!status.ready) {
    return { label: "Model kullanılamıyor", tone: "red" };
  }
  if (status.backend === "mock") {
    return { label: "Simülasyon - Mock", tone: "amber" };
  }
  if (status.backend === "real") {
    return { label: "Gerçek model", tone: "green" };
  }
  return { label: status.backend, tone: "gray" };
}

/**
 * Analiz yanıtındaki doğrudan `model_backend` alanından etiket üretir.
 */
export function getResultBackendBadge(backend?: ModelBackendType | null): StatusBadge {
  if (backend === "real") return { label: "Gerçek model", tone: "green" };
  if (backend === "mock") return { label: "Simülasyon - Mock", tone: "amber" };
  if (backend === "off") return { label: "Devre dışı", tone: "gray" };
  return { label: "Model türü bilinmiyor", tone: "red" };
}

export type SampleSourceKind = "synthetic" | "verified" | "unknown";

const SYNTHETIC_SOURCES = new Set(["synthetic-demo", "synthetic"]);
const VERIFIED_TAXIBJ_SOURCES = new Set([
  "taxibj",
  "taxibj-verified",
  "verified-taxibj",
  "taxibj-real",
]);

/**
 * F05: Örnek veri kaynağını kesin kaynak adı eşleşmesiyle sınıflandırır.
 * Alt dize (includes) kullanılmaz; "unverified" veya tanınmayan değerler asla gerçek veri sayılmaz.
 */
export function classifySampleSource(source?: string | null): SampleSourceKind {
  const normalized = (source ?? "").trim().toLowerCase();
  if (!normalized) {
    return "unknown";
  }
  if (SYNTHETIC_SOURCES.has(normalized)) {
    return "synthetic";
  }
  if (VERIFIED_TAXIBJ_SOURCES.has(normalized)) {
    return "verified";
  }
  return "unknown";
}

/**
 * Veri kaynağı etiketini model türünden bağımsız üretir (F05):
 * - synthetic -> Sentetik örnek
 * - verified  -> Gerçek TaxiBJ verisi
 * - unknown   -> Kaynak belirsiz
 */
export function getSampleSourceBadge(source?: string | null): StatusBadge {
  const kind = classifySampleSource(source);
  if (kind === "synthetic") return { label: "Sentetik örnek", tone: "amber" };
  if (kind === "verified") return { label: "Gerçek TaxiBJ verisi", tone: "green" };
  return { label: "Kaynak belirsiz", tone: "gray" };
}

export function getTargetRowLabels(source?: string | null): { title: string; subtitle: string } {
  const kind = classifySampleSource(source);
  if (kind === "synthetic") {
    return {
      title: "Sentetik hedef",
      subtitle: "Sentetik hedef haritaları (gerçek TaxiBJ verisi değil)",
    };
  }
  if (kind === "verified") {
    return {
      title: "Gerçek değerler",
      subtitle: "Doğrulanmış TaxiBJ hedef haritaları",
    };
  }
  return {
    title: "Hedef değerler (kaynak belirsiz)",
    subtitle: "Bu örneğin veri kaynağı doğrulanmadı",
  };
}

export function pillClassForTone(tone: BadgeTone): string {
  switch (tone) {
    case "green":
      return "pill-green";
    case "amber":
      return "pill-amber";
    case "red":
      return "pill-red";
    default:
      return "pill-gray";
  }
}

const beijingTimeFormatter = new Intl.DateTimeFormat("tr-TR", {
  timeZone: "Asia/Shanghai",
  hour: "2-digit",
  minute: "2-digit",
  hour12: false,
});

const beijingDateTimeFormatter = new Intl.DateTimeFormat("tr-TR", {
  timeZone: "Asia/Shanghai",
  year: "numeric",
  month: "2-digit",
  day: "2-digit",
  hour: "2-digit",
  minute: "2-digit",
  hour12: false,
});

export function formatBeijingTime(iso?: string | null): string {
  if (!iso) return "—";
  const d = new Date(iso);
  if (Number.isNaN(d.getTime())) return iso;
  return beijingTimeFormatter.format(d);
}

export function formatBeijingDateTime(iso?: string | null): string {
  if (!iso) return "—";
  const d = new Date(iso);
  if (Number.isNaN(d.getTime())) return iso;
  return `${beijingDateTimeFormatter.format(d)} (Pekin, UTC+8)`;
}

export function formatNumber(v: number | null | undefined, digits = 2): string {
  if (v == null || !Number.isFinite(v)) return "—";
  return v.toFixed(digits);
}
