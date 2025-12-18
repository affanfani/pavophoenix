import time
import pytz
import locale

from datetime import datetime
from sqlalchemy.orm import aliased, contains_eager, joinedload, subqueryload
from sqlalchemy import func, or_, and_

from sqlalchemy.orm import Session

from app.models.application.application import Application
from app.models.application.application_status import ApplicationStatus
from app.models.application.endorsement import Endorsement
from app.models.application.endorsement_policy import EndorsementPolicy
from app.models.application.endorsement_policy_fee import EndorsementPolicyFee
from app.models.application.fee_type import FEE_TYPE_MAP
from app.models.application.policy import Policy
from app.models.application.quote import Quote
from app.core.log import logger

from app.models.contact import Contact
from app.models.insured import Insured

from app.models.provider.provider import Provider
from app.schemas.fee import PolicyFeesDTO
from app.schemas.finance_application import FeeDTO
from app.services.insured import InsuredService
from app.services.policy import PolicyService
from app.services.quote import QuoteService
from app.services.finance_application import FinanceApplicationService

from app.schemas.application import ApplicationRequestDTO, EndorsementDTO, EndorsementRequestDTO, ApplicationResponseDTO, ApplicationListResponseDTO, EndorsementResponseDTO
from app.schemas.policy import PolicyDTO, PolicyEndorsementDTO
from app.schemas.fee import Fee as FeeDTO

from app.templates.send_quotes import body_data, finance_option_card

from app.utils.constants import Constants
from app.utils.strings import generate_uid
from app.utils.exceptions import InternalException, NotFoundException
from app.utils.email import EmailQueue

class EndorsementService:
    
    def __init__(self, db: Session, endorsement: EndorsementRequestDTO = None):
        self.db = db
        self.endorsement = endorsement

    def get_endorsements(self, application_id: str):
        print("Getting endorsements")
        endorsements = (
            self.db.query(Endorsement)
            .filter(
                Endorsement.application_id == application_id,
                Endorsement.deleted_at.is_(None)
            )
            .options(
                joinedload(Endorsement.endorsement_policies).joinedload(EndorsementPolicy.policy),  # Load Policy for each EndorsementPolicy
                joinedload(Endorsement.endorsement_policies).joinedload(EndorsementPolicy.endorsement_policy_fees).joinedload(EndorsementPolicyFee.fee),  # Load Fees through EndorsementPolicyFees
                joinedload(Endorsement.quotes)
            )
            .all()
        )

        if endorsements is None:
            return None
        
        endorsements_list = []

        quote_service = QuoteService(self.db)

        print("Endorsements", endorsements)
        for endorsement in endorsements:
            endorsement_dto = self.convert_to_dto(endorsement.endorsement_policies).dict()
            endorsement_dto["uid"] = endorsement.endorsement_uid
            endorsement_dto["is_cancellation"] = endorsement.is_cancellation
            quotes_list = []
            print("Quotes", endorsement.quotes)
            for quote in quote_service.to_dto(endorsement.quotes):
                quote_dict = quote.dict()
                quote_dict["pfa"] = quote_dict["agreements"]["unsigned"]["url"]
                quote_dict["status"] = quote_dict["status"]
                quotes_list.append(quote_dict)

            print("Quotes List", quotes_list)
            
            endorsement_dto["quotes"] = quotes_list
            endorsements_list.append(endorsement_dto)

        print("Endorsements List", endorsements_list)
        return endorsements_list
    
    async def create(self, application_uid: str) -> ApplicationResponseDTO:

        logger.info("Createing new endorsement", extra={"application_uid": application_uid})
        
        application = (
            self.db.query(Application)
            .filter(Application.application_uid == application_uid, Application.deleted_at.is_(None))
            .order_by(Application.version_id.desc())
            .first()    
        )

        if application is None:
            logger.warning("Application not found for create new endorsments", extra={"application_uid": application_uid})
            raise NotFoundException("Application not found")
        
        application_status = (
            self.db.query(ApplicationStatus)
            .filter(
                ApplicationStatus.application_id == application.id,
            )
            .order_by(ApplicationStatus.created_at.desc())
            .first()
        )

        logger.info("Application status fetched for create new endorsment", extra={"application_id": application.id, "status": application_status.status})

        if application_status.status not in ["activated", "latePayment", "intentToCancel"]:
            logger.warning("Endorsement cannot be created for this application", extra={"application_id": application.id, "status": application_status.status})
            raise InternalException("Endorsement cannot be created for this application")

        new_endorsement = await self.add_endorsement(application.id)

        return EndorsementResponseDTO(
            uid=new_endorsement["uid"],
            agency_uid=self.endorsement.agency_uid,
            is_cancellation=self.endorsement.is_cancellation,
            policies=self.endorsement.policies,
            quotes=[new_endorsement.get("quote").dict()]
        ).dict()
    
    async def add_endorsement(self, application_id):

        accepted_quote = self.db.query(Quote).filter(
            Quote.application_id == application_id,
            Quote.status == "accepted",
            Quote.deleted_at.is_(None),
            Quote.endorsement_uid.is_(None)
        ).first()
        

        logger.info(
            "Accepted quote fetched for create new endorsment", 
            extra={"application_id": application_id, "quote_id": accepted_quote}
        )
        # Create Endorsement
        endorsement_uid = generate_uid("end")
        endorsement_attributes = {
            "endorsement_uid": endorsement_uid,
            "application_id": application_id,
            "is_cancellation": self.endorsement.is_cancellation,
        }

        endorsement = Endorsement(**endorsement_attributes)
        self.db.add(endorsement)
        self.db.flush()

        end_policies = []
        # Create Policies
        for policy in self.endorsement.policies:
            policy_service = PolicyService(self.db, endorsement_policy=policy)
            new_endorsement_policy = policy_service.create_endorsement(application_id, endorsement_uid)
            end_policies.append(new_endorsement_policy.dict())

            fa_service = FinanceApplicationService(self.db, application_id)
            finance_application = fa_service.create()

            provider = self.db.query(Provider).filter(Provider.provider_uid == accepted_quote.provider_uid).first()
            
            quote_service = QuoteService(self.db, finance_application=finance_application, endorsement_uid=endorsement_uid)
            
        quote = await quote_service.create_quote(provider)

        logger.info("New quote created for endorsement", extra={"endorsement_uid": endorsement_uid, "quote": quote})

        self.db.commit()

        return {
            "uid": endorsement_uid,
            "policies": end_policies,
            "quote": quote
        }

    async def update(self, application_uid: str, endorsement_uid: str):
    
        application = (
            self.db.query(Application)
            .filter(Application.application_uid == application_uid, Application.deleted_at.is_(None))
            .order_by(Application.id.desc())
            .first()
        )

        logger.info(
            "Updating endorsments", 
            extra={
                "application": application, 
                "application_id": application.id, 
                "endorsement_uid": endorsement_uid
                }
            )

        if application is None:
            raise NotFoundException("Application not found")

        # Find the endorsement
        existing_endorsement = (
            self.db.query(Endorsement)
            .filter(
                Endorsement.endorsement_uid == endorsement_uid,
                Endorsement.application_id == application.id
            )
            .first()
        )
        if existing_endorsement is None:
            raise NotFoundException("Endorsement not found")

        # Update endorsement attributes
        existing_endorsement.is_cancellation = self.endorsement.is_cancellation
        self.db.commit()
        self.db.refresh(existing_endorsement)

        # Get all previous policy IDs
        policy_service = PolicyService(self.db)
        policies_id = policy_service.get_endorsement_policy_ids(endorsement_uid)

        end_policies = []
        # (update existing ones, delete extras, add new ones)
        for idx, policy in enumerate(self.endorsement.policies):
            policy_service = PolicyService(self.db, endorsement_policy=policy)

            if idx < len(policies_id):  
                # Update existing policy
                updated_policy = policy_service.update_endorsement(endorsement_uid, policies_id[idx])
                end_policies.append(updated_policy.dict())
            else:
                # Create new policy since no existing one is left
                new_policy = policy_service.create_endorsement(application.id, endorsement_uid)
                end_policies.append(new_policy.dict())

        # If there are extra old policies, delete them
        if len(policies_id) > len(self.endorsement.policies):
            for idx in range(len(self.endorsement.policies), len(policies_id)):
                policy_service.delete_endorsement(endorsement_uid, policies_id[idx])

        # Recreate finance application
        fa_service = FinanceApplicationService(self.db, application.id)
        finance_application = fa_service.create()

        existing_quote = (
            self.db.query(Quote)
            .filter(
                Quote.endorsement_uid == endorsement_uid,
                Quote.deleted_at.is_(None)
            )
            .first()
        )
        if existing_quote:
            self.db.delete(existing_quote)
            self.db.commit()

        # re-generate new quote
        accepted_quote = self.db.query(Quote).filter(
            Quote.application_id == application.id,
            Quote.status == "accepted",
            Quote.deleted_at.is_(None)
        ).first()

        if not accepted_quote:
            raise InternalException("No accepted quote found for this application")

        provider = self.db.query(Provider).filter(
            Provider.provider_uid == accepted_quote.provider_uid
        ).first()

        quote_service = QuoteService(self.db, finance_application=finance_application, endorsement_uid=endorsement_uid)
        new_quote = await quote_service.create_quote(provider)

        # Return updated DTO
        return EndorsementResponseDTO(
            uid=existing_endorsement.endorsement_uid,
            agency_uid=self.endorsement.agency_uid,
            is_cancellation=existing_endorsement.is_cancellation,
            policies=end_policies,
            quote=new_quote
        ).dict()

        
    def convert_to_dto(self, endorsement_policies) -> EndorsementDTO:
        endorsement_policies_dto = []

        for end_policy in endorsement_policies:
            fees_dict = {"tax_stamp_fee": 0.00, "policy_fee": 0.00, "broker_fee": 0.00}
            for policy_fee in end_policy.endorsement_policy_fees:
                fee = policy_fee.fee
                fee_type_key = FEE_TYPE_MAP.get(fee.fee_type_id)
                if fee_type_key:
                    fees_dict[fee_type_key] = fee.amount
            
            policy_endorsement = {
                "line_of_business_uid": end_policy.policy.line_of_business_uid,
                "effective_date": end_policy.effective_date.strftime("%Y-%m-%d") if end_policy.effective_date else None,
                "premium": end_policy.premium,
                "description": end_policy.description,
                "fees": PolicyFeesDTO(
                    tax_stamp_fee=FeeDTO(amount=fees_dict["tax_stamp_fee"]),
                    policy_fee=FeeDTO(amount=fees_dict["policy_fee"]),
                    broker_fee=FeeDTO(amount=fees_dict["broker_fee"])
                ),
            }
            
            policy_endorsement_policy = PolicyEndorsementDTO(**policy_endorsement)
            endorsement_policies_dto.append(policy_endorsement_policy)

        return EndorsementDTO(
            policies=endorsement_policies_dto
        )