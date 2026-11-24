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

@router.post("/convert", response_model=CurrencyConvertResponse)
async def convert_currency(payload: CurrencyConvertRequest):
    rates_map = await fetch_cbu_rates()
    from_ccy = payload.from_ccy.upper()
    to_ccy = payload.to_ccy.upper()
    amount = payload.amount

    if amount < 0:
        raise HTTPException(status_code=400, detail="Miqdor musbat bo'lishi kerak")

    if from_ccy == to_ccy:
        return CurrencyConvertResponse(
            from_ccy=from_ccy,
            to_ccy=to_ccy,
            amount=amount,
            result=amount,
            rate=1.0
        )

    try:
        result = convert(amount, from_ccy, to_ccy, rates_map)
        unit_rate = convert(1.0, from_ccy, to_ccy, rates_map)
    except KeyError:
        raise HTTPException(status_code=404, detail="Tanlangan valyutalardan biri topilmadi")
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Hisoblashda xatolik: {e}")

    return CurrencyConvertResponse(
        from_ccy=from_ccy,
        to_ccy=to_ccy,
        amount=amount,
        result=round(result, 2),
        rate=round(unit_rate, 4)
    )
