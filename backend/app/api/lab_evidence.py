"""Loopback-only read-only evidence for the academic demonstration."""
from fastapi import APIRouter, Request
from starlette.concurrency import run_in_threadpool

from .synthetic_research import validate_report_request
from .synthetic_reviews import local_only
from ..db import workflow_journal
from ..ingestion.wse_catalog import CatalogError, parse_catalog, parse_detail

router = APIRouter(prefix='/api/research/synthetic/lab', tags=['Synthetic lab evidence'])
OBSERVED_AT = '2026-11-23T09:00:00+00:00'
VALID = 'https://wse.am/snyat/invented-lab-apartment-900001'
INVALID = 'https://wse.am/snyat/invented-lab-apartment-900002'
CATALOG = f'<h1>Снять квартиру в Ереване</h1><a href="{VALID}">Fixture A</a><a href="{INVALID}">Fixture B</a>'
TITLE = 'Снять 3-комн. квартиру в Арабкире, Ереван - 250 000 ֏/мес'
HEADING = '3-комн., 61 м², 0/9 эт.'


def parse_examples():
    discovered, _ = parse_catalog(CATALOG)
    examples = []
    for url in discovered:
        valid = url == VALID
        heading = HEADING if valid else '3-комн., 0/9 эт.'
        item = dict(title=TITLE, heading=heading)
        try:
            row = parse_detail(f'<title>{TITLE}</title><h1>{heading}</h1>', url, OBSERVED_AT)
            item.update(status='accepted', district=row.district, area_sqm=row.area_sqm,
                        asking_amount=row.asking_amount, asking_currency=row.asking_currency)
        except CatalogError as exc:
            item.update(status='quarantined', reason=str(exc))
        examples.append(item)
    accepted = sum(row['status'] == 'accepted' for row in examples)
    return dict(input_kind='synthetic_only', discovered=len(discovered), accepted=accepted,
                quarantined=len(examples) - accepted, imported=0, examples=examples)


async def guard(request):
    local_only(request)
    await validate_report_request(request)


@router.get('/parsing')
async def parsing(request: Request):
    await guard(request)
    return parse_examples()


@router.get('/pipeline')
async def pipeline(request: Request):
    await guard(request)
    provider = request.app.state.research_model_provider
    report = await run_in_threadpool(provider.evaluation)
    # No row identities, serialized model or training examples leave the provider.
    return {key: report[key] for key in (
        'training_kind', 'model_version', 'feature_schema_version', 'generator_version',
        'seed', 'input_count', 'eligible_count', 'features', 'exclusions', 'versions',
        'preprocessing', 'evaluation', 'selected_model', 'test_metrics', 'limitations',
    )} | {'split': {k: report['split'][k] for k in (
        'train_records', 'test_records', 'train_groups', 'test_groups', 'validation_folds',
    )}}


@router.get('/schedule')
async def schedule(request: Request):
    await guard(request)
    result = dict(input_kind='synthetic_only', scheduler_status='example_only',
                  cron_example='5 8 * * 4', cron_timezone='UTC', next_run=None,
                  live_source_status='disabled_for_lab', last_success=None)
    try:
        result['last_success'] = await run_in_threadpool(
            workflow_journal.latest_success, request.app.state.synthetic_workflow_path,
        )
    except (workflow_journal.Error, OSError):
        return dict(result, journal_status='unavailable')
    return dict(result, journal_status='available')
