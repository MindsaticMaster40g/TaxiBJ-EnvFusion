from contextvars import ContextVar

# Her HTTP isteği için üretilen id; loglarda ve hata yanıtlarında kullanılır.
request_id_var: ContextVar[str] = ContextVar("request_id", default="-")
