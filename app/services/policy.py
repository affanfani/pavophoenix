import datetime
import pytz
from fastapi import exceptions

from app.db.database import session_scope
import datetime
import pytz
from fastapi import exceptions

from sqlalchemy.orm import Session, joinedload

from app.models.application.endorsement_policy import EndorsementPolicy
from app.models.application.endorsement_policy_fee import EndorsementPolicyFee
from app.models.application.policy import Policy
from app.models.application.policy_fee import PolicyFee
from app.models.application.fee_type import FEE_TYPE_MAP
from app.models.application.fee import Fee
from app.models.application.policy_intermediary import PolicyIntermediary
from app.models.intermediary import Intermediary
from app.models.carrier import Carrier
from app.models.address import Address
from app.models.line_of_business import LineOfBusiness
from app.schemas.fee import PolicyFeesDTO, Fee as FeeDTO
from app.schemas.policy import PolicyDTO, PolicyEndorsementDTO, GenericPolicyModel
from app.repository.carrier_repository import CarrierRepository
from app.repository.intermediary_repository import IntermediaryRepository
from app.repository.line_of_business_repository import LineOfBusinessRepository

from app.utils.constants import Constants
from app.utils.strings import generate_uid, generate_client_secret, hash_string
from app.utils.exceptions import InternalException, ExistsException
from app.services.address import AddressService
from app.core.log import logger
import json


class PolicyService:
    carrier_address_cache = {}
    carrier_cache = {}
    intermediary_cache = {}
    Inter_address_cache = {}
    
    def __init__(self, db: Session, policy: PolicyDTO = None, endorsement_policy: PolicyEndorsementDTO = None):
        # Initialize the service with database session
        self.policy = policy if policy else endorsement_policy
        self.db = db
        self.carrier_repo = CarrierRepository(db)
        self.intermediary_repo = IntermediaryRepository(db)
        self.lob_repo = LineOfBusinessRepository(db)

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
    
    def get_policies_by_application_id_without_new_endorsement_policies(self, application_id: str) -> list:
        """
        Retrieve original policies for a given application ID, excluding newly created
        endorsement policies.

        In the new endorsement flow of FirstLink, creating an endorsement may generate
        new policies because the user can change the coverage type. These newly created
        policies should not be shown as the "original" policies on the UI. Instead, we
        need to fetch only the original policies (non-endorsement and not deleted) so
        they can be displayed correctly in the interface.
        """
        policies = (
            self.db.query(Policy)
            .filter(Policy.application_id == application_id, Policy.deleted_at == None, Policy.is_endorsement != 1)
            .options(
                joinedload(Policy.policy_fees).joinedload(PolicyFee.fee),
                joinedload(Policy.policy_intermediaries).joinedload(PolicyIntermediary.intermediary)
            )
            .all()
        )
        
        return policies
    
    def create(self, application_id=0):
        policy_uid = generate_uid("pol")
        new_carrier = None
        carrier_uid = self.policy.carrier[0].uid

        for carrier in self.policy.carrier:
            if carrier.uid == "1":
                address = carrier.address
                address_key = f"{address.address1}-{address.city}-{address.state}-{address.zip}"
                carrier_key = f"{carrier.name}-{address_key}"

                # Check if the address is already cached
                if address_key in self.carrier_address_cache:
                    carrier_address_uid = self.carrier_address_cache[address_key]
                else:
                    # Check if the address already exists in the database
                    existing_address = (
                        self.db.query(Address.address_uid)
                        .join(Carrier, Carrier.address_uid == Address.address_uid)
                        .filter(
                            Address.address1 == address.address1,
                            Address.city == address.city,
                            Address.state == address.state,
                            Address.zip == address.zip,
                            Address.deleted_at.is_(None),
                        )
                        .first()
                    )

                    if existing_address:
                        raise exceptions.HTTPException(
                        status_code=400,
                        detail="Carrier already exist at the give address."
                    )

                    else:
                        # Create new address
                        address_service = AddressService(self.db, address)
                        carrier_address = address_service.create()
                        carrier_address_uid = carrier_address.address_uid

                        # Store in cache to prevent redundant inserts
                        self.carrier_address_cache[address_key] = carrier_address_uid

                # Check if a carrier with the same address but a different name already exists
                conflicting_carrier = (
                    self.db.query(Carrier)
                    .filter(
                        Carrier.address_uid == carrier_address_uid,
                        Carrier.name != carrier.name,
                        Carrier.deleted_at.is_(None),
                    )
                    .first()
                )

                if conflicting_carrier:
                    raise exceptions.HTTPException(
                        status_code=400,
                        detail="A different carrier already exists at this address."
                    )

                # Check if a carrier with the same name and address already exists
                existing_carrier = (
                    self.db.query(Carrier)
                    .filter(
                        Carrier.name == carrier.name,
                        Carrier.address_uid == carrier_address_uid,
                        Carrier.deleted_at.is_(None),
                    )
                    .first()
                )

                if existing_carrier:
                    # If the carrier already exists, reuse its UID
                    carrier.uid = existing_carrier.carrier_uid
                    carrier_uid = carrier.uid
                else:
                    # Generate new carrier UID
                    new_carrier_id = generate_uid("car")

                    # Create new carrier
                    carrier_parameters = {
                        "carrier_uid": new_carrier_id,
                        "name": carrier.name,
                        "city": carrier.city,
                        "state": carrier.state,
                        "address_uid": carrier_address_uid,
                    }
                    new_carrier = Carrier(**carrier_parameters)
                    self.db.add(new_carrier)
                    self.db.commit()

                    carrier.uid = new_carrier.carrier_uid
                    self.carrier_cache[carrier_key] = carrier.uid
                    carrier_uid = carrier.uid
            else:
                carrier_uid = carrier.uid
        
        policy_parameters = {
            "policy_uid": policy_uid,
            "application_id": application_id,
            "is_endorsement": self.policy.is_endorsement if self.policy.is_endorsement else False,
            "is_cancellation": self.policy.is_cancellation if self.policy.is_cancellation else False,
            "carrier_uid": carrier_uid,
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
            "custom_guid": self.policy.custom_guid,
            "direct_appointment": self.policy.direct_appointment
        }
        
        policy = Policy(**policy_parameters)
        self.db.add(policy)
        self.db.commit()

        for intermediary in self.policy.intermediaries:

            # Check if the agent is selected as not-listed then add the new intermediary
            if intermediary.uid == "1":
                address = intermediary.address
                address_key = f"{address.address1}-{address.city}-{address.state}-{address.zip}"
                intermediary_key = f"{intermediary.name}-{address_key}"
                print("keys", address_key, "inter_key", intermediary_key)

                if address_key in self.Inter_address_cache:
                    intermediary_address_uid = self.Inter_address_cache[address_key]
                else:
                    # Check if the address already exists in the database
                    existing_address = (
                        self.db.query(Address.address_uid)
                        .join(Intermediary, Intermediary.address_uid == Address.address_uid)
                        .filter(
                            Address.address1 == address.address1,
                            Address.city == address.city,
                            Address.state == address.state,
                            Address.zip == address.zip,
                            Address.deleted_at.is_(None),
                            Intermediary.deleted_at.is_(None)
                        )
                        .first()
                    )

                    if existing_address:
                        raise exceptions.HTTPException(
                        status_code=400,
                        detail="intermediary already exist at the give address."
                    )
                    else:
                        # Create new intermediary address
                        address_service = AddressService(self.db, address)
                        intermediary_address = address_service.create()
                        intermediary_address_uid = intermediary_address.address_uid

                        # Store in cache to prevent redundant inserts
                        self.Inter_address_cache[address_key] = intermediary_address_uid

                # Check if a intermediary with the same address but a different name already exists
                conflicting_intermediary = (
                    self.db.query(Intermediary)
                    .filter(
                        Intermediary.address_uid == intermediary_address_uid,
                        Intermediary.name != intermediary.name,
                        Intermediary.deleted_at.is_(None),
                    )
                    .first()
                )

                if conflicting_intermediary:
                    raise exceptions.HTTPException(
                        status_code=400,
                        detail="A different Intermediary already exists at this address."
                    )

                # Check if an intermediary with the same name and address already exists
                existing_intermediary = (
                    self.db.query(Intermediary)
                    .filter(
                        Intermediary.name == intermediary.name,
                        Intermediary.address_uid == intermediary_address_uid,
                        Intermediary.deleted_at.is_(None),
                    )
                    .first()
                )

                if existing_intermediary:
                    intermediary.uid = existing_intermediary.intermediary_uid
                
                else:
                    # Create a new intermediary
                    new_intermediary_id = generate_uid("int")
                    intermediary_parameters = {
                        "intermediary_uid": new_intermediary_id,
                        "name": intermediary.name,
                        "city": intermediary.city,
                        "state": intermediary.state,
                        "address_uid": intermediary_address_uid,
                    }
                    new_intermediary = Intermediary(**intermediary_parameters)
                    self.db.add(new_intermediary)
                    self.db.commit()

                    intermediary.uid = new_intermediary.intermediary_uid
                    self.intermediary_cache[intermediary_key] = intermediary.uid

                # Add PolicyIntermediary entry
                intermediary_policy_parameters = {
                    "policy_uid": policy_uid,
                    "intermediary_uid": intermediary.uid,
                    "placement": intermediary.placement,
                }
                intermediary_policy = PolicyIntermediary(**intermediary_policy_parameters)

                self.db.add(intermediary_policy)
                self.db.commit()
            else:
                # If the intermediary is already registered, just add it to the policy
                intermediary_policy_parameters = {
                    "policy_uid": policy_uid,
                    "intermediary_uid": intermediary.uid,
                    "placement": intermediary.placement,
                }
                intermediary_policy = PolicyIntermediary(**intermediary_policy_parameters)

                self.db.add(intermediary_policy)
                self.db.commit()

        if self.policy.fees is not None:
            if self.policy.fees.policy_fee is not None:
                self.add_policy_fee(
                    policy_uid=policy_uid, 
                    fee_type_id=Constants.FEETYPE_POLICY, 
                    amount=self.policy.fees.policy_fee.amount
                )
            
            if self.policy.fees.broker_fee is not None:
                self.add_policy_fee(
                    policy_uid=policy_uid, 
                    fee_type_id=Constants.FEETYPE_BROKER, 
                    amount=self.policy.fees.broker_fee.amount
                )
            
            if self.policy.fees.tax_stamp_fee is not None:
                self.add_policy_fee(
                    policy_uid=policy_uid, 
                    fee_type_id=Constants.FEETYPE_TAXSTAMP, 
                    amount=self.policy.fees.tax_stamp_fee.amount
                )
        
        self.db.commit()
                    
        self.policy.uid = policy_uid
        
        # Get carriers, intermediaries and LOB
        policies = self.policy if isinstance(self.policy, list) else [self.policy]
        
        carrier_uids = set()
        intermediary_uids = set()
        lob_uids = set()
        for policy in policies:            
            p_dict = policy.model_dump() if hasattr(policy, "model_dump") else policy
            # Extract carrier UIDs
            for c in p_dict.get("carrier", []):
                if c.get("uid") and c["uid"] not in carrier_uids:
                    carrier_uids.add(c["uid"])
            
            # Extract intermediary UIDs
            for i in p_dict.get("intermediaries", []):
                if i.get("uid") and i["uid"] not in intermediary_uids:
                    intermediary_uids.add(i["uid"])
            # Extract LOB UIDs
            lob_uid = p_dict.get("line_of_business_uid")
            if lob_uid and lob_uid not in lob_uids:
                lob_uids.add(lob_uid)
             
        carrier_data = self.carrier_repo.get_names_by_uid(carrier_uids)
        intermediary_data = self.intermediary_repo.get_names_by_uid(list(intermediary_uids))
        lob_data = self.lob_repo.get_names_by_uid(list(lob_uids))
        
        carrier_map = {c.carrier_uid: c.name for c in carrier_data}
        intermediary_map = {i.intermediary_uid: i.name for i in intermediary_data}
        lob_map = {l.line_of_business_uid: l.name for l in lob_data}
        
        policies_dicts = []
        for policy in policies:   
            policy_dict = policy.model_dump() if hasattr(policy, "model_dump") else policy
            # Update carrier names
            for i, carrier in enumerate(policy_dict.get("carrier", [])):
                c_uid = carrier.get("uid")
                if c_uid and c_uid in carrier_map:
                    policy_dict["carrier"][i]["name"] = carrier_map[c_uid]
            # Update intermediary names
            for i, intermediary in enumerate(policy_dict.get("intermediaries", [])):
                i_uid = intermediary.get("uid")
                if i_uid and i_uid in intermediary_map:
                    policy_dict["intermediaries"][i]["name"] = intermediary_map[i_uid]
                
            lob_uid = policy_dict.get("line_of_business_uid")
            policy_dict["lob_name"] = lob_map.get(lob_uid, "")

            policies_dicts.append(policy_dict)         
              
        self.policy = GenericPolicyModel(**policies_dicts[0])
                
        return self.policy
    
    def create_endorsement(self, application_id: int, endorsement_uid: str) -> PolicyEndorsementDTO:
        policy = (
            self.db.query(Policy)
            .filter(
                Policy.line_of_business_uid == self.policy.line_of_business_uid,
                Policy.application_id == application_id,
                Policy.deleted_at.is_(None),
                Policy.is_endorsement == 0
            )
            .first()
        )

        if policy is None:
            policy = self.create(application_id)
            end_pol_data = {
            "endorsement_uid": endorsement_uid,
            "policy_uid": policy.uid,
            "effective_date": self.policy.effective_date,
            "premium": self.policy.premium,
            }
            if self.policy.description:
                end_pol_data["description"] = self.policy.description

            endorsement_policy = EndorsementPolicy(**end_pol_data)
            self.db.add(endorsement_policy)
            self.db.flush()
            endorsement_policy_id = endorsement_policy.id
            self.db.commit()
            fees = self.policy.fees
            if fees:
                policy_fee = fees.get("policy_fee")
                if policy_fee:
                    self.add_policy_fee(
                        policy_id=endorsement_policy_id, 
                        fee_type_id=Constants.FEETYPE_POLICY, 
                        amount=policy_fee.get("amount"), 
                        is_endorsement=True
                    )
                broker_fee = fees.get("broker_fee")
                if broker_fee:
                    self.add_policy_fee(
                        policy_id=endorsement_policy_id, 
                        fee_type_id=Constants.FEETYPE_BROKER, 
                        amount=broker_fee.get("amount"), 
                        is_endorsement=True
                    )
                tax_stamp_fee = fees.get("tax_stamp_fee")
                if tax_stamp_fee:
                    self.add_policy_fee(
                        policy_id=endorsement_policy_id, 
                        fee_type_id=Constants.FEETYPE_TAXSTAMP, 
                        amount=tax_stamp_fee.get("amount"), 
                        is_endorsement=True
                    )
        else:
            end_pol_data = {
                "endorsement_uid": endorsement_uid,
                "policy_uid": policy.policy_uid,
                "effective_date": self.policy.effective_date,
                "premium": self.policy.premium,
            }

            if self.policy.description:
                end_pol_data["description"] = self.policy.description

            endorsement_policy = EndorsementPolicy(**end_pol_data)
            self.db.add(endorsement_policy)
            self.db.flush()
            endorsement_policy_id = endorsement_policy.id
            self.db.commit()

            if self.policy.fees is not None:
                if self.policy.fees.policy_fee is not None:
                    self.add_policy_fee(
                        policy_id=endorsement_policy_id, 
                        fee_type_id=Constants.FEETYPE_POLICY, 
                        amount=self.policy.fees.policy_fee.amount, 
                        is_endorsement=True)
                
                if self.policy.fees.broker_fee is not None:
                    self.add_policy_fee(
                        policy_id=endorsement_policy_id, 
                        fee_type_id=Constants.FEETYPE_BROKER, 
                        amount=self.policy.fees.broker_fee.amount, 
                        is_endorsement=True)
                
                if self.policy.fees.tax_stamp_fee is not None:
                    self.add_policy_fee(
                        policy_id=endorsement_policy_id, 
                        fee_type_id=Constants.FEETYPE_TAXSTAMP, 
                        amount=self.policy.fees.tax_stamp_fee.amount, 
                        is_endorsement=True)
        
        self.db.commit()

        return self.policy
    
    def get_endorsement_policy_ids(self, endorsement_uid: str) -> list[int]:
        ids = (
            self.db.query(EndorsementPolicy.id)
            .filter(EndorsementPolicy.endorsement_uid == endorsement_uid)
            .all()
        )
        return [row[0] for row in ids]
    
    def update_endorsement(self, endorsement_uid: str, id: int) -> PolicyEndorsementDTO:
        print("\n\n\n\n\n",self.policy,"\n\n\n\n\n\n")
        endorsement_policy = (
            self.db.query(EndorsementPolicy)
            .filter(
                EndorsementPolicy.endorsement_uid == endorsement_uid,
                EndorsementPolicy.id == id
            )
            .first()
        )

        if endorsement_policy is None:
            raise InternalException("Endorsement policy not found")

        old_policy_uid = endorsement_policy.policy_uid

        policy = (
            self.db.query(Policy)
            .filter(
                Policy.line_of_business_uid == self.policy.line_of_business_uid,
                Policy.application_id == endorsement_policy.endorsement.application_id,
                Policy.deleted_at.is_(None),
                Policy.is_endorsement == 0
            )
            .first()
        )

        if policy is None:
            policy = self.create(endorsement_policy.endorsement.application_id)
        if old_policy_uid != policy.uid:
            old_policy = (
                self.db.query(Policy)
                .filter(Policy.policy_uid == old_policy_uid)
                .first()
            )

            endorsement_policy.policy_uid = policy.uid
            endorsement_policy.effective_date = self.policy.effective_date
            endorsement_policy.premium = self.policy.premium
            endorsement_policy.description = self.policy.description

            self.db.commit()

            if old_policy and old_policy.is_endorsement == 1:
                self.delete_policy(old_policy.policy_uid)
        else:
            endorsement_policy.effective_date = self.policy.effective_date
            endorsement_policy.premium = self.policy.premium
            endorsement_policy.description = self.policy.description

        self.db.commit()

        # Delete old fees (optional, if replacing)
        self.db.query(EndorsementPolicyFee).filter(
            EndorsementPolicyFee.endorsement_policy_id == endorsement_policy.id
        ).delete()
        self.db.commit()

        if isinstance(self.policy.fees, dict):
            self.policy.fees = PolicyFeesDTO(**self.policy.fees)
            
        # Add updated fees
        if self.policy.fees is not None:
            if self.policy.fees.policy_fee is not None:
                self.add_policy_fee(
                    policy_id=endorsement_policy.id,
                    fee_type_id=Constants.FEETYPE_POLICY,
                    amount=self.policy.fees.policy_fee.amount,
                    is_endorsement=True
                )
            if self.policy.fees.broker_fee is not None:
                self.add_policy_fee(
                    policy_id=endorsement_policy.id,
                    fee_type_id=Constants.FEETYPE_BROKER,
                    amount=self.policy.fees.broker_fee.amount,
                    is_endorsement=True
                )
            if self.policy.fees.tax_stamp_fee is not None:
                self.add_policy_fee(
                    policy_id=endorsement_policy.id,
                    fee_type_id=Constants.FEETYPE_TAXSTAMP,
                    amount=self.policy.fees.tax_stamp_fee.amount,
                    is_endorsement=True
                )

        self.db.commit()
        return self.policy

    def delete_policy(self, policy_uid: str) -> None:
        policy = (
            self.db.query(Policy)
            .filter(Policy.policy_uid == policy_uid)
            .first()
        )

        if not policy:
            return

        # 1. Delete policy fees
        self.db.query(PolicyFee).filter(
            PolicyFee.policy_uid == policy_uid
        ).delete(synchronize_session=False)

        self.db.query(PolicyIntermediary).filter(
            PolicyIntermediary.policy_uid == policy_uid
        ).delete(synchronize_session=False)

        self.db.delete(policy)

        self.db.flush()
    
    def delete_endorsement(self, endorsement_uid: str, endorsement_policy_id: int) -> None:
        """
        Deletes an endorsement policy and its related fees.

        Args:
            endorsement_uid (str): UID of the endorsement.
            endorsement_policy_id (int): ID of the endorsement policy record to delete.
        """
        # Find endorsement policy
        endorsement_policy = (
            self.db.query(EndorsementPolicy)
            .filter(
                EndorsementPolicy.endorsement_uid == endorsement_uid,
                EndorsementPolicy.id == endorsement_policy_id
            )
            .first()
        )

        if endorsement_policy is None:
            raise InternalException("Endorsement policy not found")

        # Delete related fees
        self.db.query(EndorsementPolicyFee).filter(
            EndorsementPolicyFee.endorsement_policy_id == endorsement_policy.id
        ).delete()

        # Delete the endorsement policy itself
        self.db.delete(endorsement_policy)
        self.db.commit() 

    def add_policy_fee(self, policy_uid: str = "", policy_id: int = 0, fee_type_id: int = 0, amount: float = 0.0, is_endorsement: bool = False):
        fee_parameters = {
            "fee_type_id": fee_type_id,
            "amount": amount
        }
        
        fee = Fee(**fee_parameters)
        self.db.add(fee)
        self.db.flush()
        fee_id = fee.id
        self.db.commit()
        
        if is_endorsement:
            end_pol_fee_parameters = {
                "endorsement_policy_id": policy_id,
                "fee_id": fee_id,
            }
            end_pol_fee = EndorsementPolicyFee(**end_pol_fee_parameters)
            self.db.add(end_pol_fee)
        else:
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
            print("policy", policy)
            print("policy uid", policy.policy_uid)
            intermediaries = []
            if policy.policy_intermediaries is not None:
                for intermediary in policy.policy_intermediaries:
                    intermediary_dto = {
                        "uid": intermediary.intermediary_uid,
                        "placement": intermediary.placement
                    }
                    intermediaries.append(intermediary_dto)
            
            fees_dict = {"tax_stamp_fee": 0.0, "policy_fee": 0.0, "broker_fee": 0.0}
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