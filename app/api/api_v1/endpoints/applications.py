import json

from ..middleware.oauth import require_scopes

from fastapi import APIRouter, Depends
from fastapi.responses import HTMLResponse

from ..exceptions.exceptions import BadRequestException, InternalException

from .bodydata.request.applications import ApplicationsRequest
from .bodydata.response.applications import ApplicationsResponse, Application as ApplicationResponse

from ..models.application import Application

router = APIRouter()

@router.get("/", include_in_schema=False)
@router.get("", include_in_schema=False)
async def get_applications(
    request: ApplicationsRequest,
    _=Depends(require_scopes(["use:internal"]))
):
    partner_uid = request.partner_uid
    agency_uid = request.agency_uid
    
    filter = request.filter if request.filter is not None else {}
    limit = request.limit if request.limit is not None else 1000
    offset = request.offset if request.offset is not None else 0
    count = request.count if request.count is not None else False
    
    applications_data = await Application.get_applications_by_agency(agency_uid, filter, offset, limit, count)
    
    applications_objects = []
    applications_count = 0
    if not count:
        applications_count = len(applications_data)
        for app_data in applications_data:
            # Transform keys
            app_data['uid'] = app_data.pop('application_uid', None)
            app_data['insuredName'] = app_data.pop('insured_name', None)
            app_data['carrierName'] = app_data.pop('carrier_name', None)
            app_data['policyLOBs'] = app_data.pop('lobs', None)
            app_data['carriers'] = app_data.pop('carriers', None)
            app_data['provider'] = app_data.pop('provider_name', None)

            app_data['status'] = app_data.pop('status', None)

            applications_objects.append(ApplicationResponse(**app_data))
    else:
        applications_count = applications_data["count"]
    
    response_body = ApplicationsResponse(
        partnerUID = partner_uid,
        agencyUID = agency_uid,
        count=applications_count,
        applications = applications_objects
    ).json(by_alias=True)

    return HTMLResponse(content=response_body, status_code=200)
    
    




