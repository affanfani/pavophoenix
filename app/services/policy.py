from app.db.database import session_scope

from sqlalchemy.orm import Session

from app.models.application.policy import Policy
from app.models.application.policy_fee import PolicyFee
from app.models.application.policy_intermediary import PolicyIntermediary
from app.schemas.policy import PolicyDTO

from app.utils.constants import Constants
from app.utils.strings import generate_uid, generate_client_secret, hash_string
from app.utils.exceptions import InternalException, ExistsException

class PolicyService:
    
    def __init__(self, db: Session, policy: PolicyDTO = None):
        # Initialize the service with database session
        self.policy = policy
        self.db = db

    def get_policies_by_application_uid(self, application_uid: str) -> list:
        policies = self.db.query(Policy).filter(Policy.application_uid == application_uid, Policy.deleted_at == None).all()
        
        return policies
    
    def create(self, application_uid = 0) -> Policy:
        
        policy_uid = generate_uid("pol")
        
        policy_parameters = {
            "policy_uid": policy_uid,
            "application_uid": application_uid,
            "is_endorsement": self.policy.is_endorsement if self.policy.is_endorsement else False,
            "is_cancellation": self.policy.is_cancellation if self.policy.is_cancellation else False,
            "carrier_uid": self.policy.carrier_uid,
            "policy_number": self.policy.policy_number,
            "line_of_business_uid": self.policy.line_of_business_uid,
            "effective_date": self.policy.effective_date,
            "expiration_date": self.policy.expiration_date,
            "policy_term": self.policy.policy_term,
            "policy_term_unit": self.policy.policy_term_unit if self.policy.policy_term_unit else "months",
            "premium": self.policy.premium,
            "minimum_earned_percent": self.policy.minimum_earned_percent,
            "days_to_cancel": self.policy.days_to_cancel,
            "has_short_rate_terms": self.policy.has_short_rate_terms,
            "has_filings": self.policy.has_filings,
            "description": self.policy.description,
            "custom_guid": self.policy.custom_guid
        }

        policy = Policy(**policy_parameters)
        self.db.add(policy)
        self.db.commit()

        print(f"Policy: {self.policy}")

        for intermediary in self.policy.intermediaries:
            intermediary_policy_parameters = {
                "policy_uid": policy_uid,
                "intermediary_uid": intermediary.uid,
                "placement": intermediary.placement
            }
            
            intermediary_policy = PolicyIntermediary(**intermediary_policy_parameters)

            self.db.add(intermediary_policy)
            self.db.commit()

        if self.policy.fees is not None:
            if self.policy.fees.policy_fee is not None:
                policy_fee_parameters = {
                    "policy_uid": policy_uid,
                    "fee_type_id": Constants.FEETYPE_POLICY,
                    "amount": self.policy.fees.policy_fee.amount,
                }
                policy_fee = PolicyFee(**policy_fee_parameters)
                self.db.add(policy_fee)
            
            if self.policy.fees.broker_fee is not None:
                broker_fee_parameters = {
                    "policy_uid": policy_uid,
                    "fee_type_id": Constants.FEETYPE_BROKER,
                    "amount": self.policy.fees.broker_fee.amount,
                }
                broker_fee = PolicyFee(**broker_fee_parameters)
                self.db.add(broker_fee)
            
            if self.policy.fees.tax_stamp_fee is not None:
                tax_stamp_fee_parameters = {
                    "policy_uid": policy_uid,
                    "fee_type_id": Constants.FEETYPE_TAXSTAMP,
                    "amount": self.policy.fees.tax_stamp_fee.amount,
                }
                tax_stamp_fee = PolicyFee(**tax_stamp_fee_parameters)
                self.db.add(tax_stamp_fee)
        
        self.db.commit()
                    
        self.policy.uid = policy_uid
        
        return self.policy
    
    def to_dto(self, policies):
        policy_dtos = []
        
        for policy in policies:
            policy_dto = PolicyDTO(
                uid=policy.policy_uid,
                application_uid=policy.application_uid,
                is_endorsement=policy.is_endorsement,
                is_cancellation=policy.is_cancellation,
                carrier_uid=policy.carrier_uid,
                policy_number=policy.policy_number,
                line_of_business_uid=policy.line_of_business_uid,
                effective_date=policy.effective_date.strftime("%Y-%m-%d") if policy.effective_date else None,
                expiration_date=policy.expiration_date.strftime("%Y-%m-%d") if policy.expiration_date else None,
                policy_term=policy.policy_term,
                policy_term_unit=policy.policy_term_unit,
                premium=policy.premium,
                minimum_earned_percent=policy.minimum_earned_percent,
                days_to_cancel=policy.days_to_cancel,
                has_short_rate_terms=policy.has_short_rate_terms,
                has_filings=policy.has_filings,
                description=policy.description,
                custom_guid=policy.custom_guid
            )
            
            policy_dtos.append(policy_dto)
        
        return policy_dtos