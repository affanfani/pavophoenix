import asyncio
import time
from fastapi import APIRouter
from fastapi.params import Body

from app.api.api_v1.middleware.jwt import JWT, assert_access_conditions, get_jwt_token
from ..models import application as app, quote as qt, quote_parameters as qp
from app.utils import io
from aws_lambda_powertools import Metrics, Logger, Tracer

from fastapi import HTTPException, status
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials
from fastapi import Depends
from pydantic import BaseModel
from typing import Optional
import jwt


public_key = """-----BEGIN PUBLIC KEY-----
MIICIjANBgkqhkiG9w0BAQEFAAOCAg8AMIICCgKCAgEA24hi+YJXPt3yEUCVwMe4
DgLhUKVII4mKzQytD+Wnavu/rEsq0VXuc6DkUwUFrHBeO+sSL3A+23NYVOnDYyIP
We858z1iE+ZK2PusbFYumAfvLTs/bYS33NE8k6AV7zrBFEIvFgDwD6VpXo4tWfsN
/aGOSL4rmNucWYWku5qzGkbDx1IC8Hteu8QpEnMuiXOi3qyAmDYztf581NHBBP16
AA1zds2RB3Ro2xfXsrs+VeLq53I30PQhkNW7PNuZ7m8Lt77ASdtWjSQW5EQZZ5iu
a4eiEU/1/97mSkjAE8WGWhDEymglC2izx00AU7qnLrrHBmKz4K1dqkaghIzdIeQL
ZBSjCDVix8/t3pD03Y51gtDJsJ6XW+jDdsqV0q6wsyDHdYDjZ4HgGm8qpaKfiGbr
FxBC7z04oo65hyo2iqUG1Y/oGehVetlBaq0IqJTy+MvZiF3GXNE+am8z14E99Rin
c32lfnf53O1rgVQftIZXK/jNK40SNQPdX7P5gDOY+JUljTfcPSZkPVKF4XRDY6cZ
ZjLxtE1F8Jg10qG4ptcVvKwHjHTb8G1CHUli9pgsnmE0FO2ojS8XrkAzmENyzrHx
lE4FWH9+Zo+zw5DCOX5hdJUS1P0Vl0oqR5d/3Ipt7s7HuRKyJEFtKDtSXXFD7Sij
CPvSnhokd0AkrYGkgNmlTx0CAwEAAQ==
-----END PUBLIC KEY-----"""


class TokenData(BaseModel):
    email: Optional[str] = None
    third_party: Optional[str] = None


# Initializing Bearer scheme
security = HTTPBearer()


def verify_token(credentials: HTTPAuthorizationCredentials = Depends(security)):
    try:
        payload = jwt.decode(credentials.credentials, public_key, algorithms=["RS256"])
        email: str = payload.get("email")
        third_party: str = payload.get("third_party")
        if email is None or third_party is None:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Could not validate credentials",
            )
            # raise credentials_exception
        token_data = TokenData(email=email, third_party=third_party)
    except jwt.ExpiredSignatureError:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Signature has expired",
        )
    except jwt.InvalidTokenError:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid token or does not match the given payload",
        )
    except Exception:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Unable to validate credentials",
        )
    return token_data


# Set up logger
logger = Logger(level="INFO")
tracer = Tracer()
metrics = Metrics()

router = APIRouter()

# All response here can be the same.

# BENJAMIN all of these are somewhat based on the minimum I know i will get from the sample send-application-request
# That you defined. This is most apparent in the policy.
# This is simply because otherwise there are an overwhelming amount of fields attached
# TODO also alias all the things to make casing consistent.
# I was moving VERY fast through here so unfortunately some little things like that have been left by the way side to
# Priorities trying to get this thing working for now.


@router.post("/")
async def post_application(
    application: app.NewApplicationDTO = Body(...),
    jwt=Depends(assert_access_conditions(required_scopes=["post:application"])),
) -> app.ApplicationResponseDTO:
    try:
        start_time = time.time()
        logger.info("Received new application:")
        logger.info(application)

        new_application = await create_application_object(application)
        logger.info("Created new application object:")
        logger.info(new_application)

        await generate_quotes_for_application(new_application)
        logger.info("Generated quotes for application:")
        logger.info(new_application.quotes)

        await save_application_to_db(new_application)
        logger.info("Saved application to database")

        await process_quotes(new_application)

        response = create_response(new_application)
        logger.info("Created response object:")
        logger.info(response)

        elapsed_time = time.time() - start_time
        logger.info(f"Endpoint took {elapsed_time} seconds to process the request.")
        response_with_capital_first = (
            app.order_application_dto_quotes_by_provider_capital(response)
        )

        return response_with_capital_first
    except Exception as e:
        # Still return an application as part of the error response but give it the uid of 0
        # so that we can identify it as an error response.
        return app.ApplicationResponseDTO(
            uid="0",
        )


@router.get("/{uid}")
async def get_application(
    uid: str,
    jwt=Depends(assert_access_conditions(required_scopes=["get:application"])),
):
    application = await app.Application.from_uid(uid)

    # TODO MEDIUM-PRIORITY should an async loop be done any differently?
    if application.quotes:
        for quote in application.quotes:
            if not quote.refreshed:
                connector_class = io.get_class(
                    f"..models.providers.{quote.parameters.provider_short_name}.Connector"
                )
                connector = await connector_class.from_quote(quote)
                await connector.get_quote()
                await connector.update_object(quote)
                await quote.update_db()

    response = application.to_dto()
    response_with_capital_first = app.order_application_dto_quotes_by_provider_capital(
        response
    )

    return response_with_capital_first

    # # TODO start building up the response again
    # application_uid = f"app_{KsuidMs()}"

    # # no need for a partner *object*, per se
    # # here we just check that this partner exists in the database
    # partner_uid = application.partner_uid
    # await partner.check_partner_in_db(partner_uid)

    # # again here just check that the agency exists
    # # TODO: we will need to do more than that eventually.
    # # we need to know whether the agency has a general agency,
    # # and who that general agency is.
    # # because that will need to go on the policy.
    # this_agency = await agency.Agency.from_uid(application.agency_uid)
    # if not this_agency:
    #     raise HTTPException(
    #         status_code=404, detail=f"Agency '{application.agency_uid}' not found"
    #     )

    # type = application.type

    # this_insured = insured.Insured.from_dto(application.insured)
    # insured_record = this_insured.get_record()
    # if this_insured.has_new_uid:
    #     if insured_record:
    #         this_insured.update_from_record(insured_record)
    #         this_insured.has_new_uid = False
    #     else:
    #         this_insured.save_to_db()
    # else:
    #     this_insured.update_from_record(insured_record)

    # # TODO BENJAMIN haven't checked to see what this does yet
    # get_quote_request(
    #     application=app.ApplicationRequestDTO, soap_headers={}, pf_provider="Stetson"
    # )

    # if application.carrier:
    #     this_carrier = carrier.Carrier.from_dto(application.carrier)
    #     carrier_record = this_carrier.get_record()
    #     if carrier_record:
    #         this_carrier.update_from_record(carrier_record)
    #     else:
    #         raise HTTPException(
    #             status_code=404, detail=f"Carrier not found: {this_carrier.json()}"
    #         )
    # else:
    #     this_carrier = {"uid": None}

    # if application.intermediaries:
    #     these_intermediaries = {
    #         each_intermediary.placement: intermediary.Intermediary.from_dto(
    #             each_intermediary
    #         )
    #         for each_intermediary in application.intermediaries
    #     }
    #     for v in these_intermediaries.values():
    #         intermediary_record = v.get_record()
    #         if intermediary_record:
    #             v.update_from_record(intermediary_record)
    #         else:
    #             raise HTTPException(
    #                 status_code=404, detail=f"Intermediary not found: {v.json()}"
    #             )
    # else:
    #     these_intermediaries = []

    # # These will ALWAYS come in fresh from the request or so i have been told so safe to always create them
    # # TODO BENJAMIN check for rogue attempts to patch policies
    # # TODO BENJAMIN take a look at this code
    # policy_uids = policy.save_policies_to_db(
    #     application_uid=application_uid, policies=application.policies
    # )

    # internal_application = app.InternalApplication(
    #     partner_uid=partner_uid,
    #     agency_uid=this_agency.uid,
    #     type=type,
    #     insured_uid=this_insured.uid,
    #     carrier_uid=this_carrier.uid,
    #     intermediary_uids=[
    #         each_intermediary.uid for each_intermediary in these_intermediaries
    #     ],
    #     policy_uids=policy_uids,
    # )

    # # TODO save it to the db at this stage.

    # soap_headers = get_soap_headers(
    #     login=os.environ.get("PARTNER_STETSON_ALT_LOGIN"),
    #     key=os.environ.get("PARTNER_STETSON_ALT_KEY"),
    #     password=os.environ.get("PARTNER_STETSON_ALT_PASSWORD"),
    # )

    # quote_request = get_quote_request(
    #     application=internal_application,
    #     soap_headers=soap_headers,
    #     pf_provider="Stetson",
    # )
    # fp = FP()
    # # logger.info(fp.get_quote_request_xml(quote_request))
    # response = await fp.get_quote()

    # Save

    # Some resources must be created beforehand:
    # Partner - we do this ourselves won't be an endpoint for this.
    # GA, if applicable (has to be created before the agency is created, if the agency is related to one)
    # Agency - we do ourselves for now endpoint just for us but its not actually required for client.
    # Intermediaries - we do ourselves for now endpoint just for us but its not actually required for client.
    # Carrier - we do ourselves for now endpoint just for us but its not actually required for client.

    # Things this endpoint might create (write to db)
    # Insured - sometimes new one created (if not found) or we return with existing one. We do not patch via here.
    # Quotes - depending on if anything come back from the provider
    # Policies - depending on if Dais submits with a policy.
    #   Policies will always be new so we will create them if provided.
    # Application
    # pleaseVerify - please add a little context about this still dont quite have head around it.
    # If we attach please verify it essentially means there is more for the frontend to provide us with in the future ideally via a policy patch providing relevant information
    #

    #  partner: Optional[str]
    # agency: str

    # Need a slice of logic in here eventually that determines which quote providers we hit and potentially even how many
    # Different quotes we want from each one.

    # return {}


# @router.patch("/{uid}")
# async def patch_application(uid: str, application: dict) -> ResponseApplication:
#     # Has to effectively go through the process of creating a new application
#     # First gets the existing application if found otherwise errors
#     # Creates an instance of application from existing data then applies patched data on top of it
#     # Prior to applying patched data on top of it need to make sure that each field is valid.
#     # Remembering that we don't patch any child objects, we either create or delete them.
#     # Example case a patch is submitted but a general agency is changed - what do we do
#     # Example case a patch is submitted but only one FIELD is different in the new General agency but with an existing UID is submitted for the General Agency.
#     # Please explicitly define what needs to happen with the other relational fields too.

#     # workaround, since I accidentally included UID in the class itself
#     patch_application = PatchApplication(uid=uid, **application)
#     response = ResponseApplication.create_response(patch_application)
#     return response


# @router.get("/{uid}")
# async def get_application(uid: str) -> ResponseApplication:
#     # We love this one because its just a lookup - PHEW
#     # because of the way I've put all the DB code into the class definitions
#     # the easiest way to pull all the application details is with a PatchApplication object
#     interim = PatchApplication(uid=uid)
#     response = ResponseApplication.create_response(interim)
#     return response


# def build_xml_from_DTOs(application_request: ApplicationRequestDTO) -> str:
#     def add_child_element(parent: Element, tag: str, text: str) -> None:
#         child = SubElement(parent, tag)
#         child.text = text

#     root = Element("ApplicationRequest")

#     # Application
#     application = SubElement(root, "Application")
#     add_child_element(
#         application, "PartnerUID", application_request.partner or "PLACEHOLDER_UID"
#     )
#     add_child_element(application, "AgencyUID", application_request.agency)
#     add_child_element(application, "Type", application_request.type)

#     # Insured
#     this_insured = SubElement(root, "Insured")
#     insured_data = dict(application_request.insured)
#     insured_data["uid"] = insured_data["uid"] or "PLACEHOLDER_UID"
#     for key, value in insured_data.items():
#         if value is not None:
#             add_child_element(this_insured, key, str(value))

#     # Carrier
#     if application_request.carrier:
#         carrier = SubElement(root, "Carrier")
#         carrier_data = dict(application_request.carrier)
#         carrier_data["uid"] = carrier_data["uid"] or "PLACEHOLDER_UID"
#         for key, value in carrier_data.items():
#             if value is not None:
#                 add_child_element(carrier, key, str(value))

#     # Intermediaries
#     if application_request.intermediaries:
#         intermediaries = SubElement(root, "Intermediaries")
#         for interm in application_request.intermediaries:
#             this_intermediary = SubElement(intermediaries, "Intermediary")
#             interm_data = dict(interm)
#             interm_data["uid"] = interm_data["uid"] or "PLACEHOLDER_UID"
#             for key, value in interm_data.items():
#                 if value is not None:
#                     add_child_element(this_intermediary, key, str(value))

#     # Policies
#     policies = SubElement(root, "Policies")
#     for policy in application_request.policies:
#         policy_element = SubElement(policies, "Policy")
#         policy_data = dict(policy)
#         policy_data["customGUID"] = policy_data["customGUID"] or "PLACEHOLDER_UID"
#         for key, value in policy_data.items():
#             if value is not None:
#                 add_child_element(policy_element, key, str(value))

#     return tostring(root, encoding="utf-8", method="xml").decode("utf-8")


async def create_application_object(application_dto):
    new_application = await app.Application.from_dto(application_dto)
    return new_application


async def generate_quotes_for_application(new_application):
    new_application.quotes = []
    async for quote_params in qp.generate_quote_parameters(new_application):
        quote = qt.Quote.from_application(new_application, quote_params=quote_params)
        new_application.quotes.append(quote)
    return new_application


async def save_application_to_db(new_application):
    await new_application.save_to_db()


async def process_quote(quote):
    start_quote_time = time.time()
    logger.info(f"Processing quote: {quote}")

    connector_class = io.get_class(
        f"..models.providers.{quote.parameters.provider_short_name}.Connector"
    )
    logger.info(f"Retrieved connector class: {connector_class}")

    connector = await connector_class.from_quote(quote)
    logger.info(f"Created connector object: {connector}")

    await connector.get_quote()
    logger.info("Retrieved quote data from provider")

    await connector.update_object(quote)
    logger.info("Updated quote object with provider data")

    await quote.update_db()

    end_quote_time = time.time()
    logger.info(f"Processing quote took {end_quote_time - start_quote_time} seconds")


async def process_quotes(new_application):
    await asyncio.gather(*(process_quote(quote) for quote in new_application.quotes))


def create_response(new_application):
    response = new_application.to_dto()
    return response
