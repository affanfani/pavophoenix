import time
import pytz
import locale

from datetime import datetime
from sqlalchemy.orm import aliased, contains_eager, joinedload, subqueryload
from sqlalchemy import func, or_, and_

from sqlalchemy.orm import Session

from app.models.application.application import Application
from app.models.application.application_status import ApplicationStatus
from app.models.application.policy import Policy
from app.models.application.quote import Quote
from app.models.contact import Contact
from app.models.insured import Insured

from app.services.insured import InsuredService
from app.services.policy import PolicyService
from app.services.quote import QuoteService
from app.services.finance_application import FinanceApplicationService

from app.schemas.application import ApplicationRequestDTO, ApplicationResponseDTO, ApplicationListResponseDTO

from app.templates.send_quotes import body_data, finance_option_card

from app.utils.strings import generate_uid
from app.utils.exceptions import NotFoundException
from app.utils.email import EmailQueue

class ApplicationService:
    
    def __init__(self, db: Session, application: ApplicationRequestDTO = None):
        self.db = db
        self.application = application

    async def get(self, application_uid: str) -> ApplicationResponseDTO:
        application = self.db.query(Application).filter(Application.application_uid == application_uid).first()
        if application is None:
            raise NotFoundException("Application not found")

        return self.convert_to_dto(application).dict()
    
    async def create(self) -> ApplicationResponseDTO:
        # Create Insured
        insured_service = InsuredService(self.db, self.application.insured)
        insured = insured_service.create()
        insured_uid = insured.insured_uid
        
        # Create Application
        application_uid = generate_uid("app")
        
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

        application = Application(**application_attributes)
        self.db.add(application)

        # Create Application Status
        application_status = ApplicationStatus(
            application_uid=application_uid,
            status="created"
        )
        self.db.add(application_status)
        self.db.commit()

        new_policies = []
        # Create Policies
        for policy in self.application.policies:
            policy_service = PolicyService(self.db, policy)
            new_policy = policy_service.create(application_uid)
            new_policies.append(new_policy.dict())

        self.db.commit()

        # Create Finance Application Object
        fa_service = FinanceApplicationService(self.db, application_uid)
        finance_application = fa_service.create()
        
        # Create Quotes
        quote_service = QuoteService(self.db, finance_application)
        quotes = await quote_service.create_quotes()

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

    async def update(self) -> ApplicationResponseDTO:
        start_time = time.time()
        start_time_with_ms = datetime.fromtimestamp(start_time, pytz.utc)
        start_time_without_ms = start_time_with_ms.replace(microsecond=0)
        
        application = self.db.query(Application).filter(Application.application_uid == self.application.uid).first()
        
        # Update Insured
        insured_service = InsuredService(self.db, self.application.insured)
        insured = insured_service.update(application.insured_uid)
        insured_uid = insured.insured_uid

        # Update the attributes of the existing application object
        application.application_type = self.application.type
        application.partner_uid = self.application.partner_uid
        application.agency_uid = self.application.agency_uid
        application.insured_uid = insured_uid
        application.broker_signature_email = self.application.broker_signature_email
        application.updated_at = datetime.now(pytz.utc)

        if self.application.insured_signature_email is None:
            application.insured_signature_email = self.application.insured.contact.email
        else:
            application.insured_signature_email = self.application.insured_signature_email

        # Create Application Status
        application_status = ApplicationStatus(
            application_uid=self.application.uid,
            status="updated"
        )
        self.db.add(application_status)
        self.db.commit()

        new_policies = []
        # Create Policies
        for policy in self.application.policies:
            policy_service = PolicyService(self.db, policy)
            new_policy = policy_service.create(self.application.uid)
            new_policies.append(new_policy.dict())

        # set deleted_at to current datetime for policies with created_at < start_time
        self.db.query(Policy).filter(
            Policy.application_uid == self.application.uid,
            Policy.created_at < start_time_without_ms
        ).update({"deleted_at": datetime.now(pytz.utc)})

        self.db.commit()

        # Create Finance Application Object
        fa_service = FinanceApplicationService(self.db, self.application.uid)
        finance_application = fa_service.create()
        
        # Create Quotes
        quote_service = QuoteService(self.db, finance_application)
        quotes = await quote_service.create_quotes()

        # set deleted_at to current datetime for quotes with created_at < start_time
        self.db.query(Quote).filter(
            Quote.application_uid == self.application.uid,
            Quote.created_at < start_time_without_ms
        ).update({"deleted_at": datetime.now(pytz.utc)})

        return ApplicationResponseDTO(
            uid=self.application.uid,
            type=self.application.type,
            partner_uid=self.application.partner_uid,
            agency_uid=self.application.agency_uid,
            insured=self.application.insured,
            policies=new_policies,
            quotes=quotes,
            broker_signature_email=self.application.broker_signature_email,
            insured_signature_email=self.application.insured_signature_email
        ).dict()
    
    async def update_status(self, application_uid: str, status: str):
        application_status = ApplicationStatus(
            application_uid=application_uid,
            status=status
        )
        self.db.add(application_status)
        self.db.commit()
    
    async def list(self, agency_uid) -> ApplicationListResponseDTO:
        
        applications = (
            self.db.query(Application)
            .filter(Application.agency_uid == agency_uid)
            .options(
                joinedload(Application.insured),
                subqueryload(Application.policies),
                subqueryload(Application.quotes)
            )
            .all()
        )

        applications_list = []
        for application in applications:
            insured_service = InsuredService(self.db)
            insured_dto = insured_service.to_dto(application.insured)

            policy_service = PolicyService(self.db)
            policies_dto = policy_service.to_dto(application.policies)

            quote_service = QuoteService(self.db)
            quotes_dto = quote_service.to_dto(application.quotes)

            application_dto = ApplicationResponseDTO(
                uid=application.application_uid,
                type=application.application_type,
                partner_uid=application.partner_uid,
                agency_uid=application.agency_uid,
                insured=insured_dto,
                policies=policies_dto,
                quotes=quotes_dto,
                broker_signature_email=application.broker_signature_email,
                insured_signature_email=application.insured_signature_email
            )
            
            applications_list.append(application_dto)

        return applications_list
    
    async def send_quotes(self, application_uid: str):
        quotes = (self.db.query(Quote)
            .filter(Quote.application_uid == application_uid)
            .options(
                joinedload(Quote.provider)
            )
            .all()
        )
        if quotes is None:
            raise NotFoundException("Quotes not found")
        
        try:
            locale.setlocale(locale.LC_ALL, 'en_US.UTF-8')
        except locale.Error:
            locale.setlocale(locale.LC_ALL, 'en_US')
        
        finance_options_content = ""
        for quote in quotes:
            due_at_signing = locale.currency(quote.due_at_signing, grouping=True)
            payment_amount = locale.currency(quote.payment_amount, grouping=True)
            card_data = finance_option_card.format(
                provider_image="https://prod-pavo-email-assets-bucket.s3.amazonaws.com/"+quote.provider.short_name+".png",
                provider_name=quote.provider.name,
                due_at_signing=due_at_signing,
                payment_amount=payment_amount,
                number_of_payments=quote.number_of_payments,
            )
            finance_options_content += card_data

        application = (self.db.query(Application)
            .join(Insured, Application.insured_uid == Insured.insured_uid)
            .join(Contact, Insured.contact_uid == Contact.contact_uid)
            .filter(Application.application_uid == application_uid)
            .options(
                joinedload(Application.insured).joinedload(Insured.contact)
            )
            .first()               
        )

        email_content = body_data.format(email_content=finance_options_content)
        email_queue = EmailQueue()
        email_queue.send_message(application.insured.contact.email, "Your premium finance options", email_content)
    
    
    def convert_to_dto(self, application: Application) -> ApplicationResponseDTO:
        insured_service = InsuredService(self.db)
        insured = insured_service.get(application.insured_uid)
        if insured is None:
            raise NotFoundException("Application not found")
        insuredDTO = insured_service.to_dto(insured)

        policy_service = PolicyService(self.db)
        policies = policy_service.get_policies_by_application_uid(application.application_uid)
        if policies is None:
            raise NotFoundException("Application not found")
        policiesDTO = policy_service.to_dto(policies)

        quote_service = QuoteService(self.db)
        quotes = quote_service.get_quotes_by_application_uid(application.application_uid)
        if quotes is None:
            raise NotFoundException("Application not found")
        quotesDTO = quote_service.to_dto(quotes)
        
        return ApplicationResponseDTO(
            uid=application.application_uid,
            type=application.application_type,
            partner_uid=application.partner_uid,
            agency_uid=application.agency_uid,
            insured=insuredDTO,
            policies=policiesDTO,
            quotes=quotesDTO,
            broker_signature_email=application.broker_signature_email,
            insured_signature_email=application.insured_signature_email
        )