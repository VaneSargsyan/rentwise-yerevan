"""Offline schema/mapping proposal only. No operational reader, importer or database."""
from collections import Counter
from datetime import date
from decimal import Decimal
from typing import Annotated,Literal,Optional
from pydantic import Field,model_validator
from ..api.synthetic_schemas import StrictSchema
from ..governance.permission_policy import utc,opaque
from ..governance.readiness import fingerprint
from ..governance.operational_authorization import evaluate_operational_authorization
from .wse_pipeline import process_properties
from .districts import normalize_district
from .exchange_rates import ExchangeRate,CBA_URL

VERSION='wse-normalized-proposal-1.0.0'
CASES=('valid-amd','usd-conversion','missing-data','duplicates','scope-privacy')
SOURCE_KEYS=frozenset(('id','transaction_type','property_type','city','status','district','price','currency','area','rooms','floor','total_floors','latitude','longitude','rental_term','rent_period','condition','source_url'))
Number=Annotated[float,Field(allow_inf_nan=False)]
NumericText=Annotated[str,Field(pattern=r'^(?:0|[1-9][0-9]*)(?:\.[0-9]+)?$',max_length=64)]


class Provenance(StrictSchema):
    input_kind: Literal['synthetic_fixture']
    batch_id: str
    source_row_index: Annotated[int,Field(ge=0)]
    coordinate_status: Literal['unverified','missing']
    property_ownership_verified: Literal[False]=False
    availability_verified: Literal[False]=False


class NormalizedWseListing(StrictSchema):
    """Synthetic conformance instance of a proposal, never an enabled real importer."""
    schema_version: Literal['wse-normalized-proposal-1.0.0']=VERSION
    source: Literal['wse']='wse'
    source_listing_id: Annotated[str,Field(pattern=r'^[1-9][0-9]{0,15}$')]
    source_url: None=None  # No verified privacy-safe listing URL contract yet.
    collected_at: str
    observed_at: str
    district: Optional[str]
    original_price: Optional[NumericText]
    original_currency: Optional[Literal['AMD','USD']]
    monthly_rent_amd: Optional[Annotated[Number,Field(gt=0)]]
    area_sqm: Optional[Annotated[Number,Field(gt=0)]]
    rooms: Optional[Annotated[int,Field(gt=0)]]
    floor: Optional[Annotated[int,Field(ge=0)]]
    total_floors: Optional[Annotated[int,Field(gt=0)]]
    condition: None=None  # Controlled vocabulary/source meaning not verified.
    listing_status: Literal['active']='active'  # Source claim, not verified availability.
    rental_term: Literal['long_term']
    rent_period: Literal['monthly']
    latitude: Optional[Annotated[Number,Field(ge=-90,le=90)]]
    longitude: Optional[Annotated[Number,Field(ge=-180,le=180)]]
    fx_rate: Optional[NumericText]
    fx_unit: Optional[NumericText]
    fx_date: Optional[str]
    fx_source: Optional[Literal['https://api.cba.am/exchangerates.asmx']]
    source_provenance: Provenance
    authorization_reference: None=None

    @model_validator(mode='after')
    def invariants(self):
        if utc(self.observed_at)>utc(self.collected_at):raise ValueError('Observation exceeds collection')
        if self.original_currency is None and self.monthly_rent_amd is not None:raise ValueError('Unknown currency cannot imply AMD')
        for value in (self.original_price,self.fx_rate,self.fx_unit):
            if value is not None and Decimal(value)<=0:raise ValueError('Positive decimal evidence required')
        if self.fx_date is not None:
            age=(date.fromisoformat(utc(self.observed_at)[:10])-date.fromisoformat(self.fx_date)).days
            if not 0<=age<=7:raise ValueError('Invalid FX date coverage')
        fx=(self.fx_rate,self.fx_unit,self.fx_date,self.fx_source)
        if self.original_currency!='USD' and any(v is not None for v in fx):raise ValueError('USD-only conversion evidence')
        if self.original_currency=='AMD' and self.monthly_rent_amd is not None:
            if self.original_price is None or Decimal(self.original_price)!=Decimal(str(self.monthly_rent_amd)):raise ValueError('AMD amount mismatch or second conversion')
        if self.original_currency=='USD' and any(v is not None for v in fx) and self.monthly_rent_amd is None:raise ValueError('Incomplete conversion')
        if self.original_currency=='USD' and self.monthly_rent_amd is not None:
            if any(v is None for v in fx) or self.original_price is None:raise ValueError('Conversion evidence required')
            converted=(Decimal(str(self.original_price))*Decimal(str(self.fx_rate))/Decimal(str(self.fx_unit))).quantize(Decimal('.01'))
            if converted!=Decimal(str(self.monthly_rent_amd)):raise ValueError('Conversion mismatch')
        if self.district is not None and normalize_district(self.district)!=self.district:raise ValueError('Invalid canonical district')
        return self


def fixture(name):
    if name not in CASES:raise ValueError('Unknown synthetic fixture')
    base=dict(id=1,transaction_type='rent',property_type='apartment',city='Ереван',status='active',district='Арабкир',price=250000,
        currency='AMD',area=60,rooms=2,floor=0,total_floors=9,latitude=40.201,longitude=44.5,rental_term='long_term',rent_period='monthly')
    rows=[base]
    if name=='usd-conversion':rows=[dict(base,price=500,currency='USD')]
    if name=='missing-data':rows=[{k:v for k,v in base.items() if k not in ('floor','latitude','longitude')},dict(base,id=2,currency=None),dict(base,id=3,area=0)]
    if name=='duplicates':rows=[base,dict(base),dict(base,price=300000),dict(base,id=2)]
    if name=='scope-privacy':rows=[dict(base,rental_term='short_term'),dict(base,id=2,rent_period=None),dict(base,id=3,contact='SYNTHETIC_PRIVATE_SENTINEL'),dict(base,id=4,transaction_type='sale')]
    return dict(schema_version=VERSION,input_kind='synthetic_fixture',batch_id='synthetic-wse-'+name,
        observed_at='2026-11-01T12:00:00Z',collected_at='2026-11-01T12:01:00Z',evaluated_at='2026-11-20T12:00:00Z',rows=rows)


def _preview(value,rate=None):
    """Trusted synthetic seam, not an externally authorized dataset loader."""
    expected={'schema_version','input_kind','batch_id','observed_at','collected_at','evaluated_at','rows'}
    if not isinstance(value,dict) or set(value)!=expected or value['schema_version']!=VERSION or value['input_kind']!='synthetic_fixture':raise ValueError('Synthetic contract required')
    opaque(value['batch_id'])
    if not value['batch_id'].startswith('synthetic-'):raise ValueError('Synthetic identity required')
    observed,collected,evaluated=(utc(value[k]) for k in ('observed_at','collected_at','evaluated_at'))
    if not observed<=collected<=evaluated:raise ValueError('Invalid chronology')
    rows=value['rows']
    if not isinstance(rows,list) or len(rows)>1000 or not all(type(r) is dict for r in rows):raise ValueError('Bounded object-array required')
    if rate is not None and (type(rate) is not ExchangeRate or rate.source!=CBA_URL):raise ValueError('Unsupported rate evidence')
    parsed=process_properties(rows,rate,observed,'fixture')
    selected=iter(parsed.items);reports=[]
    for index,row in enumerate(rows):
        in_scope=all(row.get(k)==v for k,v in (('transaction_type','rent'),('property_type','apartment'),('city','Ереван'),('status','active')))
        if not in_scope:
            reports.append(dict(source_row_index=index,outcome='excluded',reason_codes=['outside_active_yerevan_apartment_rental_scope'],record=None));continue
        item=next(selected);reason=set(item['errors']+item['flags'])
        if row.get('rental_term')!='long_term':reason.add('missing_or_unsupported_long_term_evidence')
        if row.get('rent_period')!='monthly':reason.add('missing_or_unsupported_monthly_period')
        if set(row)-SOURCE_KEYS:reason.add('nonallowlisted_source_fields_removed')
        if row.get('condition') is not None:reason.add('unverified_condition_removed')
        if row.get('source_url') is not None:reason.add('unverified_source_url_removed')
        l,p=item['listing'],item['provenance'];record=None
        if l.get('latitude') is None or l.get('longitude') is None:reason.add('missing_coordinates')
        else:reason.add('unverified_source_coordinates')
        # Do not turn missing term/period into an asserted normalized contract.
        if row.get('rental_term')=='long_term' and row.get('rent_period')=='monthly' and l.get('id'):
            try:
                raw=dict(source_listing_id=l['id'],collected_at=collected,observed_at=observed,district=l.get('district'),
                    original_price=format(Decimal(p['original_price']),'f') if p.get('original_price') is not None else None,
                    original_currency=p.get('original_currency'),monthly_rent_amd=l.get('monthly_rent_amd'),
                    rental_term='long_term',rent_period='monthly',source_provenance=dict(input_kind='synthetic_fixture',batch_id=value['batch_id'],source_row_index=index,
                        coordinate_status='missing' if l.get('latitude') is None or l.get('longitude') is None else 'unverified'))
                raw.update({k:l.get(k) for k in ('area_sqm','rooms','floor','total_floors','latitude','longitude')})
                raw.update({k:(format(Decimal(p[k]),'f') if k in ('fx_rate','fx_unit') and p.get(k) is not None else p.get(k)) for k in ('fx_rate','fx_unit','fx_date','fx_source')})
                record=NormalizedWseListing.model_validate(raw).model_dump(mode='json')
            except Exception:reason.add('normalized_schema_invalid')
        outcome='rejected' if item['errors'] or 'normalized_schema_invalid' in reason else 'quarantined'
        reports.append(dict(source_row_index=index,outcome=outcome,reason_codes=sorted(reason),record=record))
    counts=Counter(r['outcome'] for r in reports)
    result=dict(schema_version=VERSION,input_kind='synthetic_fixture',mode='report_only',batch_id=value['batch_id'],records=reports,
        counts={k:counts[k] for k in ('rejected','quarantined','excluded')},reason_counts=dict(sorted(Counter(c for r in reports for c in r['reason_codes']).items())),
        rate_evidence_kind='synthetic_test_evidence' if rate is not None else None,
        operational_authorization=False,real_data_eligible=False,completeness_verified=False,parser_contract_verified_live=False,database_accessed=False,network_accessed=False,import_executed=False)
    result['report_sha256']=fingerprint(result)
    return result


def preview_fixture(name='valid-amd'):
    # Only allowlisted invented rows/rate; never a path, URL or caller dataset.
    rate=ExchangeRate(Decimal('400'),Decimal('1'),date(2026,11,1)) if name=='usd-conversion' else None
    return _preview(fixture(name),rate)


def assess_import_intent(request,loader=None):
    """Pre-read hard denial. No positive callback, writer or bypass in this milestone."""
    result=dict(schema_version='1.0.0',decision='deny',reader_called=False,import_executed=False,operational_authorization=False,
        reason_codes=['operational_import_not_implemented'])
    try:
        if type(request) is not dict or set(request)!= {'batch_id','requested_purposes','authorization_reference'}:raise ValueError('Invalid intent')
        opaque(request['batch_id'])
        purposes=request['requested_purposes']
        if type(purposes) is not list or sorted(purposes)!=['cleaning_transformation','local_analytical_storage']:raise ValueError('Unsupported purpose combination')
        # A reference remains metadata, never permission. There is no evidence resolver here.
        if request['authorization_reference'] is not None:
            from ..governance.permission_policy import reference
            reference(request['authorization_reference'])
        else:result['reason_codes'].append('missing_authorization_evidence')
        for purpose in sorted(purposes):
            decision=evaluate_operational_authorization(dict(schema_version='1.0.0',source='wse',source_identity='wse-public-properties',
                planned_run_id=request['batch_id'],purpose=purpose,operation='manual_snapshot',scope_id='yerevan-active-rentals'))
            result['reason_codes'].extend(decision.reason_codes)
    except Exception:result['reason_codes'].append('invalid_import_intent')
    result['reason_codes']=sorted(set(result['reason_codes']))
    return result
