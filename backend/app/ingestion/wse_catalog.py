"""Bounded WSE catalog pilot. Parsing and traversal can be tested without network I/O."""
from dataclasses import dataclass
from datetime import datetime, timezone
from decimal import Decimal
from email.utils import parsedate_to_datetime
from html.parser import HTMLParser
import json
import re
from time import sleep
from typing import Optional
from urllib.parse import urljoin, urlsplit

import httpx

from .districts import DISTRICTS, normalize_district
from ..governance.operational_authorization import evaluate_operational_authorization
from ..governance.permission_policy import opaque, utc

from ..governance.wse_pilot_authority import CATALOG_URL, MAX_CATALOG, MAX_DETAILS, PURPOSES, SCOPE, SOURCE_IDENTITY
PUBLISHER_INDEX_URL = 'https://wse.am/indeks-arendy-erevana'
_DETAIL = re.compile(r'/snyat/[a-z0-9-]+-([1-9][0-9]{0,11})')
_PRICE = re.compile(r'(?<![\d.,])(?:[1-9]\d{0,2}(?: \d{3})+|[1-9]\d*)(?:[.,]\d{1,2})?\s*(?:֏|\$|₽|AMD|USD|RUB)\s*(?:/\s*мес\.?|в месяц)', re.I)
_PRICE_PARTS = re.compile(r'([\d ,.]+)\s*(֏|\$|₽|AMD|USD|RUB)', re.I)
_CURRENCIES = {'֏': 'AMD', '$': 'USD', '₽': 'RUB', 'AMD': 'AMD', 'USD': 'USD', 'RUB': 'RUB'}
_LIMIT = 3_000_000
_USER_AGENT = 'RentWiseYerevan/1.0 (Educational research; bounded WSE catalog pilot)'


class CatalogError(ValueError):
    pass


def authorize_catalog(run_id):
    """Bind the exact proposed WSE scope to existing authority checks before I/O."""
    run_id = opaque(run_id)
    decisions = {}
    for purpose in sorted(PURPOSES):
        request = dict(schema_version='1.0.0', source='wse', source_identity=SOURCE_IDENTITY,
                       planned_run_id=run_id, purpose=purpose, operation='manual_snapshot',
                       scope_id=SCOPE)
        decisions[purpose] = evaluate_operational_authorization(request)
    return decisions


def _url(href):
    if not isinstance(href, str) or '\\' in href or any(ord(char) < 32 for char in href):
        return None
    try:
        parsed = urlsplit(urljoin(CATALOG_URL, href))
    except ValueError:
        return None
    return parsed if (parsed.scheme, parsed.netloc) == ('https', 'wse.am') and not parsed.fragment else None


def detail_id(url):
    parsed = _url(url)
    match = _DETAIL.fullmatch(parsed.path) if parsed and not parsed.query else None
    return match[1] if match else None


class _Page(HTMLParser):
    """Read only title, heading, canonical/navigation links and structured offers."""
    def __init__(self, html):
        super().__init__(convert_charrefs=True)
        self.title = []
        self.heading = []
        self.links = []
        self.canonical = []
        self.offers = []
        self._field = None
        self._json = []
        self._blocked = False
        if len(html) > _LIMIT:
            raise CatalogError('document_too_large')
        self.feed(html)
        self.close()

    def handle_starttag(self, tag, attrs):
        attrs = dict(attrs)
        rel = (attrs.get('rel') or '').split()
        if tag in ('title', 'h1'):
            self._field = tag
        elif tag == 'script':
            self._field = 'json' if attrs.get('type') == 'application/ld+json' else None
        elif tag == 'a' or (tag == 'link' and 'next' in rel):
            href = attrs.get('href')
            link = _url(href)
            if link and (detail_id(link.geturl()) or link.path == urlsplit(CATALOG_URL).path):
                self.links.append(link.geturl())
        elif tag == 'link' and 'canonical' in rel:
            self.canonical.append(attrs.get('href'))
        if tag in ('iframe', 'form') and 'captcha' in ((attrs.get('src') or '') + (attrs.get('action') or '')).lower():
            self._blocked = True

    def handle_data(self, data):
        if self._field == 'title':
            self.title.append(data)
        elif self._field == 'h1':
            self.heading.append(data)
        elif self._field == 'json':
            self._json.append(data)

    def handle_endtag(self, tag):
        if tag == 'script' and self._field == 'json':
            try:
                self._read_offers(json.loads(''.join(self._json)))
            except (ValueError, RecursionError):
                pass
            self._json.clear()
        if tag in ('title', 'h1', 'script'):
            self._field = None

    def _read_offers(self, node):
        pending = [node]
        while pending:
            value = pending.pop()
            if isinstance(value, list):
                pending.extend(value)
            elif isinstance(value, dict):
                if 'priceCurrency' in value and 'price' in value:
                    self.offers.append((value['priceCurrency'], value['price']))
                pending.extend(value[key] for key in ('@graph', 'offers', 'mainEntity', 'itemOffered') if key in value)

    def check_access(self):
        if self._blocked or re.search(r'captcha|access denied|just a moment|проверка браузера', ' '.join(self.title), re.I):
            raise CatalogError('access_interstitial')


def parse_catalog(html, page_number=1):
    page = _Page(html)
    page.check_access()
    if not re.search(r'снять квартиру в ереване', ' '.join(page.heading + page.title), re.I):
        raise CatalogError('catalog_scope_unverified')
    links = []
    next_page = None
    for href in page.links:
        parsed = _url(href)
        if not parsed:
            continue
        candidate = parsed.geturl()
        if detail_id(candidate):
            links.append(candidate)
        elif parsed.path == urlsplit(CATALOG_URL).path and parsed.query == f'page={page_number + 1}':
            next_page = candidate
    if not links:
        raise CatalogError('catalog_no_recognized_listings')
    return links, next_page


@dataclass(frozen=True)
class Listing:
    source_id: str
    source_url: str
    observed_at: str
    district: str
    asking_amount: str
    asking_currency: str
    area_sqm: str
    rooms: Optional[int]
    floor: Optional[int]
    total_floors: Optional[int]
    original_currency: Optional[str] = None
    location_precision: str = 'district'
    condition: Optional[str] = None
    listing_status: str = 'listed_in_catalog'
    price_evidence: str = 'primary_monthly_detail_title'


def parse_detail(html, url, observed_at):
    identity = detail_id(url)
    if not identity:
        raise CatalogError('invalid_detail_url')
    page = _Page(html)
    page.check_access()
    if page.canonical and any(detail_id(link) != identity for link in page.canonical):
        raise CatalogError('canonical_identity_mismatch')
    title = ' '.join(''.join(page.title).split())
    heading = ' '.join(' '.join(page.heading).split())
    if not re.search(r'^снять\s+.*квартир\w*.*ереван', title, re.I):
        raise CatalogError('detail_scope_unverified')
    districts = {normalize_district(district) for district in DISTRICTS
                 if re.search(r'(?<!\w)' + re.escape(district) + r'(?!\w)', heading, re.I)}
    # Russian detail titles can use inflected district names.
    if not districts:
        districts = _title_district(title)
    if len(districts) != 1:
        raise CatalogError('district_unverified')
    matches = _PRICE.findall(title)
    if len(matches) != 1:
        raise CatalogError('monthly_price_unverified')
    money = _PRICE_PARTS.match(matches[0])
    amount = Decimal(money[1].replace(' ', '').replace(',', '.'))
    currency = _CURRENCIES[money[2].upper()]
    if not 0 < amount <= 100_000_000:
        raise CatalogError('asking_amount_out_of_range')
    evidence = 'primary_monthly_detail_title'
    if page.offers:
        # Only corroborate with a matching offer. Other embedded offers may be related listings.
        if any(c == currency and str(a) in (format(amount, 'f'), str(float(amount))) for c, a in page.offers):
            evidence = 'primary_monthly_title_with_matching_structured_offer'
    area = re.search(r'\b(\d{1,4}(?:[.,]\d{1,2})?)\s*м[²2]', heading, re.I)
    if not area or not Decimal(5) <= Decimal(area[1].replace(',', '.')) <= Decimal(1000):
        raise CatalogError('area_unverified')
    rooms = re.search(r'\b([1-9]\d?)\s*[- ]\s*(?:комн|к\b)', heading, re.I)
    floors = re.search(r'\b(\d{1,3})\s*/\s*(\d{1,3})\s*эт', heading, re.I)
    floor, total = (int(floors[1]), int(floors[2])) if floors else (None, None)
    if floors and not (0 <= floor <= total <= 200 and total > 0):
        raise CatalogError('invalid_floor_pair')
    return Listing(identity, page.canonical[0] if page.canonical and page.canonical[0].startswith('https://wse.am/') else url,
                   utc(observed_at), districts.pop(), format(amount, 'f'), currency, area[1].replace(',', '.'),
                   int(rooms[1]) if rooms else None, floor, total, price_evidence=evidence)


_INFLECTED = {
    'Аване': 'Аван', 'Арабкире': 'Арабкир', 'Ачапняке': 'Ачапняк', 'Давташене': 'Давташен',
    'Канакер-Зейтуне': 'Канакер-Зейтун', 'Кентроне': 'Кентрон',
    'Малатии-Себастии': 'Малатия-Себастия', 'Нор Норке': 'Нор Норк',
    'Норк-Мараше': 'Норк-Мараш', 'Нубарашене': 'Нубарашен',
    'Шенгавите': 'Шенгавит', 'Эребуни': 'Эребуни',
}


def _title_district(title):
    return {normalize_district(canonical) for word, canonical in _INFLECTED.items()
            if re.search(r'\bв\s+' + re.escape(word) + r'\s*,\s*Ереван\b', title, re.I)}


def _backoff(header, attempt):
    if not header:
        return 2 ** attempt
    try:
        delay = int(header) if header.isdecimal() else (parsedate_to_datetime(header) - datetime.now(timezone.utc)).total_seconds()
        return max(0, delay)
    except (ValueError, TypeError, OverflowError):
        return 2 ** attempt


def _collect(fetch, *, pause=sleep, clock=lambda: datetime.now(timezone.utc).isoformat()):
    """Internal crawler. The operational entry point gates the real transport."""
    trace, quarantine, listings = [], [], []
    budgets = {'catalog': MAX_CATALOG, 'detail': MAX_DETAILS}
    catalog_pages = duplicates = 0
    seen = {}

    def request(url, kind):
        last_error = 'request_budget_exhausted'
        for attempt in (1, 2):
            if budgets[kind] <= 0:
                break
            if trace:
                pause(2)
            budgets[kind] -= 1
            try:
                status, mime, body, retry = fetch(url)
            except CatalogError as error:
                if str(error) != 'wse_pilot_authorization_lost':
                    trace.append({'kind': kind, 'status': None, 'error': str(error)})
                raise
            except httpx.TimeoutException:
                status, retry, last_error = None, None, 'request_timeout'
            except httpx.RequestError:
                trace.append({'kind': kind, 'status': None, 'error': 'transport_error'})
                raise CatalogError('transport_error') from None
            else:
                trace.append({'kind': kind, 'status': status})
                if status == 200:
                    if mime.split(';', 1)[0].strip().lower() != 'text/html':
                        raise CatalogError('unexpected_content_type')
                    return body
                if status in (401, 403) or 300 <= status < 400:
                    raise CatalogError('access_or_redirect_refused')
                last_error = 'rate_limited' if status == 429 else 'http_error'
                if status not in (429, 500, 502, 503, 504):
                    break
            if status is None:
                trace.append({'kind': kind, 'status': None, 'error': last_error})
            if attempt == 1 and budgets[kind] > 0:
                delay = _backoff(retry, attempt)
                if delay > 30:
                    raise CatalogError('retry_after_exceeds_pilot')
                pause(delay)
        raise CatalogError(last_error)

    url = CATALOG_URL
    stop = None
    try:
        for number in range(1, MAX_CATALOG + 1):
            if not url or not budgets['catalog']:
                break
            links, url = parse_catalog(request(url, 'catalog'), number)
            catalog_pages += 1
            for link in links:
                identity = detail_id(link)
                if identity in seen:
                    duplicates += 1
                else:
                    seen[identity] = link
        for identity, link in seen.items():
            if not budgets['detail']:
                break
            try:
                body = request(link, 'detail')
                listings.append(parse_detail(body, link, clock()))
            except CatalogError as error:
                if str(error) in {'access_or_redirect_refused', 'rate_limited', 'retry_after_exceeds_pilot', 'access_interstitial', 'wse_pilot_authorization_lost'}:
                    raise
                quarantine.append({'source_id': identity, 'reason': str(error)})
    except CatalogError as error:
        stop = str(error)
    return dict(input_kind='fixture_only', catalog_pages=catalog_pages, requests=trace,
                discovered=len(seen), duplicate_links=duplicates,
                listings=listings, quarantine=quarantine, unprocessed=len(seen)-len(listings)-len(quarantine),
                stop_reason=stop, coverage='bounded_partial_sample')


def _http_fetch(client, url):
    with client.stream('GET', url) as response:
        content_type = response.headers.get('content-type', '')
        if response.status_code != 200 or content_type.split(';', 1)[0].strip().lower() != 'text/html':
            return response.status_code, content_type, '', response.headers.get('retry-after')
        content = bytearray()
        for chunk in response.iter_bytes(chunk_size=16_384):
            content.extend(chunk)
            if len(content) > _LIMIT:
                raise CatalogError('document_too_large')
        try:
            return response.status_code, content_type, content.decode('utf-8'), None
        except UnicodeDecodeError:
            raise CatalogError('unexpected_document_encoding') from None


def run_live(run_id, destination):
    """Dedicated pilot. A positive result must come from operational governance."""
    decisions = authorize_catalog(run_id)
    if any(decision.decision != 'allow' for decision in decisions.values()):
        return dict(mode='real_data', status='denied', source='WSE.AM', requests=[],
                    catalog_pages=0, discovered=0, imported=0, quarantine_count=0, duplicate_links=0,
                    field_completeness=None, database_destination=None,
                    evidence_reference=next(iter(decisions.values())).evidence_reference,
                    authorization={purpose: decision.reason_codes for purpose, decision in decisions.items()})
    from .wse_catalog_storage import staging_path, store_pilot

    destination = staging_path(destination)

    def verified_fetch(url):
        if any(decision.decision != 'allow' for decision in authorize_catalog(run_id).values()):
            raise CatalogError('wse_pilot_authorization_lost')
        return _http_fetch(client, url)

    with httpx.Client(headers={'User-Agent': _USER_AGENT, 'Accept': 'text/html'}, follow_redirects=False,
                      timeout=httpx.Timeout(10, connect=5), trust_env=False,
                      limits=httpx.Limits(max_connections=1, max_keepalive_connections=1)) as client:
        result = _collect(verified_fetch)
    if (result['stop_reason'] == 'wse_pilot_authorization_lost'
            or any(decision.decision != 'allow' for decision in authorize_catalog(run_id).values())):
        return dict(mode='real_data', status='denied', source='WSE.AM',
                    evidence_reference=next(iter(decisions.values())).evidence_reference,
                    requests=result['requests'], catalog_pages=result['catalog_pages'], discovered=result['discovered'],
                    imported=0, quarantine_count=0, duplicate_links=result['duplicate_links'],
                    field_completeness=None, database_destination=None, stop_reason='wse_pilot_authorization_lost')
    report = store_pilot(destination, run_id, dict(result, input_kind='real_data'))
    return dict(report, evidence_reference=next(iter(decisions.values())).evidence_reference)
