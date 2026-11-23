"""Deterministic straight-line geographic enrichment after authorized extraction."""
from collections import Counter, defaultdict
import hashlib
import json
import math
from pathlib import Path
import re
import unicodedata

import pandas as pd

from .extraction import extract_dataset
from .rental_cleaning import COLUMNS, dataset_digest
from ..ingestion.validation import QualityPolicy

VERSION = 1
EARTH_RADIUS_KM = 6371.0
DECIMALS = 3
REFERENCE_PATH = Path(__file__).resolve().parents[3] / 'data/reference/yerevan_geography_v1.json'
REFERENCE_PATH = REFERENCE_PATH.resolve()
DISTANCES = ('distance_to_nearest_metro_km', 'distance_to_city_center_km', 'distance_to_nearest_university_km')
TEXT = ('nearest_metro_id', 'nearest_metro_name', 'city_center_id', 'city_center_name',
        'nearest_university_id', 'nearest_university_name', 'geographic_reason_codes', 'geographic_reference_sha256')
GEO_COLUMNS = DISTANCES + TEXT


def _coordinates(latitude, longitude, *, local=True):
    if latitude is None or longitude is None or pd.isna(latitude) or pd.isna(longitude):
        return None, 'missing_apartment_coordinates'
    if isinstance(latitude, (bool, str)) or isinstance(longitude, (bool, str)):
        return None, 'invalid_apartment_coordinates'
    try:
        lat, lon = float(latitude), float(longitude)
    except (TypeError, ValueError, OverflowError):
        return None, 'invalid_apartment_coordinates'
    if not math.isfinite(lat) or not math.isfinite(lon) or not -90 <= lat <= 90 or not -180 <= lon <= 180:
        return None, 'invalid_apartment_coordinates'
    p = QualityPolicy()
    if local and not (p.min_lat <= lat <= p.max_lat and p.min_lon <= lon <= p.max_lon):
        return None, 'apartment_outside_yerevan_envelope'
    return (lat, lon), None


def haversine_km(latitude, longitude, reference_latitude, reference_longitude):
    """Unrounded km, (latitude, longitude) order, spherical R=6371.0 km."""
    first, _ = _coordinates(latitude, longitude, local=False)
    second, _ = _coordinates(reference_latitude, reference_longitude, local=False)
    if first is None or second is None:
        raise ValueError('Invalid coordinates')
    lat1, lon1 = map(math.radians, first)
    lat2, lon2 = map(math.radians, second)
    a = math.sin((lat2-lat1)/2)**2 + math.cos(lat1)*math.cos(lat2)*math.sin((lon2-lon1)/2)**2
    a = min(1.0, max(0.0, a))
    return EARTH_RADIUS_KM * 2 * math.atan2(math.sqrt(a), math.sqrt(1-a))


def _name(value):
    if not isinstance(value, str):
        raise ValueError('Invalid reference name')
    value = ' '.join(unicodedata.normalize('NFC', value).split())
    if (not 1 <= len(value) <= 200 or any(unicodedata.category(c).startswith('C') for c in value)
            or re.search(r'@|https?://|www\.|\d{5,}', value, re.I)
            or sum(c.isdigit() for c in value) > 4
            or any(not (c.isalpha() or c.isdigit() or c in ' -.,\"\'()&') for c in value)):
        raise ValueError('Reference name outside public-place vocabulary')
    return value


def _points(rows):
    if not isinstance(rows, list):
        raise ValueError('Reference point collection must be an array')
    counts = Counter()
    candidates = []
    for row in rows:
        try:
            if not isinstance(row, dict) or set(row) != {'id', 'name', 'latitude', 'longitude'}:
                raise ValueError('Unexpected reference fields')
            identity = row['id']
            if not isinstance(identity, str) or not re.fullmatch(r'(?:osm:(?:node|way|relation):[1-9][0-9]*|local:[a-z0-9:-]+)', identity):
                raise ValueError('Invalid public reference identifier')
            name = _name(row['name'])
            coordinates, reason = _coordinates(row['latitude'], row['longitude'])
            if reason:
                raise ValueError('Invalid reference coordinate')
            candidates.append(dict(id=identity, name=name, latitude=coordinates[0], longitude=coordinates[1]))
        except (ValueError, TypeError, KeyError):
            counts['invalid_reference_record'] += 1
    by_id = defaultdict(list)
    for row in candidates:
        by_id[row['id']].append(row)
    unique = []
    for identity in sorted(by_id):
        group = by_id[identity]
        if len({json.dumps(row, sort_keys=True) for row in group}) != 1:
            counts['conflicting_reference_id'] += len(group)
            continue
        unique.append(group[0])
        counts['duplicate_reference'] += len(group)-1
    names, positions, kept = set(), set(), []
    # Stable public ID ordering, independent of source array order.
    for row in sorted(unique, key=lambda r: r['id']):
        name = unicodedata.normalize('NFKC', row['name']).casefold()
        position = (row['latitude'], row['longitude'])
        if name in names or position in positions:
            counts['duplicate_reference'] += 1
            continue
        names.add(name)
        positions.add(position)
        kept.append(row)
    return tuple(kept), {k: v for k, v in sorted(counts.items()) if v}


def load_references(path=REFERENCE_PATH):
    """Load one local snapshot; no geocoding/network or reference file writes."""
    raw = Path(path).read_bytes()
    bundle = json.loads(raw)
    if (not isinstance(bundle, dict) or set(bundle) != {'schema_version', 'metro', 'universities', 'city_center', 'provenance'}
            or type(bundle['schema_version']) is not int or bundle['schema_version'] != 1):
        raise ValueError('Unsupported geographic references')
    metro, metro_counts = _points(bundle['metro'])
    universities, university_counts = _points(bundle['universities'])
    center, center_counts = _points([bundle['city_center']])
    # Free-text source metadata never enters datasets or CLI output.
    report = dict(schema_version=1, reference_sha256=hashlib.sha256(raw).hexdigest(),
        metro_count=len(metro), university_count=len(universities), city_center_count=len(center),
        validation_counts=dict(metro=metro_counts, universities=university_counts, city_center=center_counts))
    return dict(metro=metro, universities=universities, city_center=center), report


def _nearest(coordinates, points):
    if not points:
        return None
    return min(((haversine_km(*coordinates, row['latitude'], row['longitude']), row['id'], row)
                for row in points), key=lambda item: (item[0], item[1]))


def _enrich(frame, references, reference_sha256):
    """Internal transform; never supplies authorization or repairs apartment positions."""
    if tuple(frame.columns) != COLUMNS:
        raise ValueError('Expected exact cleaned extraction schema')
    output = frame.copy(deep=True)
    results, reasons = [], Counter()
    for lat, lon in zip(frame['latitude'], frame['longitude']):
        row = {key: None for key in GEO_COLUMNS}
        row['geographic_reference_sha256'] = reference_sha256
        coordinates, reason = _coordinates(lat, lon)
        codes = []
        if reason:
            codes.append(reason)
        else:
            for kind, distance_key, prefix in (
                    ('metro', DISTANCES[0], 'nearest_metro'),
                    ('city_center', DISTANCES[1], 'city_center'),
                    ('universities', DISTANCES[2], 'nearest_university')):
                nearest = _nearest(coordinates, references[kind])
                if nearest is None:
                    codes.append({'metro': 'metro_reference_unavailable', 'city_center': 'city_center_reference_unavailable',
                                  'universities': 'university_reference_unavailable'}[kind])
                    continue
                distance, _, point = nearest
                row[distance_key] = round(distance, DECIMALS)
                row[prefix + '_id'] = point['id']
                row[prefix + '_name'] = point['name']
        reasons.update(codes)
        row['geographic_reason_codes'] = json.dumps(sorted(codes), separators=(',', ':'))
        results.append(row)
    additions = pd.DataFrame(results, columns=GEO_COLUMNS, index=frame.index)
    for field in GEO_COLUMNS:
        output[field] = additions[field].astype('Float64' if field in DISTANCES else 'string')
    return output, dict(sorted(reasons.items()))


def geographic_dataset(db_path, *, reference_path=REFERENCE_PATH, **request):
    """Only public dataset entry point: authorization gate first, no added DB access."""
    frame, extraction_report = extract_dataset(db_path, **request)
    references, reference_report = load_references(reference_path)
    output, reasons = _enrich(frame, references, reference_report['reference_sha256'])
    report = dict(extraction_report)
    report.update(geographic_version=VERSION, earth_radius_km=EARTH_RADIUS_KM,
        distance_decimals=DECIMALS, distance_type='straight_line_haversine', reference=reference_report,
        geographic_reason_counts=reasons, columns=list(output.columns), dataset_sha256=dataset_digest(output),
        cleaned_dataset_sha256=extraction_report['dataset_sha256'])
    return output, report
