import json

from ..middleware.oauth import require_scopes

from fastapi import APIRouter, Depends
from fastapi.responses import HTMLResponse

from ..exceptions.exceptions import BadRequestException, InternalException

from .bodydata.request.applications import ApplicationsRequest
from .bodydata.response.applications import ApplicationsResponse, Status, Application as ApplicationResponse

from ..models.application import Application

router = APIRouter()

@router.get("/")
async def get_applications(
    request: ApplicationsRequest,
    _=Depends(require_scopes(["use:internal"]))
):
    print("get_applications")
    partner_uid = request.partner_uid
    agency_uid = request.agency_uid
    
    applications_data = await Application.get_applications_by_agency(agency_uid)
    print(applications_data)

    # Convert each dict in the list to an Application object
    applications_objects = [Application(**app) for app in applications_data]
        
    applications_objects = []
    for app_data in applications_data:
        # Transform keys
        app_data['uid'] = app_data.pop('application_uid', None)
        app_data['insuredName'] = app_data.pop('insured_name', None)
        app_data['carrierName'] = app_data.pop('carrier_name', None)
        app_data['policyLOBs'] = app_data.pop('lobs', None)
        app_data['carriers'] = app_data.pop('carriers', None)
        app_data['provider'] = app_data.pop('provider_name', None)
        app_data['status'] = Status(
            insuredSigned=app_data.pop('insured_signed', False),
            brokerSigned=app_data.pop('broker_signed', False),
            activated=app_data.pop('loan_activated', False),
            intentToCancel=app_data.pop('intent_to_cancel', False)
        )
        applications_objects.append(ApplicationResponse(**app_data))
    
    response_body = ApplicationsResponse(
        partnerUID = partner_uid,
        agencyUID = agency_uid,
        applications = applications_objects
    ).json(by_alias=True)

    return HTMLResponse(content=response_body, status_code=200)
    
    




