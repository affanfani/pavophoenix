import json
from fastapi import APIRouter, HTTPException
from ..models import quote as qt
from ..models.systems import testing

router = APIRouter()


@router.get("/{uid}")
async def get_agreement(uid: str) -> qt.Agreements:
    # TODO SOON add query string where you can request the signed, the unsigned, or both
    quote = await qt.Quote.from_uid(uid)
    if not quote.refreshed:
        raise HTTPException(status_code=400, detail=f"first call GET /quote/{uid}")
    if not quote.verified:
        verification_message = ["first verify the quote"]
        if quote.please_verify:
            verification_message.append(
                ";".join(
                    [
                        f"PATCH {endpoint} to verify {json.dumps(fields)}"
                        for endpoint, fields in quote.please_verify.items()
                    ]
                )
            )
        raise HTTPException(status_code=400, detail=": ".join(verification_message))
    if quote.agreements_refreshed:
        return quote.agreements
    else:
        await testing.add_agreement_to_db(uid)
        agreements = await qt.get_agreements(uid)
        return agreements
