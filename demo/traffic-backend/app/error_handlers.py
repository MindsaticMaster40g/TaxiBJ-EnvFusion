from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from starlette.exceptions import HTTPException as StarletteHTTPException

from app.deps import get_request_id
from app.errors import ApiError, error_body

HTTP_CODES = {
    400: "BAD_REQUEST",
    404: "NOT_FOUND",
    405: "METHOD_NOT_ALLOWED",
    413: "FILE_TOO_LARGE",
    415: "UNSUPPORTED_MEDIA_TYPE",
}


def install_error_handlers(app: FastAPI) -> None:
    # X-Request-ID başlığını RequestContextMiddleware ekler; burada eklenmez (çift başlık olmasın).
    @app.exception_handler(ApiError)
    async def _api_error(request: Request, exc: ApiError):
        return JSONResponse(
            status_code=exc.status_code,
            content=error_body(get_request_id(request), exc.code, exc.message, exc.details),
            headers=exc.headers,
        )

    @app.exception_handler(RequestValidationError)
    async def _validation(request: Request, exc: RequestValidationError):
        # Girdi değerleri ("input") yanıta/loga YAZILMAZ: büyük veya hassas olabilir.
        details = [
            {"loc": [str(p) for p in e.get("loc", ())], "message": e.get("msg"), "type": e.get("type")}
            for e in exc.errors()
        ]
        return JSONResponse(
            status_code=422,
            content=error_body(get_request_id(request), "VALIDATION_ERROR", "İstek doğrulanamadı.", details),
        )

    @app.exception_handler(StarletteHTTPException)
    async def _http(request: Request, exc: StarletteHTTPException):
        code = HTTP_CODES.get(exc.status_code, "HTTP_ERROR")
        message = {404: "Kaynak bulunamadı.", 405: "Bu yöntem desteklenmiyor."}.get(exc.status_code, "İstek işlenemedi.")
        return JSONResponse(
            status_code=exc.status_code,
            content=error_body(get_request_id(request), code, message),
            headers=getattr(exc, "headers", None),
        )
