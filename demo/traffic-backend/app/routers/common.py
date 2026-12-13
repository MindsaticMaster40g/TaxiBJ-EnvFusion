from app.schemas import ErrorResponse

_DESC = {
    404: "Job / örnek bulunamadı (başka oturuma ait job'lar da 404 döner)",
    409: "Idempotency-Key farklı bir istekle zaten kullanıldı",
    410: "Job sonucunun saklama süresi (30 dk) doldu",
    413: "Dosya / istek boyut sınırını aşıyor",
    415: "Desteklenmeyen veya bozuk dosya biçimi / kodek",
    422: "Doğrulama hatası (ROI, süre, çözünürlük, zaman damgası, bağlam, şema...)",
    429: "Analiz kuyruğu dolu",
    500: "Model hatası veya sözleşmeye uymayan model çıktısı",
    503: "İlgili özellik/model kullanılamıyor (details.feature, details.reason: disabled | load_failed)",
}


def errors(*codes: int) -> dict:
    return {c: {"model": ErrorResponse, "description": _DESC[c]} for c in codes}
