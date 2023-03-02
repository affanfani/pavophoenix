from typing import Optional, Annotated
from datetime import date
from fastapi import APIRouter
from pydantic import BaseModel, Field


class Answer(BaseModel):
    # all answers we've seen from Dais so far have a type of ANSWER
    # unanswered questions have no `answer`
    # requiring only `qid` makes the `Intake` spec very easy; see below
    qid: str
    type: Optional[str] = "ANSWER"
    answer: Optional[str] = None


class Intake(BaseModel):
    # these are the answers currently send from Dais. all are optional.
    # some have periods in them, and so require aliases: see https://stackoverflow.com/a/68767813
    client_name: Annotated[Optional[Answer], Field(alias="client.name")] = Answer(qid="client.name")
    client_DBA: Annotated[Optional[Answer], Field(alias="client.DBA")] = Answer(qid="client.DBA")
    client_phoneNumber: Annotated[Optional[Answer], Field(alias="client.phoneNumber")] = Answer(qid="client.phoneNumber")
    client_address1: Annotated[Optional[Answer], Field(alias="client.address1")] = Answer(qid="client.address1")
    client_address2: Annotated[Optional[Answer], Field(alias="client.address2")] = Answer(qid="client.address2")
    client_city: Annotated[Optional[Answer], Field(alias="client.city")] = Answer(qid="client.city")
    client_state: Annotated[Optional[Answer], Field(alias="client.state")] = Answer(qid="client.state")
    client_zipcode: Annotated[Optional[Answer], Field(alias="client.zipcode")] = Answer(qid="client.zipcode")
    client_country: Annotated[Optional[Answer], Field(alias="client.country")] = Answer(qid="client.country")
    client_website: Annotated[Optional[Answer], Field(alias="client.website")] = Answer(qid="client.website")
    google_places_id: Annotated[Optional[Answer], Field(alias="google.places.id")] = Answer(qid="google.places.id")
    Location_PhysicalAddress_Latitude_A: Optional[Answer] = Answer(qid="Location_PhysicalAddress_Latitude_A")
    Location_PhysicalAddress_Longitude_A: Optional[Answer] = Answer(qid="Location_PhysicalAddress_Longitude_A")
    NamedInsured_Emailaddress: Annotated[Optional[Answer], Field(alias="NamedInsured.Emailaddress")] = Answer(qid="NamedInsured.Emailaddress")
    insuredFax: Optional[Answer] = Answer(qid="insuredFax")
    riskAddressSameAsBusinessAddress: Optional[Answer] = Answer(qid="riskAddressSameAsBusinessAddress")
    insuredStreetAddress: Optional[Answer] = Answer(qid="insuredStreetAddress")
    insuredStreetAddress_Line2: Optional[Answer] = Answer(qid="insuredStreetAddress_Line2")
    insuredCity: Optional[Answer] = Answer(qid="insuredCity")
    insuredState: Optional[Answer] = Answer(qid="insuredState")
    insuredZip: Optional[Answer] = Answer(qid="insuredZip")
    client_industry_naics: Annotated[Optional[Answer], Field(alias="client.industry.naics")] = Answer(qid="client.industry.naics")
    Producer_ContactPerson_FullName_A: Optional[Answer] = Answer(qid="Producer_ContactPerson_FullName_A")
    Location_PhysicalAddress_LineOne_A: Optional[Answer] = Answer(qid="Location_PhysicalAddress_LineOne_A")
    Location_PhysicalAddress_LineTwo_A: Optional[Answer] = Answer(qid="Location_PhysicalAddress_LineTwo_A")
    agentCity: Optional[Answer] = Answer(qid="agentCity")
    agencyState: Optional[Answer] = Answer(qid="agencyState")
    agencyZipCode: Optional[Answer] = Answer(qid="agencyZipCode")
    agentEmail: Optional[Answer] = Answer(qid="agentEmail")
    agencyFax: Optional[Answer] = Answer(qid="agencyFax")
    NamedInsured_MailingAddress_LineOne_A: Optional[Answer] = Answer(qid="NamedInsured_MailingAddress_LineOne_A")
    NamedInsured_MailingAddress_CityName_A: Optional[Answer] = Answer(qid="NamedInsured_MailingAddress_CityName_A")
    NamedInsured_MailingAddress_StateOrProvinceCode_A: Optional[Answer] = Answer(qid="NamedInsured_MailingAddress_StateOrProvinceCode_A")
    CommercialStructure_PhysicalAddress_CountyName_A: Optional[Answer] = Answer(qid="CommercialStructure_PhysicalAddress_CountyName_A")
    NamedInsured_MailingAddress_PostalCode_A: Optional[Answer] = Answer(qid="NamedInsured_MailingAddress_PostalCode_A")
    quoteProposalEmail: Optional[Answer] = Answer(qid="quoteProposalEmail")
    InsuranceCompany: Optional[Answer] = Answer(qid="InsuranceCompany")
    policyNumber: Optional[Answer] = Answer(qid="policyNumber")
    coverageType: Optional[Answer] = Answer(qid="coverageType")
    GeneralAgency: Optional[Answer] = Answer(qid="GeneralAgency")
    policyRenewal: Optional[Answer] = Answer(qid="policyRenewal")
    PolicyInception: Optional[Answer] = Answer(qid="PolicyInception")
    effectiveDate: Optional[Answer] = Answer(qid="effectiveDate")
    policyTermMonths: Optional[Answer] = Answer(qid="policyTermMonths")
    expirationDate: Optional[Answer] = Answer(qid="expirationDate")
    PolicyPremium: Optional[Answer] = Answer(qid="PolicyPremium")
    minimumEarnedPercent: Optional[Answer] = Answer(qid="minimumEarnedPercent")
    Policy_ServiceFeeAmount_A: Optional[Answer] = Answer(qid="Policy_ServiceFeeAmount_A")
    Surplus_ServiceFeeAmount_A: Optional[Answer] = Answer(qid="Surplus_ServiceFeeAmount_A")
    shortRateTerms: Optional[Answer] = Answer(qid="shortRateTerms")
    pucFilings: Optional[Answer] = Answer(qid="pucFilings")
    analytics_userBrowserType: Optional[Answer] = Answer(qid="analytics_userBrowserType")
    analytics_userScreenWidth: Optional[Answer] = Answer(qid="analytics_userScreenWidth")


class Application(BaseModel):
    clientId: str
    intake: Intake
    effectiveDate: date


router = APIRouter()


@router.post("/")
async def get_quotes(application: Application):
    return application
