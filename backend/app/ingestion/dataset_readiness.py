"""Offline import-contract conformance, not an operational dataset reader or grant."""
import csv
import io
import json
from collections import Counter
from datetime import date
from typing import Annotated, Literal, Optional

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

from ..governance.readiness import fingerprint
from .districts import normalize_district

VERSION = 'dataset-import-contract-1.0.0'
Token = Annotated[str, Field(pattern=r'^[a-zA-Z0-9][a-zA-Z0-9_.:-]{0,119}$')]
Positive = Annotated[float, Field(gt=0, le=1e12, allow_inf_nan=False)]


class Record(BaseModel):
    model_config = ConfigDict(strict=True, extra='forbid', allow_inf_nan=False)


class Metadata(Record):
    schema_version: Literal['dataset-import-contract-1.0.0'] = VERSION
    input_kind: Literal['constructed_contract_fixture']
    source_identity: Token
    dataset_version: Token
    publication_date: str
    observation_start: str
    observation_end: str
    evaluated_on: str
    data_type: Literal['aggregate', 'listing']
    license_id: Literal['CC-BY-4.0', 'permission-required', 'unverified']
    license_reference: str
    license_scope: Literal['aggregate', 'listing', 'unknown']
    authorization_evidence: Optional[Token]
    attribution: Annotated[str, Field(min_length=1, max_length=300)]
    mapping_version: Literal['canonical-fields-1.0.0'] = 'canonical-fields-1.0.0'

    @model_validator(mode='after')
    def evidence(self):
        for value in (self.publication_date, self.observation_start, self.observation_end, self.evaluated_on):
            if date.fromisoformat(value).isoformat() != value:
                raise ValueError('invalid_date')
        if not self.observation_start <= self.observation_end <= self.publication_date <= self.evaluated_on:
            raise ValueError('invalid_chronology')
        if not self.license_reference.startswith('https://') or any(c.isspace() for c in self.license_reference):
            raise ValueError('invalid_license_reference')
        if not self.attribution.strip():
            raise ValueError('missing_attribution')
        return self


class RentalRecord(Record):
    district: str
    currency: Literal['AMD', 'USD']
    rent_period: Literal['monthly']

    @field_validator('district')
    @classmethod
    def district_name(cls, value):
        district = normalize_district(value)
        if district is None:
            raise ValueError('missing_or_unknown_district')
        return district


class Aggregate(RentalRecord):
    data_type: Literal['aggregate']
    statistic: Literal['median_asking_monthly_rent']
    value: Positive
    rooms: Optional[Annotated[int, Field(ge=1, le=30)]] = None
    sample_count: Optional[Annotated[int, Field(ge=1)]] = None
    # No apartment area, listing ID or pseudo-observation is synthesized.


class Listing(RentalRecord):
    data_type: Literal['listing']
    source_listing_id: Token
    observed_on: str
    rental_term: Literal['long_term']
    original_amount: Positive
    area_sqm: Positive
    rooms: Optional[Annotated[int, Field(ge=1, le=30)]] = None
    floor: Optional[Annotated[int, Field(ge=0, le=200)]] = None
    total_floors: Optional[Annotated[int, Field(ge=1, le=200)]] = None

    @model_validator(mode='after')
    def consistency(self):
        if date.fromisoformat(self.observed_on).isoformat() != self.observed_on:
            raise ValueError('invalid_date')
        if self.floor is not None and self.total_floors is not None and self.floor > self.total_floors:
            raise ValueError('floor_inconsistency')
        return self


def _json_pairs(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError('duplicate_json_member')
        result[key] = value
    return result


def _decode(payload, encoding):
    if type(payload) is not str or len(payload) > 1_000_000:
        raise ValueError('bounded_text_required')
    if encoding == 'json':
        def invalid_constant(_):
            raise ValueError('nonfinite_json')
        rows = json.loads(payload, object_pairs_hook=_json_pairs, parse_constant=invalid_constant)
    elif encoding == 'csv':
        reader = csv.DictReader(io.StringIO(payload), strict=True)
        if not reader.fieldnames or len(set(reader.fieldnames)) != len(reader.fieldnames):
            raise ValueError('invalid_csv_header')
        rows = list(reader)
        # Canonical CSV: nullable blank fields, explicit numeric field conversion only.
        for row in rows:
            if None in row or any(v is None for v in row.values()):
                raise ValueError('invalid_csv_shape')
            for key in ('value', 'original_amount', 'area_sqm', 'rooms', 'floor', 'total_floors', 'sample_count'):
                if key in row:
                    row[key] = None if row[key] == '' else (int(row[key]) if key in ('rooms', 'floor', 'total_floors', 'sample_count') else float(row[key]))
    else:
        raise ValueError('unsupported_encoding')
    if type(rows) is not list or len(rows) > 1000 or any(type(r) is not dict for r in rows):
        raise ValueError('bounded_object_array_required')
    return rows


def preview_contract(metadata, payload, *, encoding='json'):
    """Caller-supplied constructed test text only; no paths, URLs, readers or writes.

    This validates a future real-input schema. A license/evidence string cannot
    grant operational access. All valid rows remain quarantined in this milestone.
    """
    meta = Metadata.model_validate(metadata)
    rows = _decode(payload, encoding)
    reasons = ['operational_import_disabled']
    if meta.authorization_evidence is None:
        reasons.append('missing_authorization_evidence')
    if meta.license_scope != meta.data_type:
        reasons.append('incorrect_license_scope')
    if meta.license_id != 'CC-BY-4.0':
        reasons.append('license_review_required')
    parsed = []
    for index, row in enumerate(rows):
        try:
            item = (Aggregate if meta.data_type == 'aggregate' else Listing).model_validate(row)
            if isinstance(item, Listing) and not meta.observation_start <= item.observed_on <= meta.observation_end:
                raise ValueError('outside_observation_window')
            key = (item.district, item.rooms) if isinstance(item, Aggregate) else item.source_listing_id
            parsed.append((index, item.model_dump(), key))
        except ValueError:
            parsed.append((index, None, None))
    counts = Counter(key for _, item, key in parsed if item is not None)
    receipts = []
    for index, item, key in parsed:
        codes = list(reasons)
        if item is None:
            codes.append('invalid_or_nonallowlisted_record')
        if item is not None and counts[key] > 1:
            codes.append('duplicate_dataset_identity')
        receipts.append(dict(row_index=index, outcome='rejected' if item is None else 'quarantined',
                             reason_codes=sorted(codes), material_sha256=fingerprint(item) if item else None))
    result = dict(schema_version=VERSION, mode='dry_run', input_kind=meta.input_kind,
                  provenance=meta.model_dump(), records=receipts,
                  counts=dict(Counter(r['outcome'] for r in receipts)),
                  operational_authorization=False, import_executed=False, real_training_eligible=False,
                  currency_conversion_performed=False)
    result['report_sha256'] = fingerprint(result)
    return result


def deny_real_access(*, loader=None):
    """Pre-read denial: never invokes a supplied reader, regardless of metadata."""
    return dict(decision='deny', reason_codes=['operational_import_disabled'], reader_called=False)


def constructed_fixture(data_type='aggregate'):
    if data_type not in ('aggregate', 'listing'):
        raise ValueError('unsupported_fixture')
    meta = dict(input_kind='constructed_contract_fixture', source_identity='invented-contract-source',
                dataset_version='test-v1', publication_date='2026-11-02', observation_start='2026-11-01',
                observation_end='2026-11-01', evaluated_on='2026-11-21', data_type=data_type,
                license_id='unverified', license_reference='https://example.invalid/license',
                license_scope=data_type, authorization_evidence=None, attribution='Invented conformance data; no real grant')
    row = dict(data_type=data_type, district='Ավան', currency='AMD', rent_period='monthly')
    if data_type == 'aggregate':
        row.update(statistic='median_asking_monthly_rent', value=123456., sample_count=7)
    else:
        row.update(source_listing_id='invented-1', observed_on='2026-11-01', rental_term='long_term',
                   original_amount=123456., area_sqm=60., floor=0, total_floors=9)
    return meta, [row]
