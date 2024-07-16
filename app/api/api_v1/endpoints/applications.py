import json

from ..middleware.oauth import require_scopes

from fastapi import APIRouter, Depends
from fastapi.responses import HTMLResponse

from ..exceptions.exceptions import BadRequestException, InternalException

from .bodydata.request.applications import ApplicationsRequest
from .bodydata.response.applications import ApplicationsResponse, Status, Application as ApplicationResponse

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

            app_data['newstatus'] = {}

            # Transform agreement status
            if app_data['agreement_status'] is not None:
                if app_data['agreement_status'] in ('insured_signed'):
                    app_data['newstatus']['insured_signed'] = True
                
                if app_data['agreement_status'] in ('completed', 'activated', 'intent_to_cancel', 'cancelled'):
                    app_data['newstatus']['insured_signed'] = True
                    app_data['newstatus']['broker_signed'] = True
                
                if app_data['agreement_status'] in ('activated', 'intent_to_cancel', 'cancelled'):
                    app_data['newstatus']['loan_activated'] = True

                if app_data['agreement_status'] in ('late_payment', 'intent_to_cancel', 'cancelled'):
                    app_data['newstatus']['late_payment'] = True
                
                if app_data['agreement_status'] in ('intent_to_cancel', 'cancelled'):
                    app_data['newstatus']['intent_to_cancel'] = True

                if app_data['agreement_status'] in ('cancelled'):
                    app_data['newstatus']['cancelled'] = True

                if app_data['agreement_status'] in ('created'):
                    app_data['newstatus']['quote_selected'] = True
            else:
                app_data['newstatus']['nothing_selected'] = True

            # Since agreement status is not part of the return object, we remove it
            del app_data['agreement_status']

            app_data['status'] = Status(
                quoteSelected=app_data['newstatus'].pop('quote_selected', False),
                insuredSigned=app_data['newstatus'].pop('insured_signed', False),
                brokerSigned=app_data['newstatus'].pop('broker_signed', False),
                activated=app_data['newstatus'].pop('loan_activated', False),
                latePayment=app_data['newstatus'].pop('late_payment', False),
                intentToCancel=app_data['newstatus'].pop('intent_to_cancel', False),
                cancelled=app_data['newstatus'].pop('cancelled', False),
            )

            del app_data['newstatus']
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
    
    




