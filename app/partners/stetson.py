import os, zeep
from ..util import model
from ..util.fp import get_soap_headers, get_quote_request
from ..util.io import PatchXml

# set the WSDL URL; this is the schema for all FinancePro requests and responses
wsdl_url = "https://secure.financepro.net/financepro/webservices/QuoteService.asmx?wsdl"


def call_stetson(stetson_application: model.Application) -> dict:
    # initialize zeep client and service
    xml_patch = PatchXml()
    client = zeep.Client(wsdl=wsdl_url, plugins=[xml_patch])
    service = client.bind("QuoteService", "QuoteServiceSoap12")

    # get the soap headers
    soap_headers = get_soap_headers(
        os.environ.get("STETSON_LOGIN"), os.environ.get("STETSON_KEY")
    )

    # format the request and send it
    quote_request = get_quote_request(
        application=stetson_application, soap_headers=soap_headers, pf_partner="Stetson"
    )
    quote_response = service.SubmitQuote(**quote_request)
    response = zeep.helpers.serialize_object(quote_response)

    # send the GetQuoteAgreementURL SOAP request
    url_request = {
        "quoteID": quote_response["QuoteID"],
        "_soapheaders": soap_headers,
    }
    url_response = service.GetQuoteAgreementURL(**url_request)

    # add the quote agreement URL into the original quote response for now
    # (split this out later into a separate endpoint, maybe)
    # and return the response
    response["QuoteAgreementURL"] = zeep.helpers.serialize_object(url_response)
    return response


stetson_dais_test = {
    "clientId": "ab018562-1093-4817-8129-8e55cb310afd",
    "intake": {
        "analytics_userBrowserType": {
            "qid": "analytics_userBrowserType",
            "type": "ANSWER",
            "answer": "Chrome",
        },
        "analytics_userScreenWidth": {
            "qid": "analytics_userScreenWidth",
            "type": "ANSWER",
            "answer": 1440,
        },
        "client.phoneNumber": {
            "qid": "client.phoneNumber",
            "type": "ANSWER",
            "answer": "7074410787",
        },
        "client.zipcode": {
            "qid": "client.zipcode",
            "type": "ANSWER",
            "answer": "30096",
        },
        "client.city": {"qid": "client.city", "type": "ANSWER", "answer": "Norcross"},
        "client.state": {"qid": "client.state", "type": "ANSWER", "answer": "GA"},
        "NamedInsured_MailingAddress_LineOne_A": {
            "qid": "NamedInsured_MailingAddress_LineOne_A",
            "type": "ANSWER",
            "answer": "123 Main Street",
        },
        "NamedInsured_MailingAddress_CityName_A": {
            "qid": "NamedInsured_MailingAddress_CityName_A",
            "type": "ANSWER",
            "answer": "Norcross",
        },
        "NamedInsured_MailingAddress_StateOrProvinceCode_A": {
            "qid": "NamedInsured_MailingAddress_StateOrProvinceCode_A",
            "type": "ANSWER",
            "answer": "GA",
        },
        "CommercialStructure_PhysicalAddress_CountyName_A": {
            "qid": "CommercialStructure_PhysicalAddress_CountyName_A",
            "type": "ANSWER",
        },
        "client.country": {"qid": "client.country", "type": "ANSWER", "answer": "US"},
        "client.address1": {
            "qid": "client.address1",
            "type": "ANSWER",
            "answer": "123 Main Street",
        },
        "Location_PhysicalAddress_Latitude_A": {
            "qid": "Location_PhysicalAddress_Latitude_A",
            "type": "ANSWER",
            "answer": "30.4723944",
        },
        "google.places.id": {
            "qid": "google.places.id",
            "type": "ANSWER",
            "answer": "ChIJl-TZ76UyW4YR6aGkU7LIUhE",
        },
        "client.website": {"qid": "client.website", "type": "ANSWER"},
        "NamedInsured_MailingAddress_PostalCode_A": {
            "qid": "NamedInsured_MailingAddress_PostalCode_A",
            "type": "ANSWER",
            "answer": "30096",
        },
        "client.name": {
            "qid": "client.name",
            "type": "ANSWER",
            "answer": "Bills Boot Shop",
        },
        "Location_PhysicalAddress_Longitude_A": {
            "qid": "Location_PhysicalAddress_Longitude_A",
            "type": "ANSWER",
            "answer": "-97.7970045",
        },
        "client.industry.naics": {
            "qid": "client.industry.naics",
            "type": "ANSWER",
            "answer": "812910",
        },
        "client.DBA": {"qid": "client.DBA", "type": "ANSWER"},
        "client.address2": {"qid": "client.address2", "type": "ANSWER"},
        "NamedInsured.Emailaddress": {
            "qid": "NamedInsured.Emailaddress",
            "type": "ANSWER",
        },
        "insuredFax": {"qid": "insuredFax", "type": "ANSWER"},
        "riskAddressSameAsBusinessAddress": {
            "qid": "riskAddressSameAsBusinessAddress",
            "type": "ANSWER",
            "answer": "YES",
        },
        "insuredStreetAddress": {
            "qid": "insuredStreetAddress",
            "type": "ANSWER",
            "answer": "123 Main Street",
        },
        "insuredStreetAddress_Line2": {
            "qid": "insuredStreetAddress_Line2",
            "type": "ANSWER",
        },
        "insuredCity": {"qid": "insuredCity", "type": "ANSWER", "answer": "Norcross"},
        "insuredState": {"qid": "insuredState", "type": "ANSWER", "answer": "GA"},
        "insuredZip": {"qid": "insuredZip", "type": "ANSWER", "answer": "30096"},
        "agency.name": {
            "qid": "agency.name",
            "type": "ANSWER",
            "answer": "USPF Insurance Group",
        },
        "Location_PhysicalAddress_LineOne_A": {
            "qid": "Location_PhysicalAddress_LineOne_A",
            "type": "ANSWER",
            "answer": "280 Technology Parkway",
        },
        "Location_PhysicalAddress_LineTwo_A": {
            "qid": "Location_PhysicalAddress_LineTwo_A",
            "type": "ANSWER",
        },
        "agentCity": {"qid": "agentCity", "type": "ANSWER", "answer": "Norcross"},
        "agencyState": {"qid": "agencyState", "type": "ANSWER", "answer": "GA"},
        "agencyZipCode": {"qid": "agencyZipCode", "type": "ANSWER", "answer": "30092"},
        "Producer_ContactPerson_FullName_A": {
            "qid": "Producer_ContactPerson_FullName_A",
            "type": "ANSWER",
            "answer": os.environ.get("STETSON_NAME"),
        },
        "Producer_PhoneNumber_A": {
            "qid": "Producer_PhoneNumber_A",
            "type": "ANSWER",
            "answer": "6784856242",
        },
        "agencyFax": {"qid": "agencyFax", "type": "ANSWER", "answer": "1111111111"},
        "agentEmail": {
            "qid": "agentEmail",
            "type": "ANSWER",
            "answer": os.environ.get("STETSON_EMAIL"),
        },
        "quoteProposalEmail": {
            "qid": "quoteProposalEmail",
            "type": "ANSWER",
            "answer": "benjamin+proposal@finsure.us",
        },
        "InsuranceCompany": {
            "qid": "InsuranceCompany",
            "type": "ANSWER",
            "answer": "Evergreen",
        },
        "policyNumber": {"qid": "policyNumber", "type": "ANSWER", "answer": "TBD"},
        "coverageType": {"qid": "coverageType", "type": "ANSWER", "answer": "Package"},
        "GeneralAgency": {
            "qid": "GeneralAgency",
            "type": "ANSWER",
            "answer": "5-Star Specialty",
        },
        "policyRenewal": {"qid": "policyRenewal", "type": "ANSWER", "answer": "NO"},
        "effectiveDate": {
            "qid": "effectiveDate",
            "type": "ANSWER",
            "answer": "2021-09-23T09:12:49-06:00",
        },
        "policyTermMonths": {
            "qid": "policyTermMonths",
            "type": "ANSWER",
            "answer": "12",
        },
        "expirationDate": {
            "qid": "expirationDate",
            "type": "ANSWER",
            "answer": "2022-09-23T09:12:49-06:00",
        },
        "PolicyPremium": {"qid": "PolicyPremium", "type": "ANSWER", "answer": "750"},
        "minimumEarnedPercent": {"qid": "minimumEarnedPercent", "type": "ANSWER"},
        "Policy_ServiceFeeAmount_A": {
            "qid": "Policy_ServiceFeeAmount_A",
            "type": "ANSWER",
        },
        "Surplus_ServiceFeeAmount_A": {
            "qid": "Surplus_ServiceFeeAmount_A",
            "type": "ANSWER",
        },
        "shortRateTerms": {"qid": "shortRateTerms", "type": "ANSWER", "answer": "NO"},
        "pucFilings": {"qid": "pucFilings", "type": "ANSWER", "answer": "NO"},
        "PolicyInception": {
            "qid": "PolicyInception",
            "type": "ANSWER",
            "answer": "2021-09-23T09:12:31-06:00",
        },
    },
    "effectiveDate": "2023-03-03",
}
