import zeep
from typing import Optional
from . import model, io
from zeep.xsd import SkipValue


async def get_fp_service(wsdl_url: str = "https://secure.financepro.net/financepro/webservices/QuoteService.asmx?wsdl", patch: Optional[io.PatchXml] = None) -> zeep.AsyncClient:
    if patch is None:
        patch = io.PatchXml()
    client = zeep.AsyncClient(wsdl=wsdl_url, plugins=[patch])
    service = client.bind("QuoteService", "QuoteServiceSoap12")
    return service


def get_soap_headers(login, key) -> dict:
    response = {
        "AuthHeader": {
            "Key": key,
            "Login": {
                "LoginName": login,
                "UserID": SkipValue,  # FIXED by .utils.PatchXML -- otherwise this comes in as SkipValue string literal
            },
            "SiteID": SkipValue,  # FIXED by .utils.PatchXML -- otherwise this comes in as SkipValue string literal
            "LogImport": True,
        }
    }
    return response


def get_quote_request(
    application: model.Application, soap_headers: dict, pf_partner: str = "Stetson"
) -> dict:
    application_level_fees = {f: SkipValue for f in model.ApplicationLevelFeeType}
    for f in application.fees:
        application_level_fees[f.type] = str(f.amount)
    if pf_partner == "Stetson":
        agency = {
            "TerritoryID": SkipValue,
            "Name": application.agency.name,
            "SearchCode": application.agency.searchCode,
            "ContactName": application.agency.contact.name,
            "Phone": application.agency.contact.phone,
            "Fax": application.agency.contact.fax,
            "Email": application.agency.contact.email,
            "Address1": application.agency.addresses.business.address1,
            "Address2": application.agency.addresses.business.address2,
            "City": application.agency.addresses.business.city,
            "State": application.agency.addresses.business.state.value,
            "Zip": application.agency.addresses.business.zip,
            "ExternalCompanyGuid": SkipValue,
            "AddIfNotFound": True,
        }
        insured = {
            "SearchCode": application.insured.searchCode,
            "Name": application.insured.name,
            "Address1": application.insured.addresses.business.address1,
            "Address2": application.insured.addresses.business.address2,
            "City": application.insured.addresses.business.city,
            "State": application.insured.addresses.business.state.value,
            "Country": "US",
            "Zip": application.insured.addresses.business.zip,
            "Phone": application.insured.phone,
            "Fax": application.insured.fax,
            "Email": application.insured.email,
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
                "SetupFee": application_level_fees[
                    model.ApplicationLevelFeeType.SETUP_FEE
                ],
                "OverrideCalc": SkipValue,
                "Renewal": application.isRenewal,  # TODO use SkipValue if removed from model
                "NumberOfPayments": SkipValue,
                "NumPaymentsTowardsDown": SkipValue,
                "AmountFinanced": SkipValue,
                "DownPayment": SkipValue,
                "PaymentAmount": SkipValue,
                "InterestRate": SkipValue,
                "FirstPaymentDue": SkipValue,
                "EffectiveAPR": SkipValue,
                "DocStampFee": application_level_fees[
                    model.ApplicationLevelFeeType.DOC_STAMP_FEE
                ],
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
                        get_policy_for_quote_request(p, partner=pf_partner)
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
    policy: model.Policy, partner: str = "Stetson"
) -> dict:
    policy_level_fees = {f: SkipValue for f in model.PolicyLevelFeeType}
    for f in policy.fees:
        policy_level_fees[f.type] = str(f.amount)
    insurance_company = {
        "TerritoryID": SkipValue,
        "Name": policy.insurer.name,
        "SearchCode": policy.insurer.searchCode,
        "ContactName": policy.insurer.contact.name,
        "Phone": policy.insurer.contact.phone,
        "Fax": policy.insurer.contact.fax,
        "Email": policy.insurer.contact.email,
        "Address1": policy.insurer.addresses.business.address1,
        "Address2": policy.insurer.addresses.business.address2,
        "City": policy.insurer.addresses.business.city,
        "State": policy.insurer.addresses.business.state.value,
        "Zip": policy.insurer.addresses.business.zip,
        "ExternalCompanyGuid": SkipValue,
    }
    general_agency = {
        "TerritoryID": SkipValue,
        "Name": policy.generalAgency.name,
        "SearchCode": policy.generalAgency.searchCode,
        "ContactName": policy.generalAgency.contact.name,
        "Phone": policy.generalAgency.contact.phone,
        "Fax": policy.generalAgency.contact.fax,
        "Email": policy.generalAgency.contact.email,
        "Address1": policy.generalAgency.addresses.business.address1,
        "Address2": policy.generalAgency.addresses.business.address2,
        "City": policy.generalAgency.addresses.business.city,
        "State": policy.generalAgency.addresses.business.state.value,
        "Zip": policy.generalAgency.addresses.business.zip,
        "ExternalCompanyGuid": SkipValue,
    }
    if partner == "Stetson":
        policy_dict = {
            "SiteID": SkipValue,
            "ID": SkipValue,
            "InsuranceCompanyID": SkipValue,
            "GeneralAgentID": SkipValue,
            "BrokerID": SkipValue,
            "InceptionDate": f"{policy.inceptionDate}T00:00:00",
            # NOTE: EffectiveDate (policy.effectiveDate) is neither required nor returned by FP
            "ExpirationDate": f"{policy.expirationDate}T00:00:00",
            "PolicyNumber": policy.policyNumber,
            "CoverageType": policy.coverageType,
            "GrossPremium": str(policy.premium),
            "MinEarnedPercent": policy.minimumEarnedPercent or SkipValue,
            "MinDownPayPercent": SkipValue,
            "PolicyFee": policy_level_fees[model.PolicyLevelFeeType.POLICY_FEE],
            "PolicyTerm": policy.policyTermMonths,
            "MinDownPayment": SkipValue,
            "TaxStampFee": policy_level_fees[model.PolicyLevelFeeType.TAX_STAMP_FEE],
            "BrokerFee": policy_level_fees[model.PolicyLevelFeeType.BPOKER_FEE],
            "InspectionFee": policy_level_fees[model.PolicyLevelFeeType.INSPECTION_FEE],
            "UnearnedFees": SkipValue,
            "DownPayment": SkipValue,
            "AmountFinanced": SkipValue,
            "DateEntered": SkipValue,
            "PolicyType": SkipValue,
            "EnteredByUserID": SkipValue,
            "FLDocStampFee": SkipValue,
            "ShortRate": policy.hasShortRateTerms,
            "Auditable": SkipValue,
            "CancelTerms": SkipValue,
            "PUCFilings": policy.pucFilings,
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
