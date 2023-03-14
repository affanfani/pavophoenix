from typing import Optional, Annotated, Union
from datetime import datetime, date
from pydantic import BaseModel, Field
from . import model, address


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
    client_name: Annotated[Optional[Answer], Field(alias="client.name")] = Answer(
        qid="client.name"
    )
    client_DBA: Annotated[Optional[Answer], Field(alias="client.DBA")] = Answer(
        qid="client.DBA"
    )
    client_phoneNumber: Annotated[
        Optional[Answer], Field(alias="client.phoneNumber")
    ] = Answer(qid="client.phoneNumber")
    client_address1: Annotated[
        Optional[Answer], Field(alias="client.address1")
    ] = Answer(qid="client.address1")
    client_address2: Annotated[
        Optional[Answer], Field(alias="client.address2")
    ] = Answer(qid="client.address2")
    client_city: Annotated[Optional[Answer], Field(alias="client.city")] = Answer(
        qid="client.city"
    )
    client_state: Annotated[Optional[Answer], Field(alias="client.state")] = Answer(
        qid="client.state"
    )
    client_zipcode: Annotated[Optional[Answer], Field(alias="client.zipcode")] = Answer(
        qid="client.zipcode"
    )
    client_country: Annotated[Optional[Answer], Field(alias="client.country")] = Answer(
        qid="client.country"
    )
    client_website: Annotated[Optional[Answer], Field(alias="client.website")] = Answer(
        qid="client.website"
    )
    google_places_id: Annotated[
        Optional[Answer], Field(alias="google.places.id")
    ] = Answer(qid="google.places.id")
    Location_PhysicalAddress_Latitude_A: Optional[Answer] = Answer(
        qid="Location_PhysicalAddress_Latitude_A"
    )
    Location_PhysicalAddress_Longitude_A: Optional[Answer] = Answer(
        qid="Location_PhysicalAddress_Longitude_A"
    )
    NamedInsured_Emailaddress: Annotated[
        Optional[Answer], Field(alias="NamedInsured.Emailaddress")
    ] = Answer(qid="NamedInsured.Emailaddress")
    insuredFax: Optional[Answer] = Answer(qid="insuredFax")
    riskAddressSameAsBusinessAddress: Optional[Answer] = Answer(
        qid="riskAddressSameAsBusinessAddress"
    )
    insuredStreetAddress: Optional[Answer] = Answer(qid="insuredStreetAddress")
    insuredStreetAddress_Line2: Optional[Answer] = Answer(
        qid="insuredStreetAddress_Line2"
    )
    insuredCity: Optional[Answer] = Answer(qid="insuredCity")
    insuredState: Optional[Answer] = Answer(qid="insuredState")
    insuredZip: Optional[Answer] = Answer(qid="insuredZip")
    client_industry_naics: Annotated[
        Optional[Answer], Field(alias="client.industry.naics")
    ] = Answer(qid="client.industry.naics")
    agency_name: Annotated[Optional[Answer], Field(alias="agency.name")] = Answer(
        qid="agency.name"
    )
    Location_PhysicalAddress_LineOne_A: Optional[Answer] = Answer(
        qid="Location_PhysicalAddress_LineOne_A"
    )
    Location_PhysicalAddress_LineTwo_A: Optional[Answer] = Answer(
        qid="Location_PhysicalAddress_LineTwo_A"
    )
    agentCity: Optional[Answer] = Answer(qid="agentCity")
    agencyState: Optional[Answer] = Answer(qid="agencyState")
    agencyZipCode: Optional[Answer] = Answer(qid="agencyZipCode")
    Producer_ContactPerson_FullName_A: Optional[Answer] = Answer(
        qid="Producer_ContactPerson_FullName_A"
    )
    Producer_PhoneNumber_A: Optional[Answer] = Answer(qid="Producer_PhoneNumber_A")
    agencyFax: Optional[Answer] = Answer(qid="agencyFax")
    agentEmail: Optional[Answer] = Answer(qid="agentEmail")
    NamedInsured_MailingAddress_LineOne_A: Optional[Answer] = Answer(
        qid="NamedInsured_MailingAddress_LineOne_A"
    )
    NamedInsured_MailingAddress_CityName_A: Optional[Answer] = Answer(
        qid="NamedInsured_MailingAddress_CityName_A"
    )
    NamedInsured_MailingAddress_StateOrProvinceCode_A: Optional[Answer] = Answer(
        qid="NamedInsured_MailingAddress_StateOrProvinceCode_A"
    )
    CommercialStructure_PhysicalAddress_CountyName_A: Optional[Answer] = Answer(
        qid="CommercialStructure_PhysicalAddress_CountyName_A"
    )
    NamedInsured_MailingAddress_PostalCode_A: Optional[Answer] = Answer(
        qid="NamedInsured_MailingAddress_PostalCode_A"
    )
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
    Policy_ServiceFeeAmount_A: Optional[Answer] = Answer(
        qid="Policy_ServiceFeeAmount_A"
    )
    Surplus_ServiceFeeAmount_A: Optional[Answer] = Answer(
        qid="Surplus_ServiceFeeAmount_A"
    )
    shortRateTerms: Optional[Answer] = Answer(qid="shortRateTerms")
    pucFilings: Optional[Answer] = Answer(qid="pucFilings")
    analytics_userBrowserType: Optional[Answer] = Answer(
        qid="analytics_userBrowserType"
    )
    analytics_userScreenWidth: Optional[Answer] = Answer(
        qid="analytics_userScreenWidth"
    )


class DaisApplication(BaseModel):
    clientId: str
    intake: Intake
    effectiveDate: date

    def application(self) -> model.Application:
        insuredBusinessAddress = address.Address(
            address1=self.intake.client_address1.answer,
            address2=self.intake.client_address2.answer,
            city=self.intake.client_city.answer,
            state=address.GeoState(self.intake.client_state.answer),
            zip=self.intake.client_zipcode.answer,
        )
        if self.intake.riskAddressSameAsBusinessAddress.answer == "YES":
            insuredAddresses = model.InsuredAddresses(
                business=insuredBusinessAddress,
                riskMatchesBusinessAddress=True,
            )
        else:
            insuredRiskAddress = address.Address(
                address1=self.intake.insuredStreetAddress.answer,
                address2=self.intake.insuredStreetAddress_Line2.answer,
                city=self.intake.insuredCity.answer,
                state=address.GeoState(self.intake.insuredState.answer),
                zip=self.intake.insuredZip.answer,
            )
            insuredAddresses = model.InsuredAddresses(
                business=insuredBusinessAddress,
                riskMatchesBusinessAddress=False,
                risk=insuredRiskAddress,
            )
        daisInsured = model.Insured(
            name=self.intake.client_name.answer,
            dba=self.intake.client_DBA.answer,
            addresses=insuredAddresses,
            phone=format_phone(self.intake.client_phoneNumber.answer),
            fax=format_phone(self.intake.insuredFax.answer),
            email=self.intake.NamedInsured_Emailaddress.answer,
            # TODO: when refactoring, consider how to add SearchCode
        )
        agencyAddress = address.Address(
            address1=self.intake.Location_PhysicalAddress_LineOne_A.answer,
            address2=self.intake.Location_PhysicalAddress_LineTwo_A.answer,
            city=self.intake.agentCity.answer,
            state=address.GeoState(self.intake.agencyState.answer),
            zip=self.intake.agencyZipCode.answer,
        )
        daisAgency = model.Agency(
            name=self.intake.agency_name.answer,
            addresses=model.EntityAddresses(business=agencyAddress),
            contact=model.RequiredContact(
                name=self.intake.Producer_ContactPerson_FullName_A.answer,
                phone=format_phone(self.intake.Producer_PhoneNumber_A.answer),
                fax=format_phone(self.intake.agencyFax.answer),
                email=self.intake.agentEmail.answer,
            )
            # TODO: when refactoring, consider how to add SearchCode
        )
        policyLevelFees = [
            model.PolicyLevelFee(
                type=model.PolicyLevelFeeType.POLICY_FEE,
                amount=self.intake.Policy_ServiceFeeAmount_A.answer,
            ),
            model.PolicyLevelFee(
                type=model.PolicyLevelFeeType.TAX_STAMP_FEE,
                amount=self.intake.Surplus_ServiceFeeAmount_A.answer,
            ),
        ]
        daisPolicy = model.Policy(
            insurerSameAsApplication=True,
            gaSameAsApplication=True,
            policyNumber=self.intake.policyNumber.answer,
            coverageType=self.intake.coverageType.answer,
            inceptionDate=get_date(self.intake.PolicyInception.answer),
            effectiveDate=get_date(self.intake.effectiveDate.answer),
            expirationDate=get_date(self.intake.expirationDate.answer),
            policyTermMonths=int(self.intake.policyTermMonths.answer),
            premium=self.intake.PolicyPremium.answer,
            minimumEarnedPercent=self.intake.minimumEarnedPercent.answer,
            fees=policyLevelFees,
            hasShortRateTerms=self.intake.shortRateTerms.answer == "YES",
            pucFilings=self.intake.pucFilings.answer == "YES",
        )
        application = model.Application(
            insured=daisInsured,
            type="Commercial",  # TODO: question: request this from Dais?
            isRenewal=self.intake.policyRenewal.answer == "YES",
            agency=daisAgency,
            insurer=insurer_helper(self.intake.InsuranceCompany.answer),
            generalAgency=ga_helper(self.intake.GeneralAgency.answer),
            policies=[daisPolicy],
            applicationDate=self.effectiveDate,
        )
        return application


def insurer_helper(insurer: str) -> Optional[model.Entity]:
    # first 3 are taken from Capital list
    # last is from Stetson sample request
    if insurer == "The Hartford":
        return model.Entity(
            name="HARTFORD INS CO (CT)",
            addresses=model.EntityAddresses(
                business=address.Address(
                    address1="PO Box 660916",
                    city="Dallas",
                    state=address.GeoState("TX"),
                    zip="75266",
                )
            ),
        )
    elif insurer == "Chubb":
        return model.Entity(
            name="Chubb",
            addresses=model.EntityAddresses(
                business=address.Address(
                    address1="PO Box 3556",
                    city="Orlando",
                    state=address.GeoState("FL"),
                    zip="32882",
                )
            ),
        )
    elif insurer == "Markel":
        return model.Entity(
            name="Markel Insurance Company",
            addresses=model.EntityAddresses(
                business=address.Address(
                    address1="7500 Dallas Parkway, Suite 400",
                    city="Plano",
                    state=address.GeoState("TX"),
                    zip="75024",
                )
            ),
        )
    elif insurer == "Evergreen":
        return model.Entity(
            name="Evergreen National Indemnity Company",
            addresses=model.EntityAddresses(
                business=address.Address(
                    address1="6140 Parkland Blvd",
                    address2="Suite 321",
                    city="Mayfield Heights",
                    state=address.GeoState("OH"),
                    zip="44124",
                )
            ),
            contact=model.Contact(
                phone="440-229-3420",
                fax="440-229-3421",
                email="info@evergreenbonds.com",
            ),
        )
    else:
        return


def ga_helper(generalAgency: str) -> Optional[model.Entity]:
    # first 2 are taken from Capital list
    # last is from Stetson sample request
    if generalAgency == "Amwins":
        return model.Entity(
            name="Amwins Insurance Brokerage, LLC",
            addresses=model.EntityAddresses(
                business=address.Address(
                    address1="725 S FIGUEROA STREET 19th floor",
                    city="LOS ANGELES",
                    state=address.GeoState("CA"),
                    zip="90017",
                )
            ),
        )
    elif generalAgency == "AON":
        return model.Entity(
            name="AON Affinity",
            addresses=model.EntityAddresses(
                business=address.Address(
                    address1="PO BOX 9633",
                    address2="300 JERICHO QUADRANGLE",
                    city="Garden City",
                    state=address.GeoState("NY"),
                    zip="11530-4829",
                )
            ),
        )
    elif generalAgency == "5-Star Specialty":
        return model.Entity(
            name="5 Star Specialty Programs (Belle Harbor NY)/CRC Crump",
            addresses=model.EntityAddresses(
                business=address.Address(
                    address1="709 S. Harbor City Boulevard",
                    address2="Ste 400",
                    city="Melbourne",
                    state=address.GeoState("FL"),
                    zip="32901",
                )
            ),
            contact=model.Contact(
                phone="718-634-2279",
                fax="321-757-6147",
                email="Alek.Turko@5StarSP.com",
            ),
        )
    else:
        return


def get_date(timestamp: Union[str, None]) -> str:
    if timestamp is None:
        return None
    obj = datetime.strptime(timestamp, "%Y-%m-%dT%H:%M:%S%z")
    return str(obj.date())


def format_phone(phone: Union[str, None]) -> str:
    # TODO: consider: what should our canonical phone format be?
    # TODO: once decided, add it to data model validation
    # TODO: in fact consider making any translation *into* that format part of the validation
    if phone is None:
        return None
    return f"{phone[0:3]}-{phone[3:6]}-{phone[6:10]}"
