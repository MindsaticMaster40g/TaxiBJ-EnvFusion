import type { ApiError } from "../types/api";

export const API_URL = (import.meta.env.VITE_API_URL || "http://localhost:8000").replace(/\/$/, "");

export class ApiRequestError extends Error {
  code?: string;
  status: number;
  requestId?: string;
  aborted?: boolean;

  constructor(message: string, status: number, code?: string, requestId?: string, aborted = false) {
    super(message);
    this.name = "ApiRequestError";
    this.status = status;
    this.code = code;
    this.requestId = requestId;
    this.aborted = aborted;
  }
}

function defaultMessageForStatus(status: number): string {
  switch (status) {
    case 404:
      return "İstenen kayıt veya örnek backend tarafında bulunamadı (404).";
    case 422:
      return "Gönderilen istek verisi doğrulamadan geçemedi (422).";
    case 500:
      return "Backend sunucusunda beklenmeyen bir hata oluştu (500).";
    case 503:
      return "İlgili yapay zekâ modeli şu an kullanılamıyor veya devre dışı (503).";
    default:
      return `İstek başarısız oldu (${status}).`;
  }
}

export async function apiRequest<T>(path: string, options: RequestInit = {}): Promise<T> {
  let response: Response;
  try {
    response = await fetch(`${API_URL}${path}`, options);
  } catch (err) {
    if (err instanceof DOMException && err.name === "AbortError") {
      throw new ApiRequestError("İstek iptal edildi.", 0, "ABORTED", undefined, true);
    }
    throw new ApiRequestError(
      `Backend'e (${API_URL}) bağlanılamadı. Sunucunun çalıştığını kontrol edin.`,
      0,
      "CONNECTION_ERROR"
    );
  }

  const data = (await response.json().catch(() => ({}))) as ApiError & Record<string, unknown>;
  if (!response.ok) {
    const serverMsg = data.error?.message;
    const message = serverMsg || defaultMessageForStatus(response.status);
    throw new ApiRequestError(message, response.status, data.error?.code, data.request_id);
  }
  return data as T;
}

export function getSessionId(): string {
  const key = "trafficai-session-id";
  let id = localStorage.getItem(key);
  if (!id) {
    id = `web-${crypto.randomUUID()}`;
    localStorage.setItem(key, id);
  }
  return id;
}
