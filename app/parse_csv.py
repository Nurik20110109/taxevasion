from __future__ import annotations

import csv
import io
from dataclasses import dataclass
from datetime import datetime
from decimal import Decimal, InvalidOperation
from typing import Any, Optional

from .risk import Txn


@dataclass(frozen=True)
class CsvSchema:
    date_col: str
    description_col: str
    amount_col: Optional[str] = None
    inflow_col: Optional[str] = None
    outflow_col: Optional[str] = None
    date_format: str = "auto"  # auto | yyyy-mm-dd | dd.mm.yyyy


def sniff_headers(file_bytes: bytes, encoding: str = "utf-8") -> list[str]:
    text = file_bytes.decode(encoding, errors="replace")
    buf = io.StringIO(text)
    reader = csv.reader(buf)
    for row in reader:
        if not row:
            continue
        return [c.strip() for c in row]
    return []


def _parse_date(raw: str, mode: str) -> datetime.date:
    s = raw.strip()
    if not s:
        raise ValueError("empty date")
    if mode == "yyyy-mm-dd":
        return datetime.strptime(s, "%Y-%m-%d").date()
    if mode == "dd.mm.yyyy":
        return datetime.strptime(s, "%d.%m.%Y").date()

    # auto
    for fmt in ("%Y-%m-%d", "%d.%m.%Y", "%d/%m/%Y", "%m/%d/%Y", "%Y/%m/%d"):
        try:
            return datetime.strptime(s, fmt).date()
        except ValueError:
            continue
    # last resort: try ISO datetime prefix
    try:
        return datetime.fromisoformat(s).date()
    except ValueError as e:
        raise ValueError(f"unrecognized date format: {raw!r}") from e


def _parse_decimal(raw: str) -> Decimal:
    s = raw.strip()
    if not s:
        return Decimal("0")
    # common formats: "1 234,56" or "1234.56"
    s = s.replace("\u00a0", " ").replace(" ", "")
    if s.count(",") == 1 and s.count(".") == 0:
        s = s.replace(",", ".")
    try:
        return Decimal(s)
    except InvalidOperation as e:
        raise ValueError(f"invalid number: {raw!r}") from e


def parse_csv(
    file_bytes: bytes,
    schema: CsvSchema,
    encoding: str = "utf-8",
    delimiter: str = ",",
    max_rows: int = 200_000,
) -> tuple[list[Txn], list[str]]:
    """
    Returns (txns, warnings).
    """
    warnings: list[str] = []
    text = file_bytes.decode(encoding, errors="replace")
    buf = io.StringIO(text)
    reader = csv.DictReader(buf, delimiter=delimiter)

    if not reader.fieldnames:
        raise ValueError("CSV файлында тақырып (header) жолы жоқ")

    txns: list[Txn] = []
    for idx, row in enumerate(reader, start=2):  # 1=header
        if idx > max_rows:
            warnings.append(f"Шектеу: тек алғашқы {max_rows} жол өңделді.")
            break

        try:
            d_raw = (row.get(schema.date_col) or "").strip()
            desc = (row.get(schema.description_col) or "").strip()
            posted = _parse_date(d_raw, schema.date_format)

            if schema.amount_col:
                amt = _parse_decimal(row.get(schema.amount_col) or "")
            else:
                inflow = _parse_decimal(row.get(schema.inflow_col or "") or "")
                outflow = _parse_decimal(row.get(schema.outflow_col or "") or "")
                amt = inflow - outflow

            if amt == 0 and not desc:
                continue

            txns.append(Txn(posted_date=posted, description=desc, amount=amt))
        except Exception as e:  # keep parsing
            warnings.append(f"{idx}-жол: қате салдарынан өткізіліп кетті: {e}")
            continue

    return txns, warnings


def normalize_schema(form: dict[str, Any]) -> CsvSchema:
    date_col = (form.get("date_col") or "").strip()
    description_col = (form.get("description_col") or "").strip()
    amount_col = (form.get("amount_col") or "").strip() or None
    inflow_col = (form.get("inflow_col") or "").strip() or None
    outflow_col = (form.get("outflow_col") or "").strip() or None
    date_format = (form.get("date_format") or "auto").strip()

    if not date_col or not description_col:
        raise ValueError("date және description бағандарын көрсету керек.")
    if amount_col:
        return CsvSchema(
            date_col=date_col,
            description_col=description_col,
            amount_col=amount_col,
            inflow_col=None,
            outflow_col=None,
            date_format=date_format,
        )
    if not inflow_col or not outflow_col:
        raise ValueError("amount бағанын немесе inflow + outflow жұбын көрсетіңіз.")
    return CsvSchema(
        date_col=date_col,
        description_col=description_col,
        amount_col=None,
        inflow_col=inflow_col,
        outflow_col=outflow_col,
        date_format=date_format,
    )

