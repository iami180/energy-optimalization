from fastapi import APIRouter

from app.schemas.household_cost import HouseholdCostRequest, HouseholdCostResponse
from app.services.household_cost_service import HouseholdCostService

router = APIRouter(prefix="/household", tags=["household"])


@router.post("/analyze", response_model=HouseholdCostResponse)
def analyze_household_cost(body: HouseholdCostRequest) -> HouseholdCostResponse:
    return HouseholdCostService().analyze(body)
