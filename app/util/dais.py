from typing import Optional, Annotated, Union
from datetime import datetime, date
from pydantic import BaseModel, Field
from psycopg.rows import dict_row
from . import models, address, db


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

    def application(self) -> models.NewApplication:
        insuredBusinessAddress = address.Address(
            address1=self.intake.client_address1.answer,
            address2=self.intake.client_address2.answer,
            city=self.intake.client_city.answer,
            state=address.GeoState(self.intake.client_state.answer),
            zip=self.intake.client_zipcode.answer,
        )
        if self.intake.riskAddressSameAsBusinessAddress.answer == "YES":
            insuredAddresses = address.InsuredAddresses(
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
            insuredAddresses = address.InsuredAddresses(
                business=insuredBusinessAddress,
                riskMatchesBusinessAddress=False,
                risk=insuredRiskAddress,
            )
        daisInsured = models.Insured(
            name=self.intake.client_name.answer,
            dba=self.intake.client_DBA.answer,
            addresses=insuredAddresses,
            contact=models.ReachableContact(
                # TODO added a dumb name and email just to get it to work for the moment
                # my previous Dais model didn't include these
                name="Harry Potter",
                phone=format_phone(self.intake.client_phoneNumber.answer),
                fax=format_phone(self.intake.insuredFax.answer),
                email=(
                    self.intake.NamedInsured_Emailaddress.answer or "harry@hogwarts.edu"
                ),
            ),
        )
        agencyAddress = address.Address(
            address1=self.intake.Location_PhysicalAddress_LineOne_A.answer,
            address2=self.intake.Location_PhysicalAddress_LineTwo_A.answer,
            city=self.intake.agentCity.answer,
            state=address.GeoState(self.intake.agencyState.answer),
            zip=self.intake.agencyZipCode.answer,
        )
        daisAgency = agency_helper()
        # models.NewAgency(
        #     name=self.intake.agency_name.answer,
        #     addresses=models.EntityAddresses(business=agencyAddress),
        #     contact=models.ReachableContact(
        #         name=self.intake.Producer_ContactPerson_FullName_A.answer,
        #         phone=format_phone(self.intake.Producer_PhoneNumber_A.answer),
        #         fax=format_phone(self.intake.agencyFax.answer),
        #         email=self.intake.agentEmail.answer,
        #     )
        # )
        policyLevelFees = [
            models.PolicyLevelFee(
                type=models.PolicyLevelFeeType.POLICY_FEE,
                amount=self.intake.Policy_ServiceFeeAmount_A.answer,
            ),
            models.PolicyLevelFee(
                type=models.PolicyLevelFeeType.TAX_STAMP_FEE,
                amount=self.intake.Surplus_ServiceFeeAmount_A.answer,
            ),
        ]
        daisPolicy = models.NewPolicy(
            carrierSameAsApplication=True,
            intermediariesSameAsApplication=True,
            policyNumber=self.intake.policyNumber.answer,
            lob=self.intake.coverageType.answer,
            inceptionDate=get_date(self.intake.PolicyInception.answer),
            expirationDate=get_date(self.intake.expirationDate.answer),
            policyTermMonths=int(self.intake.policyTermMonths.answer),
            premium=self.intake.PolicyPremium.answer,
            minimumEarnedPercent=self.intake.minimumEarnedPercent.answer,
            fees=policyLevelFees,
            hasShortRateTerms=self.intake.shortRateTerms.answer == "YES",
            hasFilings=self.intake.pucFilings.answer == "YES",
        )
        application = models.NewApplication(
            insured=daisInsured,
            type="Commercial",  # TODO question: request this from Dais?
            agency=daisAgency,
            carrier=carrier_helper(),
            intermediaries=[intermediary_helper()],
            policies=[daisPolicy],
            applicationDate=self.effectiveDate,
        )
        return application


def agency_helper() -> models.KnownAgency:
    # TODO for now literally just take the one agency that's in the DB
    with db.pool.connection() as conn:
        with conn.cursor(row_factory=dict_row) as cur:
            agency = cur.execute("select * from reference.agency;").fetchone()
    return models.KnownAgency(uid=agency["agency_uid"])


def carrier_helper() -> models.KnownCarrier:
    # TODO for now literally just take the one carrier that's in the DB
    with db.pool.connection() as conn:
        with conn.cursor(row_factory=dict_row) as cur:
            carrier = cur.execute("select * from reference.carrier;").fetchone()
    return models.KnownCarrier(uid=carrier["carrier_uid"])


def intermediary_helper() -> models.KnownIntermediary:
    # TODO for now literally just take the one intermediary that's in the DB
    with db.pool.connection() as conn:
        with conn.cursor(row_factory=dict_row) as cur:
            intermediary = cur.execute(
                "select * from reference.intermediary;"
            ).fetchone()
    return models.KnownIntermediary(uid=intermediary["intermediary_uid"])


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
