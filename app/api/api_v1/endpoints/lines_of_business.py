import json

from ..middleware.oauth import require_scopes

from fastapi import APIRouter, Depends, Query, Body
from fastapi.responses import HTMLResponse
from typing import Optional

from ..exceptions.exceptions import BadRequestException, InternalException

from .bodydata.request.lines_of_business import LinesOfBusinessRequest
from .bodydata.response.lines_of_business import LinesOfBusinessResponse, LineOfBusinessResponse

from ..models.line_of_business import LineOfBusiness

router = APIRouter()

@router.get("/", include_in_schema=False)
@router.get("", include_in_schema=False)
async def get_linesofbusiness(
    application_uid: Optional[str] = Query(None, title="The Application UID"),
    request_data: Optional[LinesOfBusinessRequest] = Body(default=None),
    _=Depends(require_scopes(["use:internal"]))
):
     
    if application_uid:
        lobs_data = await LineOfBusiness.get_lines_of_business(application_uid)
    else:
        if request_data is None:
            lobs_data = await LineOfBusiness.get_lines_of_business()
        elif request_data.applicationUID is None:
            lobs_data = await LineOfBusiness.get_lines_of_business()
        else:
            lobs_data = await LineOfBusiness.get_lines_of_business(request_data.applicationUID)
    
    # Transform each dictionary in lobs_data to a LineOfBusiness object
    lobs_objects = [LineOfBusinessResponse(uid=lob['lob_uid'], name=lob['lob_name']) for lob in lobs_data]
    
    response_body = LinesOfBusinessResponse(
        applicationUID = application_uid,
        lobs = lobs_objects
    ).json(by_alias=True)

    return HTMLResponse(content=response_body, status_code=200)