"""Local CSV contract preview. No downloader, operational grant, writer or trainer."""
import csv
import hashlib
import io
import os
import re
import stat
from collections import Counter
from datetime import date
from decimal import Decimal
from pathlib import Path
from typing import Annotated, Literal

from pydantic import Field, model_validator

from .dataset_readiness import Record, Token
from .districts import DISTRICTS, normalize_district
from ..governance.readiness import fingerprint

VERSION = 'wse-aggregate-csv-1.0.0'
SOURCE_URL = 'https://wse.am/en/indeks-arendy-erevana/2026-11'
LICENSE_URL = 'https://creativecommons.org/licenses/by/4.0/'
HEADER = ('district', 'segment', 'currency', 'median_monthly_rent', 'rent_period', 'statistic', 'sample_count')
LIMIT = 1_000_000
SHA = Annotated[str, Field(pattern=r'^[0-9a-f]{64}$')]
PUBLISHED_MAPPING_VERSION = 'wse-published-russian-1.0.0'
PUBLISHED_TITLE = ('Индекс аренды и покупки Еревана WSE.AM', 'ноябрь 2026', 'данные на 01.11.2026')
PUBLISHED_HEADER = ('район', 'квартира', 'аренда_usd_мес', 'аренда_amd_мес')
SALE_HEADER = ('район', 'продажа_usd_м2', 'продажа_amd_м2')
ENGLISH = dict(zip(('Avan', 'Arabkir', 'Ajapnyak', 'Davtashen', 'Kanaker-Zeytun', 'Kentron',
                   'Malatia-Sebastia', 'Nor Nork', 'Nork-Marash', 'Nubarashen', 'Shengavit', 'Erebuni'), DISTRICTS.values()))
ENGLISH['Achapnyak'] = ENGLISH['Ajapnyak']


class Metadata(Record):
    schema_version: Literal['wse-aggregate-csv-1.0.0'] = VERSION
    source: Literal['wse_published_rental_aggregate']
    source_url: Literal['https://wse.am/en/indeks-arendy-erevana/2026-11']
    input_kind: Literal['constructed_fixture', 'real_aggregate']
    dataset_version: Token
    publication_date: str
    publication_date_evidence: Token
    observation_date: Literal['2026-11-01']
    evaluated_on: str
    license_id: Literal['CC-BY-4.0']
    license_url: Literal['https://creativecommons.org/licenses/by/4.0/']
    license_scope: Literal['published_aggregate_only']
    license_evidence_url: Literal['https://wse.am/en/indeks-arendy-erevana/2026-11']
    attribution: Literal['WSE.AM Yerevan Rent and Sale Index, November 2026']
    changes: Literal['Canonical district mapping; separate published currencies; no conversion']
    expected_file_sha256: SHA

    @model_validator(mode='after')
    def chronology(self):
        for value in (self.publication_date, self.evaluated_on):
            if date.fromisoformat(value).isoformat() != value:
                raise ValueError('invalid_date')
        if not self.observation_date <= self.publication_date <= self.evaluated_on:
            raise ValueError('invalid_chronology')
        return self


class PreviewDenied(ValueError):
    pass


def _parse_published(data, meta):
    """Pasted source-format contract; real-file compatibility needs approved read."""
    if hashlib.sha256(data).hexdigest() != meta.expected_file_sha256:
        raise ValueError('file_hash_mismatch')
    try:
        reader = csv.reader(io.StringIO(data.decode('utf-8-sig'), newline=''), delimiter=';', strict=True)
        if tuple(next(reader, ())) != PUBLISHED_TITLE:
            raise ValueError('invalid_source_metadata_row')
        if tuple(next(reader, ())) != PUBLISHED_HEADER:
            raise ValueError('invalid_rental_header')
        parsed = []
        sales = False
        for line, row in enumerate(reader, 3):
            if len(parsed) >= 1000:
                raise ValueError('too_many_rows')
            reasons, record, key = [], None, None
            if not row or all(not cell.strip() for cell in row):
                parsed.append((line, 'excluded', ['blank_row'], None, None)); continue
            if tuple(row) == SALE_HEADER:
                sales = True
                parsed.append((line, 'excluded', ['sale_section_header'], None, None)); continue
            if sales:
                parsed.append((line, 'excluded', ['sale_section_not_rental'], None, None)); continue
            if len(row) != 4:
                reasons.append('invalid_column_count')
            else:
                district = normalize_district(row[0])
                city = row[0] == 'Весь Ереван'
                category = row[1]
                match = re.fullmatch(r'([1-9][0-9]?)-комн\.', category)
                rooms = int(match[1]) if match else None
                if category != 'Все квартиры' and (rooms is None or rooms > 30):
                    reasons.append('invalid_apartment_category')
                if district is None and not city:
                    reasons.append('invalid_district')
                if (district is not None or city) and not reasons:
                    key = ('city' if city else 'district', district, category)
                values = []
                for currency, value in zip(('USD', 'AMD'), row[2:]):
                    if value in ('', '-', '—'):
                        reasons.append('suppressed_or_missing_' + currency.lower() + '_rent'); values.append(None)
                    elif not re.fullmatch(r'(?:0|[1-9][0-9]{0,11})(?:\.[0-9]{1,6})?', value) or Decimal(value) <= 0:
                        reasons.append('invalid_' + currency.lower() + '_rent'); values.append(None)
                    else:
                        values.append(format(Decimal(value), 'f'))
                if key is not None:
                    record = dict(aggregate_scope='city' if city else 'district', city='Yerevan', district=district,
                                  apartment_category=category, rooms=rooms, rent_period='monthly',
                                  statistic='published_median_asking_rent', rent_usd_month=values[0],
                                  rent_amd_month=values[1], sample_count=None)
            parsed.append((line, 'quarantined' if reasons else 'valid_for_preview', reasons, record, key))
    except (UnicodeError, csv.Error):
        raise ValueError('malformed_csv') from None
    duplicate = Counter(key for _, _, _, _, key in parsed if key is not None)
    receipts = []
    for line, outcome, reasons, record, key in parsed:
        if key is not None and duplicate[key] > 1:
            reasons = reasons + ['duplicate_aggregate_identity']; outcome = 'quarantined'
        receipts.append(dict(source_line=line, outcome=outcome, reason_codes=sorted(reasons), record=record,
                             material_sha256=fingerprint(record) if record is not None else None))
    report = dict(schema_version=VERSION, mapping_version=PUBLISHED_MAPPING_VERSION,
                  mode='local_file_dry_run', provenance=meta.model_dump(),
                  file_sha256=meta.expected_file_sha256, byte_count=len(data),
                  source_metadata=dict(title=PUBLISHED_TITLE[0], issue='2026-11', observation_date='2026-11-01',
                                       publication_date_from_file=None),
                  records=receipts, counts=dict(sorted(Counter(r['outcome'] for r in receipts).items())),
                  reason_counts=dict(sorted(Counter(c for r in receipts for c in r['reason_codes']).items())),
                  attribution_receipt=dict(creator='WSE.AM', title=meta.attribution, source_url=SOURCE_URL,
                      license_url=LICENSE_URL, changes=meta.changes, file_sha256=meta.expected_file_sha256),
                  operational_acquisition='DENY', import_executed=False, network_accessed=False,
                  database_accessed=False, currency_conversion_performed=False, real_training_eligible=False,
                  upstream_csv_schema_verified=False)
    report['report_sha256'] = fingerprint(report)
    return report


def _parse(data, meta):
    """Internal bounded canonical-layout parser; upstream layout is NOT verified."""
    digest = hashlib.sha256(data).hexdigest()
    if digest != meta.expected_file_sha256:
        raise ValueError('file_hash_mismatch')
    try:
        text = data.decode('utf-8-sig')
        reader = csv.reader(io.StringIO(text, newline=''), delimiter=';', strict=True)
        if tuple(next(reader, ())) != HEADER:
            raise ValueError('unsupported_or_missing_columns')
        rows = []
        for line, values in enumerate(reader, 2):
            if len(rows) >= 1000:
                raise ValueError('too_many_rows')
            reasons = []
            record = None
            key = None
            if len(values) != len(HEADER):
                reasons.append('invalid_column_count')
            else:
                raw = dict(zip(HEADER, values))
                district = normalize_district(raw['district']) or ENGLISH.get(raw['district'])
                if district is None:
                    reasons.append('invalid_district')
                if raw['segment'] not in ('all', '1', '2', '3', '4_plus'):
                    reasons.append('invalid_segment')
                if raw['currency'] not in ('AMD', 'USD'):
                    reasons.append('currency_mismatch')
                if raw['rent_period'] != 'monthly':
                    reasons.append('invalid_rent_period')
                if raw['statistic'] != 'median_asking_rent':
                    reasons.append('invalid_statistic')
                price = raw['median_monthly_rent']
                if price in ('', '-', '—'):
                    reasons.append('suppressed_or_missing_price')
                elif not re.fullmatch(r'(?:0|[1-9][0-9]{0,11})(?:\.[0-9]{1,6})?', price) or Decimal(price) <= 0:
                    reasons.append('invalid_price')
                count = raw['sample_count']
                if count and not re.fullmatch(r'[1-9][0-9]{0,8}', count):
                    reasons.append('invalid_sample_count')
                if district is not None and raw['segment'] in ('all', '1', '2', '3', '4_plus') and raw['currency'] in ('AMD', 'USD'):
                    key = (district, raw['segment'], raw['currency'])
                if not reasons:
                    record = dict(district=district, segment=raw['segment'], currency=raw['currency'],
                                  median_monthly_rent=format(Decimal(price), 'f'), rent_period='monthly',
                                  statistic='median_asking_rent', sample_count=int(count) if count else None)
            rows.append(dict(line=line, key=key, record=record, reasons=reasons))
    except (UnicodeError, csv.Error):
        raise ValueError('malformed_csv') from None
    duplicates = Counter(row['key'] for row in rows if row['key'] is not None)
    receipts = []
    for row in rows:
        reasons = row['reasons'][:]
        if row['key'] is not None and duplicates[row['key']] > 1:
            reasons.append('duplicate_aggregate_identity')
        receipts.append(dict(source_line=row['line'], outcome='quarantined' if reasons else 'valid_for_preview',
                             reason_codes=sorted(reasons), record=row['record'],
                             material_sha256=fingerprint(row['record']) if row['record'] else None))
    report = dict(schema_version=VERSION, mode='local_file_dry_run', provenance=meta.model_dump(),
                  file_sha256=digest, byte_count=len(data), records=receipts,
                  counts=dict(sorted(Counter(r['outcome'] for r in receipts).items())),
                  reason_counts=dict(sorted(Counter(c for r in receipts for c in r['reason_codes']).items())),
                  upstream_csv_schema_verified=False, operational_acquisition='DENY',
                  import_executed=False, database_accessed=False, network_accessed=False,
                  real_training_eligible=False, currency_conversion_performed=False,
                  uncertainty_available=False)
    report['report_sha256'] = fingerprint(report)
    return report


def preview_file(path, metadata, *, approve_fixture_read=False):
    """Explicit fixture read consent is NOT a source permission/operational approval.

    All real-file reads remain denied before filesystem access. A future trusted,
    file-specific real-data approval resolver is intentionally not implemented.
    """
    meta = Metadata.model_validate(metadata)
    if meta.input_kind != 'constructed_fixture' or approve_fixture_read is not True:
        raise PreviewDenied('local_read_not_authorized')
    if not isinstance(path, (str, Path)) or not str(path) or '://' in str(path):
        raise ValueError('explicit_local_csv_required')
    candidate = Path(path)
    # Protect project datasets as well as every non-CSV path from accidental use.
    project_data = Path(__file__).resolve().parents[3] / 'data'
    resolved = candidate.resolve()
    if project_data == resolved or project_data in resolved.parents or candidate.suffix.lower() != '.csv':
        raise PreviewDenied('protected_or_unsupported_input')
    descriptor = os.open(candidate, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
    try:
        info = os.fstat(descriptor)
        if not stat.S_ISREG(info.st_mode) or info.st_size > LIMIT:
            raise ValueError('bounded_regular_file_required')
        with os.fdopen(descriptor, 'rb', closefd=False) as handle:
            data = handle.read(LIMIT + 1)
        if len(data) > LIMIT:
            raise ValueError('bounded_regular_file_required')
    finally:
        os.close(descriptor)
    return _parse(data, meta)
