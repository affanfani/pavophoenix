import time

from sqlalchemy.orm import aliased, contains_eager
from sqlalchemy import or_, and_

from sqlalchemy.orm import Session

from app.models.application.application import Application

from app.services.insured import InsuredService
from app.services.policy import PolicyService
from app.services.quote import QuoteService
from app.services.finance_application import FinanceApplicationService

from app.schemas.application import ApplicationRequestDTO, ApplicationResponseDTO

from app.utils.strings import generate_uid

class ApplicationService:
    
    def __init__(self, db: Session, application: ApplicationRequestDTO = None):
        self.db = db
        self.application = application

    async def create(self) -> ApplicationResponseDTO:
        print("--------------------------------------------------")
        print(f"Start time - Create Application: {time.time()}")
        
        print("--------------------------------------------------")
        print(f"Create Insured")
        # Create Insured
        insured_service = InsuredService(self.db, self.application.insured)
        insured = insured_service.create()
        insured_uid = insured.insured_uid
        print("--------------------------------------------------")
        print(f"Insured UID: {insured_uid}")

        # Create Application
        application_uid = generate_uid("app")
        print("--------------------------------------------------")
        print(f"Application UID: {application_uid}")

        application_attributes = {
            "application_uid": application_uid,
            "application_type": self.application.type,
            "partner_uid": self.application.partner_uid,
            "agency_uid": self.application.agency_uid,
            "insured_uid": insured_uid,
            "abandoned": False,
            "broker_signature_email": self.application.broker_signature_email,
        }
        

        if self.application.insured_signature_email is None:
            application_attributes["insured_signature_email"] = self.application.insured.contact.email
        else:
            application_attributes["insured_signature_email"] = self.application.insured_signature_email

        #print("--------------------------------------------------")
        #print(f"Application Attributes: {application_attributes}")
        #print("--------------------------------------------------")
        
        print("--------------------------------------------------")
        print("Create Application")

        application = Application(**application_attributes)
        self.db.add(application)

        #print("Application Created")
        #print("--------------------------------------------------")
        

        print("--------------------------------------------------")
        print("Create Policies")
        new_policies = []
        # Create Policies
        for policy in self.application.policies:
            policy_service = PolicyService(self.db, policy)
            new_policy = policy_service.create(application_uid)
            new_policies.append(new_policy.dict())

        #print("Policies Created")
        #print("--------------------------------------------------")
        
        self.db.commit()

        #print("Commit Complete")
        #print("--------------------------------------------------")

        # Create Finance Application Object
        fa_service = FinanceApplicationService(self.db, application_uid)
        finance_application = fa_service.create()
        #print("--------------------------------------------------")
        #print(f"Finance Application Object: {finance_application}")

        
        print("--------------------------------------------------")
        print("Create Quotes")
        # Create Quotes
        quote_service = QuoteService(self.db, finance_application)
        quotes = await quote_service.create_quotes()

        #print("--------------------------------------------------")
        #print(f"Quotes: {quotes}")

        print("--------------------------------------------------")
        print(f"End time - Create Application: {time.time()}")
        
        return ApplicationResponseDTO(
            uid=application_uid,
            type=self.application.type,
            partner_uid=self.application.partner_uid,
            agency_uid=self.application.agency_uid,
            insured=self.application.insured,
            policies=new_policies,
            quotes=quotes,
            broker_signature_email=self.application.broker_signature_email,
            insured_signature_email=self.application.insured_signature_email
        ).dict()