"""Router for server-owned synthetic research only. Mount via app.research factory."""
from threading import Lock

from fastapi import APIRouter, HTTPException, Request

from .synthetic_schemas import EstimateRequest,EstimateResponse,StatisticsResponse,RiskResponse,ErrorResponse
from ..analytics.rental_ml import train_research,predict_rent
from ..analytics.rental_statistics import summarize_rentals
from ..analytics.rental_risk import evaluate_risk
from ..analytics.synthetic_rentals import fixture as statistics_fixture,RUN_ID,AUTHORIZATION_ID,EVALUATED_AT
from ..analytics.synthetic_risk import fixture as risk_fixture

router=APIRouter(prefix='/api/research/synthetic',tags=['Synthetic research'])
ERRORS={422:{'model':ErrorResponse},503:{'model':ErrorResponse}}
CONTEXT=dict(ingestion_run_id=RUN_ID,authorization_id=AUTHORIZATION_ID,evaluated_at=EVALUATED_AT)


class ResearchModelProvider:
    """Lazy once-per-lifecycle initialization, including cached failure; concurrency safe."""
    def __init__(self):
        self._lock=Lock()
        self._attempted=False
        self._model=None
        self._evaluation=None

    def get(self):
        with self._lock:
            if not self._attempted:
                self._attempted=True
                try:
                    model,report=train_research(seed=42,groups_per_district=12,include_edge_cases=True)
                    self._evaluation=report
                    self._model=model
                except Exception:
                    self._model=None
            if self._model is None:
                raise HTTPException(503,detail={'code':'research_model_unavailable','fields':[]})
            return self._model


    def evaluation(self):
        self.get()
        return self._evaluation


def reject_query(request):
    if request.query_params:
        raise HTTPException(422,detail={'code':'invalid_request','fields':[]})


@router.post('/estimate',response_model=EstimateResponse,responses=ERRORS)
def estimate(body:EstimateRequest,request:Request):
    reject_query(request)
    provider=getattr(request.app.state,'research_model_provider',None)
    if provider is None:
        raise HTTPException(503,detail={'code':'research_model_unavailable','fields':[]})
    model=provider.get()
    try:
        return EstimateResponse.model_validate(predict_rent(model,body.model_dump()))
    except Exception:
        # Invalid/nonpositive/nonfinite predictions and internal errors fail closed.
        raise HTTPException(503,detail={'code':'research_model_unavailable','fields':[]}) from None


async def validate_report_request(request):
    reject_query(request)
    if await request.body():
        raise HTTPException(422,detail={'code':'invalid_request','fields':[]})


@router.get('/district-statistics',response_model=StatisticsResponse,responses=ERRORS)
async def district_statistics(request:Request):
    await validate_report_request(request)
    try:
        return StatisticsResponse.model_validate(summarize_rentals(statistics_fixture('basic'),**CONTEXT))
    except Exception:
        raise HTTPException(503,detail={'code':'research_report_unavailable','fields':[]}) from None


@router.get('/risk-indicators',response_model=RiskResponse,response_model_exclude_unset=True,responses=ERRORS)
async def risk_indicators(request:Request):
    await validate_report_request(request)
    try:
        return RiskResponse.model_validate(dict(evaluate_risk(risk_fixture('demonstration'),**CONTEXT),
                                                coordinate_based_valuation_supported=False))
    except Exception:
        raise HTTPException(503,detail={'code':'research_report_unavailable','fields':[]}) from None
