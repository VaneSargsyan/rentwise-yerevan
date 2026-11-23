import json
from pathlib import Path

from ..governance.operational_authorization import require_operational_acquisition, AcquisitionDenied

API_URL = "https://wse.am/api/properties"


class SourceError(ValueError):
    """Safe error message: never includes response bodies or contact fields."""


def make_session():
    """Legacy constructor is blocked before any network-capable import/init."""
    _require_wse()


def _require_wse():
    try:
        require_operational_acquisition('wse', 'wse-public-properties', 'yerevan-active-rentals')
    except AcquisitionDenied as error:
        raise SourceError(str(error)) from None


def retry_configuration():
    """Offline metadata only; no session, adapter, retries or timers created."""
    return dict(total=2, status_forcelist=(429, 500, 502, 503, 504),
                respect_retry_after_header=True, timeout=(10, 45))


def validate_payload(payload):
    # Expected local-fixture shape only; current live contract is unverified.
    # Fail closed on pagination/envelope changes.
    if not isinstance(payload, list) or not all(isinstance(row, dict) for row in payload):
        raise SourceError("WSE response must be a list of property objects")
    return payload


def _decode_json(content):
    def unique(pairs):
        result={}
        for key,value in pairs:
            if key in result:raise ValueError('Duplicate JSON member')
            result[key]=value
        return result
    def finite_only(value):raise ValueError('Nonfinite JSON literal')
    return json.loads(content,object_pairs_hook=unique,parse_constant=finite_only)


def read_fixture(path):
    try:
        return validate_payload(_decode_json(Path(path).read_text(encoding="utf-8")))
    except (OSError, UnicodeError, ValueError):
        raise SourceError("Cannot read valid WSE JSON fixture") from None


def parse_property_response(content_type, content):
    """Parse already-available JSON bytes/text only; performs no acquisition."""
    if not isinstance(content_type, str) or content_type.split(';',1)[0].strip().lower() != 'application/json':
        raise SourceError('WSE response is not application/json')
    try:
        return validate_payload(_decode_json(content))
    except (ValueError, TypeError, UnicodeError):
        raise SourceError('WSE response contains invalid JSON or schema') from None


def fetch_properties(session=None):
    """All live acquisition denied, including caller-provided sessions."""
    _require_wse()
