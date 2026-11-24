from typing import List
from fastapi import APIRouter, HTTPException
from core.api.schemas import (
    CurrencyRatesResponse, CurrencyRateItem,
    CurrencyConvertRequest, CurrencyConvertResponse
)
from services.currency_service.cbu_api import (
    fetch_cbu_rates, CURRENCY_FLAGS, POPULAR_CURRENCIES, convert
)

router = APIRouter(prefix="/currency", tags=["Currency"])

@router.get("/rates", response_model=CurrencyRatesResponse)
async def get_currency_rates():
    rates_map = await fetch_cbu_rates()
    items = []
    last_date = ""

    for ccy in POPULAR_CURRENCIES:
        if ccy in rates_map:
            data = rates_map[ccy]
            last_date = data.get("date", "")
            items.append(CurrencyRateItem(
                code=data.get("code", ""),
                ccy=ccy,
                name_uz=data.get("name_uz", ""),
                rate=data.get("rate", 0.0),
                diff=data.get("diff", 0.0),
                date=data.get("date", ""),
                flag=CURRENCY_FLAGS.get(ccy, "🏳️")
            ))

    return CurrencyRatesResponse(rates=items, last_updated=last_date)

