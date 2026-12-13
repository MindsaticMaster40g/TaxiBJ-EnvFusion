"""TaxiBJ zaman kodlarını Pekin saatinde dilim başlangıçlarına çevirir."""

from datetime import datetime, timedelta, timezone

from traffic_model.config import STEP_MINUTES


BEIJING = timezone(timedelta(hours=8))
STEP = timedelta(minutes=STEP_MINUTES)
SLOTS_PER_DAY = timedelta(days=1) // STEP


def parse_timestamp(code: bytes | str) -> datetime:
    if isinstance(code, bytes):
        code = code.decode("ascii")
    if len(code) != 10 or not code.isascii() or not code.isdigit():
        raise ValueError(f"Geçersiz TaxiBJ zaman kodu: {code!r}")

    day = datetime.strptime(code[:8], "%Y%m%d").replace(tzinfo=BEIJING)
    slot = int(code[8:])
    if not 1 <= slot <= SLOTS_PER_DAY:
        raise ValueError(f"Geçersiz zaman dilimi: {code!r}")

    # TaxiBJ'de 01 gece yarısında başlayan ilk dilimdir.
    return day + (slot - 1) * STEP


def parse_timestamps(codes) -> list[datetime]:
    return [parse_timestamp(code) for code in codes]
