from app.db.database import session_scope

from sqlalchemy.orm import Session, joinedload

from app.models.application.policy import Policy
from app.models.application.policy_fee import PolicyFee
from app.models.application.fee_type import FEE_TYPE_MAP
from app.models.application.fee import Fee
from app.models.application.policy_intermediary import PolicyIntermediary
from app.schemas.fee import PolicyFeesDTO, Fee as FeeDTO
from app.schemas.policy import PolicyDTO

from app.utils.constants import Constants
from app.utils.strings import generate_uid, generate_client_secret, hash_string
from app.utils.exceptions import InternalException, ExistsException

class PolicyService:
    
    def __init__(self, db: Session, policy: PolicyDTO = None):
        # Initialize the service with database session
        self.policy = policy
        self.db = db

    def get_policies_by_application_id(self, application_id: str) -> list:
        policies = (
            self.db.query(Policy)
            .filter(Policy.application_id == application_id, Policy.deleted_at == None)
            .options(
                joinedload(Policy.policy_fees).joinedload(PolicyFee.fee),
                joinedload(Policy.policy_intermediaries).joinedload(PolicyIntermediary.intermediary)
            )
            .all()
        )
        
        return policies
    
    def create(self, application_id = 0) -> Policy:
        
        policy_uid = generate_uid("pol")
        
        policy_parameters = {
            "policy_uid": policy_uid,
            "application_id": application_id,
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
                self.add_policy_fee(policy_uid, Constants.FEETYPE_POLICY, self.policy.fees.policy_fee.amount)
            
            if self.policy.fees.broker_fee is not None:
                self.add_policy_fee(policy_uid, Constants.FEETYPE_BROKER, self.policy.fees.broker_fee.amount)
            
            if self.policy.fees.tax_stamp_fee is not None:
                self.add_policy_fee(policy_uid, Constants.FEETYPE_TAXSTAMP, self.policy.fees.tax_stamp_fee.amount)
        
        self.db.commit()
                    
        self.policy.uid = policy_uid
        
        return self.policy
    
    def add_policy_fee(self, policy_uid: str, fee_type_id: int, amount: float):
        fee_parameters = {
            "fee_type_id": fee_type_id,
            "amount": amount
        }
        fee = Fee(**fee_parameters)
        self.db.add(fee)
        self.db.flush()
        fee_id = fee.id
        self.db.commit()
        
        policy_fee_parameters = {
            "policy_uid": policy_uid,
            "fee_id": fee_id,
        }
        
        policy_fee = PolicyFee(**policy_fee_parameters)
        self.db.add(policy_fee)
        self.db.commit()
    
    def to_dto(self, policies):
        policy_dtos = []
        
        for policy in policies:
            intermediaries = []
            if policy.policy_intermediaries is not None:
                for intermediary in policy.policy_intermediaries:
                    intermediary_dto = {
                        "uid": intermediary.intermediary_uid,
                        "placement": intermediary.placement
                    }
                    intermediaries.append(intermediary_dto)
            
            fees_dict = {"tax_stamp_fee": None, "policy_fee": None, "broker_fee": None}
            for policy_fee in policy.policy_fees:
                fee = policy_fee.fee
                fee_type_key = FEE_TYPE_MAP.get(fee.fee_type_id)
                if fee_type_key:
                    fees_dict[fee_type_key] = fee.amount
            
            policy_dto = PolicyDTO(
                uid=policy.policy_uid,
                application_id=policy.application_id,
                is_endorsement=policy.is_endorsement,
                is_cancellation=policy.is_cancellation,
                carrier_uid=policy.carrier_uid,
                intermediaries=intermediaries,
                policy_number=policy.policy_number,
                line_of_business_uid=policy.line_of_business_uid,
                effective_date=policy.effective_date.strftime("%Y-%m-%d") if policy.effective_date else None,
                expiration_date=policy.expiration_date.strftime("%Y-%m-%d") if policy.expiration_date else None,
                policy_term=policy.policy_term,
                policy_term_unit=policy.policy_term_unit,
                premium=policy.premium,
                fees=PolicyFeesDTO(
                    tax_stamp_fee=FeeDTO(amount=fees_dict["tax_stamp_fee"]),
                    policy_fee=FeeDTO(amount=fees_dict["policy_fee"]),
                    broker_fee=FeeDTO(amount=fees_dict["broker_fee"])
                ),
                minimum_earned_percent=policy.minimum_earned_percent,
                days_to_cancel=policy.days_to_cancel,
                has_short_rate_terms=policy.has_short_rate_terms,
                has_filings=policy.has_filings,
                description=policy.description,
                custom_guid=policy.custom_guid
            )
            
            policy_dtos.append(policy_dto)
        
        return policy_dtos