"""Offline read-only integrity/provenance audit. Never opens SQLite or the network."""
from collections import Counter, defaultdict
from datetime import date
import hashlib
import json
from pathlib import Path
from urllib.parse import urlsplit
import unicodedata

from .geography import REFERENCE_PATH, _points, haversine_km

AUDIT_PATH = REFERENCE_PATH.with_suffix('.audit.json')
POINT_KEYS = {'id', 'name', 'latitude', 'longitude'}
RECORD_KEYS = {'id', 'category', 'point_sha256', 'original_local_source', 'original_acquired_on',
    'audit_evidence_acquired_on', 'identity_status', 'coordinate_status', 'verified_on',
    'verification_evidence', 'sources', 'limitations'}
SOURCE_KEYS = {'url', 'kind', 'accessed_on', 'access_method', 'access_result', 'source_published_on', 'summary', 'coordinates'}


def fingerprint(value):
    return hashlib.sha256(json.dumps(value, sort_keys=True, separators=(',', ':'), ensure_ascii=False, allow_nan=False).encode()).hexdigest()


def _day(value):
    if not isinstance(value, str) or date.fromisoformat(value).isoformat() != value:
        raise ValueError('Invalid audit date')
    return value


def _url(value):
    if not isinstance(value, str):
        raise ValueError('Missing source URL')
    url = urlsplit(value)
    if url.scheme != 'https' or not url.hostname or url.username or url.password or url.query or url.fragment:
        raise ValueError('Invalid public source URL')


def _provenance(record, point, category, audited_on):
    """Completeness and logical consistency, not authentication of human evidence."""
    if not isinstance(record, dict) or set(record) != RECORD_KEYS:
        raise ValueError('Missing or unexpected provenance fields')
    if (record['category'] != category or record['point_sha256'] != fingerprint(point)
            or not isinstance(record['original_local_source'], str) or not record['original_local_source'].strip()
            or not isinstance(record['limitations'], list) or not record['limitations']
            or not all(isinstance(x, str) and x.strip() for x in record['limitations'])):
        raise ValueError('Incomplete or stale provenance')
    if _day(record['audit_evidence_acquired_on']) > audited_on:
        raise ValueError('Future evidence acquisition')
    if record['original_acquired_on'] is not None and _day(record['original_acquired_on']) > audited_on:
        raise ValueError('Future original acquisition')
    if record['identity_status'] not in ('confirmed', 'unverified') or record['coordinate_status'] not in ('independently_verified', 'unverified'):
        raise ValueError('Unknown verification status')
    if not isinstance(record['sources'], list) or not record['sources']:
        raise ValueError('Missing source attempts')
    for source in record['sources']:
        if not isinstance(source, dict) or set(source) != SOURCE_KEYS:
            raise ValueError('Incomplete source metadata')
        _url(source['url'])
        if not _day(source['accessed_on']) <= record['audit_evidence_acquired_on']:
            raise ValueError('Invalid source access date')
        if source['source_published_on'] is not None and _day(source['source_published_on']) > source['accessed_on']:
            raise ValueError('Invalid publication date')
        if (source['kind'] not in ('operator', 'municipality', 'originating_osm', 'osm_derivative', 'community_catalog', 'independent_survey')
                or source['access_method'] != 'web_tool_representation' or not isinstance(source['summary'], str) or not source['summary'].strip()
                or source['access_result'] not in ('identity_only', 'unavailable', 'coordinate_comparison', 'exact_coordinate_match')):
            raise ValueError('Invalid source assessment')
        coordinates = source['coordinates']
        if source['access_result'] in ('coordinate_comparison', 'exact_coordinate_match'):
            if not isinstance(coordinates, dict) or set(coordinates) != {'latitude', 'longitude'}:
                raise ValueError('Missing numeric source evidence')
            valid, _ = _points([dict(id=point['id'], name=point['name'], **coordinates)])
            if not valid:
                raise ValueError('Invalid numeric source evidence')
            if source['access_result'] == 'exact_coordinate_match':
                if any(coordinates[k] != point[k] for k in coordinates):
                    raise ValueError('Source coordinate mismatch')
        elif coordinates is not None:
            raise ValueError('Unsupported numeric evidence')
    if record['identity_status'] == 'confirmed' and not any(s['access_result'] != 'unavailable' for s in record['sources']):
        raise ValueError('Unsupported identity confirmation')
    if record['coordinate_status'] == 'unverified':
        if record['verified_on'] is not None or record['verification_evidence'] is not None:
            raise ValueError('Unverified point claims verification evidence')
    else:
        evidence = record['verification_evidence']
        if (not isinstance(evidence, dict) or set(evidence) != {'source_index', 'method'}
                or type(evidence['source_index']) is not int or not 0 <= evidence['source_index'] < len(record['sources'])
                or evidence['method'] != 'independent_exact_numeric_match'):
            raise ValueError('Missing independent verification evidence')
        source = record['sources'][evidence['source_index']]
        if (source['access_result'] != 'exact_coordinate_match' or source['kind'] not in ('operator', 'municipality', 'independent_survey')
                or not source['accessed_on'] <= _day(record['verified_on']) <= audited_on):
            raise ValueError('Unsupported independent coordinate verification')


def audit_references(reference_path=REFERENCE_PATH, audit_path=AUDIT_PATH):
    raw = Path(reference_path).read_bytes()
    bundle = json.loads(raw)
    manifest = json.loads(Path(audit_path).read_bytes())
    if (not isinstance(bundle, dict) or set(bundle) != {'schema_version', 'metro', 'universities', 'city_center', 'provenance'}
            or type(bundle['schema_version']) is not int or bundle['schema_version'] != 1 or not isinstance(manifest, dict)
            or set(manifest) != {'audit_schema_version', 'audited_on', 'reference_sha256', 'baseline_geometry_sha256', 'coverage_change', 'records', 'limitations'}
            or type(manifest['audit_schema_version']) is not int or manifest['audit_schema_version'] != 1):
        raise ValueError('Unsupported reference audit schema')
    audited_on = _day(manifest['audited_on'])
    errors, warnings, records = Counter(), Counter(), []
    if manifest['reference_sha256'] != hashlib.sha256(raw).hexdigest():
        errors['reference_fingerprint_mismatch'] += 1
    geometry = {k: bundle[k] for k in ('metro', 'universities', 'city_center')}
    if manifest['baseline_geometry_sha256'] != fingerprint(geometry) or manifest['coverage_change'] != 'none':
        errors['unreviewed_geometry_or_coverage_change'] += 1
    if not isinstance(manifest['records'], list) or not manifest['limitations']:
        raise ValueError('Incomplete audit manifest')
    by_id = defaultdict(list)
    for row in manifest['records']:
        if not isinstance(row, dict) or not isinstance(row.get('id'), str):
            raise ValueError('Invalid audit identity')
        by_id[row['id']].append(row)
    seen, active_counts, all_counts = set(), Counter(), Counter()
    nearby, positions, names = [], defaultdict(list), defaultdict(list)
    for category, rows in (('metro', bundle['metro']), ('universities', bundle['universities']), ('city_center', [bundle['city_center']])):
        points, validation = _points(rows)
        active_ids = {p['id'] for p in points}
        warnings.update({category + '_' + k: v for k, v in validation.items()})
        if validation.get('invalid_reference_record') or validation.get('conflicting_reference_id'):
            errors['invalid_or_conflicting_points'] += validation.get('invalid_reference_record', 0) + validation.get('conflicting_reference_id', 0)
        active_counts[category] = len(points)
        for i, point in enumerate(rows):
            if not isinstance(point, dict) or set(point) != POINT_KEYS:
                errors['invalid_point_shape'] += 1
                continue
            identity = point['id']
            if identity in seen:
                errors['duplicate_point_id'] += 1
            seen.add(identity)
            all_counts[category] += 1
            audit_rows = by_id.get(identity, [])
            status, identity_status = 'unverified', 'unverified'
            provenance_valid = False
            if len(audit_rows) != 1:
                errors['missing_or_duplicate_provenance'] += 1
            else:
                try:
                    _provenance(audit_rows[0], point, category, audited_on)
                    status, identity_status = audit_rows[0]['coordinate_status'], audit_rows[0]['identity_status']
                    provenance_valid = True
                except (ValueError, TypeError, KeyError, OverflowError):
                    errors['invalid_provenance'] += 1
            valid, _ = _points([point])
            if valid:
                positions[(point['latitude'], point['longitude'])].append(identity)
                names[(category, unicodedata.normalize('NFKC', point['name']).casefold())].append(identity)
                for other in rows[:i]:
                    other_valid, _ = _points([other])
                    if other_valid:
                        distance = haversine_km(point['latitude'], point['longitude'], other['latitude'], other['longitude'])
                        if 0 < distance <= 0.05:
                            nearby.append(dict(ids=sorted([identity, other['id']]), distance_km=round(distance, 6)))
            comparisons = []
            for source in audit_rows[0]['sources'] if provenance_valid else []:
                if isinstance(source, dict) and source.get('access_result') == 'coordinate_comparison' and valid:
                    try:
                        coords = source['coordinates']
                        distance = haversine_km(point['latitude'], point['longitude'], coords['latitude'], coords['longitude'])
                        comparisons.append(dict(source_url=source['url'], separation_km=round(distance, 6)))
                    except (ValueError, TypeError, KeyError):
                        pass
            records.append(dict(id=identity, category=category, active=identity in active_ids,
                name=valid[0]['name'] if valid else None,
                coordinate_status=status, identity_status=identity_status, plausible=bool(valid), comparisons=comparisons,
                original_acquired_on=audit_rows[0]['original_acquired_on'] if provenance_valid else None,
                audit_evidence_acquired_on=audit_rows[0]['audit_evidence_acquired_on'] if provenance_valid else None,
                sources=[{k:source[k] for k in ('url', 'accessed_on', 'access_result')} for source in audit_rows[0]['sources']] if provenance_valid else []))
    if set(by_id) - seen:
        errors['orphan_provenance'] += len(set(by_id) - seen)
    active = [r for r in records if r['active']]
    return dict(mode='report-only', audited_on=audited_on, integrity='passed' if not errors else 'failed',
        audit_schema_version=1, reference_sha256=hashlib.sha256(raw).hexdigest(), coverage_change=manifest['coverage_change'],
        candidate_counts=dict(sorted(all_counts.items())), active_counts=dict(sorted(active_counts.items())),
        active_coordinate_status_counts=dict(Counter(r['coordinate_status'] for r in active)),
        active_identity_status_counts=dict(Counter(r['identity_status'] for r in active)),
        errors=dict(sorted(errors.items())), warnings=dict(sorted(warnings.items())),
        duplicate_names=[sorted(ids) for _, ids in sorted(names.items()) if len(ids) > 1],
        duplicate_locations=[sorted(ids) for _, ids in sorted(positions.items()) if len(ids) > 1],
        near_locations=sorted(nearby, key=lambda x:x['ids']), records=sorted(records, key=lambda r:r['id']),
        coordinate_verification_complete=not errors and bool(active) and all(r['coordinate_status']=='independently_verified' for r in active),
        database_accessed=False, network_accessed=False, files_modified=False)
