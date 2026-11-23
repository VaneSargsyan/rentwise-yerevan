"""CBA dated USD rates; SOAP parsed with the standard library, no guessed fallback."""
from dataclasses import dataclass
from datetime import date, datetime
from decimal import Decimal, InvalidOperation
from pathlib import Path
from xml.etree import ElementTree as ET

from .wse_client import SourceError
from ..governance.operational_authorization import require_operational_acquisition, AcquisitionDenied

CBA_URL = "https://api.cba.am/exchangerates.asmx"


def decimal_number(value):
    if isinstance(value, bool) or value is None:
        raise ValueError("Expected finite number")
    try:
        number = Decimal(str(value))
    except (InvalidOperation, ValueError):
        raise ValueError("Expected finite number") from None
    if not number.is_finite():
        raise ValueError("Expected finite number")
    return number


@dataclass(frozen=True)
class ExchangeRate:
    rate: Decimal
    unit: Decimal
    effective_date: date
    source: str = CBA_URL

    def __post_init__(self):
        if (not self.rate.is_finite() or not self.unit.is_finite()
                or not 0 < self.rate <= Decimal("1e9")
                or not 0 < self.unit <= Decimal("1e9") or self.source != CBA_URL):
            raise ValueError("Invalid CBA rate")

    def convert(self, amount):
        return (decimal_number(amount) * self.rate / self.unit).quantize(Decimal("0.01"))


def parse_cba_xml(content, as_of):
    try:
        if b"<!DOCTYPE" in content.upper() or b"<!ENTITY" in content.upper():
            raise ValueError("Unsafe XML")
        root = ET.fromstring(content)
        def local(element):
            return element.tag.rsplit("}", 1)[-1]
        dates = [element.text for element in root.iter() if local(element) == "CurrentDate"]
        if len(dates) != 1:
            raise ValueError("Missing effective date")
        effective = datetime.fromisoformat(dates[0].replace("Z", "+00:00")).date()
        rows = [{local(child): child.text for child in element}
                for element in root.iter() if local(element) == "ExchangeRate"]
        usd = [row for row in rows if row.get("ISO") == "USD"]
        if len(usd) != 1 or effective > as_of or (as_of - effective).days > 7:
            raise ValueError("Missing, future, or stale USD rate")
        return ExchangeRate(decimal_number(usd[0]["Rate"]),
                            decimal_number(usd[0]["Amount"]), effective)
    except (ET.ParseError, ValueError, KeyError, TypeError, AttributeError):
        raise SourceError("Invalid, future, or stale CBA USD rate evidence") from None


def read_rate_fixture(path, as_of):
    try:
        return parse_cba_xml(Path(path).read_bytes(), as_of)
    except OSError:
        raise SourceError("Cannot read CBA rate fixture") from None


def cba_request_body(as_of):
    """Offline request serialization only; no permission or external lookup."""
    return ('<soap:Envelope xmlns:soap="http://schemas.xmlsoap.org/soap/envelope/">'
            '<soap:Body><ExchangeRatesByDateByISO xmlns="http://www.cba.am/">'
            f'<date>{as_of.isoformat()}T00:00:00</date><ISO>USD</ISO>'
            '</ExchangeRatesByDateByISO></soap:Body></soap:Envelope>').encode()


def fetch_rate(as_of, session=None):
    """External CBA lookup blocked; offline XML parsing remains available."""
    try:
        require_operational_acquisition('cba', 'cba-usd-rates', 'usd-daily-rate')
    except AcquisitionDenied as error:
        raise SourceError(str(error)) from None
