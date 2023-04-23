import zeep
from app.api.api_v1.db.agency import get_agency_for_xml_from_db

# from app.api.api_v1.endpoints.application import ApplicationRequestDTO, PolicyRequestDTO


# from app.api.api_v1.endpoints.application import InternalApplication
from . import models, io, db
from psycopg.rows import dict_row
from zeep.xsd import SkipValue
from lxml import etree


class FP:
    def __init__(self):
        self.url = "https://secure.financepro.net/financepro/webservices/QuoteService.asmx?wsdl"
        self.patch = io.PatchXml()
        self.client = zeep.AsyncClient(wsdl=self.url, plugins=[self.patch])
        self.service = self.client.bind("QuoteService", "QuoteServiceSoap12")
        return

    def get_quote_request_xml(self, quote_request: dict) -> str:
        request_message = self.client.create_message(
            self.service, "SubmitQuote", **quote_request
        )
        request_string = etree.tostring(
            etree.ElementTree(request_message), pretty_print=True, encoding=str
        )
        return request_string

    async def get_quote(self, quote_request: dict) -> dict:
        # TYPE the outgoing stuff please and the stuff coming back
        # Also will be really really useful for data lake stuff in JSON instead of XML for the data lake.
        response_message = await self.service.SubmitQuote(**quote_request)
        # NOTE hey Jonah this is the fucking money right here, this is what we get back
        response_dict = zeep.helpers.serialize_object(response_message)
        return response_dict

    def get_agreement_request_xml(self, quote_id: str, soap_headers: dict) -> str:
        url_request = {
            "quoteID": quote_id,  # e.g. QuoteID from quote response
            "_soapheaders": soap_headers,
        }
        request_message = self.client.create_message(
            self.service, "GetQuoteAgreementURL", **url_request
        )
        request_string = etree.tostring(
            etree.ElementTree(request_message), pretty_print=True, encoding=str
        )
        return request_string

    async def get_agreement(self, quote_id: str, soap_headers: dict) -> str:
        url_request = {
            "quoteID": quote_id,  # e.g. QuoteID from quote response
            "_soapheaders": soap_headers,
        }
        response_message = await self.service.GetQuoteAgreementURL(**url_request)
        response_str = zeep.helpers.serialize_object(response_message)
        return response_str


def get_soap_headers(
    login: str, key: str, user_id: str = None, site_id: str = None, password: str = None
) -> dict:
    # when Zeep sends the request, it converts the two instances of SkipValue below
    # into literal strings: "SkipValue"
    # io.PatchXML fixes this
    login_dict = {
        "LoginName": login,
        "UserID": user_id or SkipValue,
    }
    if password:
        login_dict["LoginPassword"] = password
    response = {
        "AuthHeader": {
            "Key": key,
            "Login": login_dict,
            "SiteID": site_id or SkipValue,
            "LogImport": True,
        }
    }
    return response


def get_quote_request(
    application: any, soap_headers: dict, pf_provider: str = "Stetson"
) -> dict:
    # application_level_fees = {f: SkipValue for f in models.ApplicationLevelFeeType}
    # for f in application.fees:
    #     application_level_fees[f.type] = str(f.amount)
    if pf_provider == "Stetson":
        agencyForXML = get_agency_for_xml_from_db(application.agency)

        agency = {
            "TerritoryID": SkipValue,
            "Name": agencyForXML.name,
            "SearchCode": SkipValue,  # application.agency.searchCode, ## for now we have no search code for Pavo
            "ContactName": agencyForXML.contact.name,
            "Phone": agencyForXML.contact.phone,
            "Fax": agencyForXML.contact.fax,
            "Email": agencyForXML.contact.email,
            "Address1": agencyForXML.addresses.business.address1,
            "Address2": agencyForXML.addresses.business.address2,
            "City": agencyForXML.addresses.business.city,
            "State": agencyForXML.addresses.business.state.value,
            "Zip": agencyForXML.addresses.business.zip,
            "ExternalCompanyGuid": SkipValue,
            "AddIfNotFound": True,
        }

        # Get insured by ID from database.
        insured = {
            # TODO Russell actually says we "should" use searchCodes to identify insureds.
            # should we consider using something there? maybe wait till we're matching them uniquely?
            "SearchCode": SkipValue,  # application.insured.searchCode,
            "Name": application.insured.name,
            "Address1": application.insured.addresses.business.address1,
            "Address2": application.insured.addresses.business.address2,
            "City": application.insured.addresses.business.city,
            "State": application.insured.addresses.business.state.value,
            "Country": "US",
            "Zip": application.insured.addresses.business.zip,
            "Phone": application.insured.contact.phone,
            "Fax": application.insured.contact.fax,
            "Email": application.insured.contact.email,
            "YearsInBusiness": SkipValue,
            "DBAName": application.insured.dba,
            "InsuredExternalGuid": SkipValue,
            "UseRiskAddress": SkipValue,
        }
        quote_request = {
            "q": {
                "Agency": {k: v for k, v in agency.items() if v is not None},
                "Insured": {k: v for k, v in insured.items() if v is not None},
                "AccountType": application.type,
                "PaymentFrequency": "Monthly",
                "InsuredPaymentMethod": SkipValue,
                # "SetupFee": application_level_fees[
                #     models.ApplicationLevelFeeType.SETUP_FEE
                # ],
                "SetupFee": 1.0,
                "OverrideCalc": SkipValue,
                "Renewal": SkipValue,
                "NumberOfPayments": SkipValue,
                "NumPaymentsTowardsDown": SkipValue,
                "AmountFinanced": SkipValue,
                "DownPayment": SkipValue,
                "PaymentAmount": SkipValue,
                "InterestRate": SkipValue,
                "FirstPaymentDue": SkipValue,
                "EffectiveAPR": SkipValue,
                # "DocStampFee": application_level_fees[
                #     models.ApplicationLevelFeeType.DOC_STAMP_FEE
                # ],
                "DocStampFee": 1.0,
                "BaseInterestRate": SkipValue,
                "ExternalQuoteGuid": SkipValue,
                "Locked": SkipValue,
                "CalculateQuote": True,
                "StateForLaws": SkipValue,
                "TotalGrossPremium": SkipValue,
                "EffectiveDate": SkipValue,
                "FinanceCharge": SkipValue,
                "AgentCompensation": SkipValue,
                "Policies": {
                    "Policy": [
                        get_policy_for_quote_request(
                            p, provider=pf_provider, application=application
                        )
                        for p in application.policies
                    ]
                },
                "SaveQuote": True,
                "PrevailFee": SkipValue,
                "FundingDelayDays": SkipValue,
            },
            "replaceExisting": SkipValue,
            "_soapheaders": soap_headers,
        }
        return quote_request
    else:
        return {}


def get_policy_for_quote_request(
    policy: any,
    provider: str = "Stetson",
    application: any = None,
) -> dict:
    # BENJAMIN have commented out as not sure the payload i have setup for testing has enough for me to generate these for now.
    # They are hard coded below.
    # policy_level_fees = {f: SkipValue for f in models.PolicyLevelFeeType}
    # for f in policy.fees:
    #     policy_level_fees[f.type] = str(f.amount)
    # NOTE per Capital, all carriers and intermediaries must have a company name and zip
    # for others I'm allowing SkipValue below (for the moment)
    with db.pool.connection() as conn:
        with conn.cursor(row_factory=dict_row) as cur:
            properties = cur.execute(
                """
                select pc.carrier_name  
                    , pc.addresses     
                    , pc.contact       
                    , pc.carrier_creds 
                from mapping.provider_carrier pc
                    join reference.provider p
                        on pc.provider_uid = p.provider_uid
                where pc.carrier_uid = %(carrier_uid)s
                    and p.provider_name like 'Stetson%%'
                """,
                {"carrier_uid": application.carrier.uid},
            ).fetchone()
            address = properties.get("addresses").get("business")
            contact = properties.get("contact") or {}
            search_code = properties.get("carrier_creds").get("searchCode")
    insurance_company = {
        "TerritoryID": SkipValue,
        "Name": properties["carrier_name"],
        "SearchCode": search_code,
        "ContactName": contact.get("name", SkipValue),
        "Phone": contact.get("phone", SkipValue),
        "Fax": contact.get("fax", SkipValue),
        "Email": contact.get("email", SkipValue),
        "Address1": address.get("address1", SkipValue),
        "Address2": address.get("address2", SkipValue),
        "City": address.get("city", SkipValue),
        "State": address.get("state", SkipValue),
        "Zip": address.get("zip"),
        "ExternalCompanyGuid": SkipValue,
    }
    # TODO not only is this entire section temporary till we do multi-quotes properly
    # but in particular this section only adds one GA from the first intermediary (no broker handling)
    with db.pool.connection() as conn:
        with conn.cursor(row_factory=dict_row) as cur:
            properties = cur.execute(
                """
                select pi.intermediary_name  
                    , pi.addresses     
                    , pi.contact       
                    , pi.intermediary_creds 
                from mapping.provider_intermediary pi
                    join reference.provider p
                        on pi.provider_uid = p.provider_uid
                where pi.intermediary_uid = %(intermediary_uid)s
                    and p.provider_name like 'Stetson%%'
                """,
                # {"intermediary_uid": policy.intermediaries[0].uid}, BENJAMIN i changed this too for a wee hard codee. Need to add logic here to check if "SameasAPPLICATION flag was set."
                {"intermediary_uid": application.intermediaries[0].uid},
            ).fetchone()
            address = properties.get("addresses").get("business")
            contact = properties.get("contact") or {}
            search_code = properties.get("intermediary_creds").get("searchCode")
    general_agency = {
        "TerritoryID": SkipValue,
        "Name": properties["intermediary_name"],
        "SearchCode": search_code,
        "ContactName": contact.get("name", SkipValue),
        "Phone": contact.get("phone", SkipValue),
        "Fax": contact.get("fax", SkipValue),
        "Email": contact.get("email", SkipValue),
        "Address1": address.get("address1", SkipValue),
        "Address2": address.get("address2", SkipValue),
        "City": address.get("city", SkipValue),
        "State": address.get("state", SkipValue),
        "Zip": address.get("zip"),
        "ExternalCompanyGuid": SkipValue,
    }
    with db.pool.connection() as conn:
        with conn.cursor(row_factory=dict_row) as cur:
            properties = cur.execute(
                """
                select pl.lob_alias 
                from mapping.provider_lob pl
                    join reference.provider p
                        on pl.provider_uid = p.provider_uid
                where pl.lob_uid = %(lob_uid)s
                    and p.provider_name like 'Stetson%%'
                """,
                {"lob_uid": policy.lob_uid},
            ).fetchone()
            lob = properties.get("lob_alias")
    if provider == "Stetson":
        policy_dict = {
            "SiteID": SkipValue,
            "ID": SkipValue,
            "InsuranceCompanyID": SkipValue,
            "GeneralAgentID": SkipValue,
            "BrokerID": SkipValue,
            "InceptionDate": f"{policy.inceptionDate}T00:00:00",
            "ExpirationDate": f"{policy.expirationDate}T00:00:00",
            "PolicyNumber": policy.policyNumber,
            "CoverageType": lob,
            "GrossPremium": str(policy.premium),
            # "MinEarnedPercent": policy.minimumEarnedPercent or SkipValue, BENJAMIN skipped this for now as it wasnt on sample request
            "MinEarnedPercent": SkipValue,
            "MinDownPayPercent": SkipValue,
            # "PolicyFee": policy_level_fees[models.PolicyLevelFeeType.POLICY_FEE],
            "PolicyFee": 1,
            "PolicyTerm": policy.policyTerm,
            "MinDownPayment": SkipValue,
            # "TaxStampFee": policy_level_fees[models.PolicyLevelFeeType.TAX_STAMP_FEE],
            # "BrokerFee": policy_level_fees[models.PolicyLevelFeeType.BPOKER_FEE],
            # "InspectionFee": policy_level_fees[
            #     models.PolicyLevelFeeType.INSPECTION_FEE
            # ],
            "TaxStampFee": 1,
            "BrokerFee": 1,
            "InspectionFee": 1,
            "UnearnedFees": SkipValue,
            "DownPayment": SkipValue,
            "AmountFinanced": SkipValue,
            "DateEntered": SkipValue,
            "PolicyType": SkipValue,
            "EnteredByUserID": SkipValue,
            "FLDocStampFee": SkipValue,
            # "ShortRate": policy.hasShortRateTerms,
            "ShortRate": SkipValue,  # Benjamin another skip here. Not entirely sure where this comes from along with the others
            "Auditable": SkipValue,
            "CancelTerms": SkipValue,
            # "PUCFilings": policy.hasFilings,
            "PUCFilings": SkipValue,  # Todo make our incoming request Policy fully accomodate all these values and then fill them in again. Not entirely sure why they dont.
            "AccountPolicyID": SkipValue,
            "LastModifiedByUserID": SkipValue,
            "LastModifiedDate": SkipValue,
            "QuoteID": SkipValue,
            "ActivatedPolicyID": SkipValue,
            "InsuranceCompany": {
                k: v for k, v in insurance_company.items() if v is not None
            },
            "GeneralAgency": {k: v for k, v in general_agency.items() if v is not None},
        }
        return policy_dict
    else:
        return {}
