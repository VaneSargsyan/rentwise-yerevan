"""Owner-scoped local aggregate inspection. Never grants network/storage/ML rights.

An approval record is an explicit trusted operator instruction, not authentication
of WSE correspondence. Do not accept it from HTTP callers or synthesize it for users.
"""
import csv
import hashlib
import io
import os
import stat
from datetime import date
from pathlib import Path, PurePosixPath
from typing import Literal

from pydantic import field_validator, model_validator

from .dataset_readiness import Record, Token
from . import wse_aggregate_csv as adapter
from ..governance.permission_policy import utc
from ..governance.readiness import fingerprint

CSV_URL = 'https://wse.am/indeks-arendy-erevana/2026-11.csv'
VERSION = 'wse-local-file-approval-1.0.0'


def exact_path(value):
    if not isinstance(value, str) or not value.startswith('/') or any(c in value for c in '*?[]\x00\r\n'):
        raise ValueError('exact_absolute_path_required')
    path = PurePosixPath(value)
    if str(path) != value or '..' in path.parts or path.suffix.lower() != '.csv':
        raise ValueError('canonical_csv_path_required')
    if any(part.lower() in ('production', 'staging', 'replay') for part in path.parts):
        raise ValueError('protected_path')
    return value


class FileApproval(Record):
    schema_version: Literal['wse-local-file-approval-1.0.0'] = VERSION
    approval_reference: Token
    owner_approved: Literal[True]
    approval_basis: Literal['explicit_owner_local_read_instruction']
    source_url: Literal['https://wse.am/indeks-arendy-erevana/2026-11.csv']
    index_url: Literal['https://wse.am/en/indeks-arendy-erevana/2026-11']
    local_path: str
    file_sha256: adapter.SHA
    dataset_type: Literal['aggregate']
    dataset_version: Token
    publication_date: str
    publication_date_evidence: Token
    acquisition_receipt_reference: Token
    license_id: Literal['CC-BY-4.0']
    license_url: Literal['https://creativecommons.org/licenses/by/4.0/']
    license_evidence_url: Literal['https://wse.am/en/indeks-arendy-erevana/2026-11']
    attribution: Literal['WSE.AM Yerevan Rent and Sale Index, November 2026']
    purpose: Literal['aggregate_schema_validation']
    operation: Literal['local_csv_read_only_dry_run']
    read_only: Literal[True]
    approved_at: str
    valid_until: str
    withdrawn: bool = False

    @field_validator('owner_approved', 'read_only', mode='before')
    @classmethod
    def explicit_boolean_consent(cls, value):
        if value is not True:
            raise ValueError('explicit_true_required')
        return value

    @field_validator('local_path')
    @classmethod
    def path_is_exact(cls, value):
        return exact_path(value)

    @model_validator(mode='after')
    def chronology(self):
        if date.fromisoformat(self.publication_date).isoformat() != self.publication_date:
            raise ValueError('invalid_publication_date')
        if self.publication_date < '2026-11-01':
            raise ValueError('publication_before_observation')
        approved, expires = utc(self.approved_at), utc(self.valid_until)
        if not approved < expires or self.publication_date > approved[:10]:
            raise ValueError('invalid_approval_chronology')
        return self


def resolve_approval(approval, *, path, metadata, evaluated_at, operation='local_csv_read_only_dry_run'):
    """Pure point-in-time exact binding. No file is opened, hashed or resolved here."""
    def result(*codes):
        return dict(decision='deny' if codes else 'approved_local_read_only', reason_codes=sorted(set(codes)),
                    operational_acquisition='DENY', import_authorized=False, ml_authorized=False)
    if approval is None:
        return result('missing_owner_file_approval')
    try:
        grant = FileApproval.model_validate(approval.model_dump() if isinstance(approval, FileApproval) else approval)
        meta = adapter.Metadata.model_validate(metadata.model_dump() if isinstance(metadata, adapter.Metadata) else metadata)
        at = utc(evaluated_at)
        exact_path(path)
    except (ValueError, TypeError):
        return result('invalid_approval_or_metadata')
    codes = []
    if grant.withdrawn:
        codes.append('withdrawn_approval')
    if at < utc(grant.approved_at):
        codes.append('approval_not_yet_valid')
    if at >= utc(grant.valid_until):
        codes.append('expired_approval')
    if operation != grant.operation:
        codes.append('unauthorized_operation')
    if meta.input_kind != 'real_aggregate':
        codes.append('incompatible_input_kind')
    if path != grant.local_path:
        codes.append('file_path_mismatch')
    for expected, actual in ((grant.file_sha256, meta.expected_file_sha256),
                             (grant.dataset_version, meta.dataset_version),
                             (grant.publication_date, meta.publication_date),
                             (grant.publication_date_evidence, meta.publication_date_evidence),
                             (grant.index_url, meta.source_url), (grant.attribution, meta.attribution),
                             (grant.license_id, meta.license_id), (grant.license_url, meta.license_url),
                             (grant.license_evidence_url, meta.license_evidence_url)):
        if expected != actual:
            codes.append('approval_binding_mismatch')
    if at[:10] != meta.evaluated_on:
        codes.append('evaluation_time_mismatch')
    return result(*codes)


def _read_exact(path):
    """Open every path component without following symlinks, and never write."""
    descriptor = os.open('/', os.O_RDONLY | os.O_DIRECTORY)
    try:
        parts = PurePosixPath(path).parts[1:]
        for part in parts[:-1]:
            child = os.open(part, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW, dir_fd=descriptor)
            os.close(descriptor)
            descriptor = child
        file_descriptor = os.open(parts[-1], os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK, dir_fd=descriptor)
        try:
            before = os.fstat(file_descriptor)
            if not stat.S_ISREG(before.st_mode) or before.st_size > adapter.LIMIT:
                raise ValueError('bounded_regular_file_required')
            with os.fdopen(file_descriptor, 'rb', closefd=False) as handle:
                data = handle.read(adapter.LIMIT + 1)
            after = os.fstat(file_descriptor)
            if len(data) > adapter.LIMIT or (before.st_size, before.st_mtime_ns, before.st_ctime_ns) != (after.st_size, after.st_mtime_ns, after.st_ctime_ns):
                raise ValueError('file_changed_or_oversized')
            return data
        finally:
            os.close(file_descriptor)
    finally:
        os.close(descriptor)


def inspect_approved_file(path, metadata, approval, *, evaluated_at, operation='local_csv_read_only_dry_run'):
    decision = resolve_approval(approval, path=path, metadata=metadata, evaluated_at=evaluated_at, operation=operation)
    if decision['decision'] != 'approved_local_read_only':
        return dict(decision, file_read=False, actual_headers_verified=False, import_executed=False)
    grant = FileApproval.model_validate(approval.model_dump() if isinstance(approval, FileApproval) else approval)
    meta = adapter.Metadata.model_validate(metadata.model_dump() if isinstance(metadata, adapter.Metadata) else metadata)
    try:
        data = _read_exact(path)
        if hashlib.sha256(data).hexdigest() != grant.file_sha256:
            raise ValueError('file_hash_mismatch')
        # This is an inspection of a documented proposed delimiter, not a guess at
        # an unknown upstream mapping. Unknown/mixed layouts stop before row mapping.
        text = data.decode('utf-8-sig')
        header = next(csv.reader(io.StringIO(text, newline=''), delimiter=';', strict=True), [])
        recognized = set(adapter.HEADER) | {'район', 'квартира', 'аренда_usd_мес', 'аренда_amd_мес', 'продажа_usd_м2', 'продажа_amd_м2'}
        safe_headers = [value if value in recognized else 'unrecognized_column_' + str(i + 1) for i, value in enumerate(header[:100])]
        if tuple(header) == adapter.HEADER:
            report = adapter._parse(data, meta)
            schema_status = 'matches_proposed_canonical_layout'
        elif tuple(header) == adapter.PUBLISHED_TITLE:
            report = adapter._parse_published(data, meta)
            header = list(adapter.PUBLISHED_HEADER)
            safe_headers = header
            schema_status = 'matches_published_russian_layout'
        else:
            report = dict(counts={}, records=[], reason_counts={'unsupported_source_schema': 1})
            schema_status = 'unsupported_source_schema'
        report.update(schema_version=VERSION, decision='approved_local_read_only', file_read=True,
                      actual_headers_verified=True, file_hash_verified=True,
                      actual_header=safe_headers, header_sha256=fingerprint(header),
                      delimiter_inspected=';', schema_status=schema_status,
                      approval_reference=grant.approval_reference, approval_sha256=fingerprint(grant),
                      evaluated_at=utc(evaluated_at), provenance=meta.model_dump(),
                      file_sha256=grant.file_sha256, byte_count=len(data), operational_acquisition='DENY',
                      import_executed=False, database_accessed=False, network_accessed=False,
                      real_training_eligible=False, upstream_csv_schema_verified=False)
        report.pop('report_sha256', None)
        report['report_sha256'] = fingerprint(report)
        return report
    except (OSError, ValueError, UnicodeError, csv.Error):
        # No raw values, paths or headers in failure diagnostics. A hash mismatch
        # necessarily follows reading bytes; it never authorizes parsing those bytes.
        return dict(decision='deny', reason_codes=['file_unavailable_changed_or_invalid'],
                    file_read_attempted=True, actual_headers_verified=False,
                    import_executed=False, operational_acquisition='DENY')
