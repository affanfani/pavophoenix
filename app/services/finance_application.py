from sqlalchemy.orm import aliased, contains_eager
from sqlalchemy import or_, and_, asc

from sqlalchemy.orm import Session, joinedload

from app.models.application.application import Application
from app.models.application.policy import Policy
from app.models.agency import Agency
from app.models.insured import Insured
from app.models.carrier import Carrier
from app.models.intermediary import Intermediary
from app.models.application.policy_intermediary import PolicyIntermediary
from app.models.line_of_business import LineOfBusiness
from app.models.application.policy_fee import PolicyFee

from app.schemas.finance_application import (
    ContactDTO,
    FinanceApplicationDTO,
    AddressDTO,
    AgencyDTO,
    InsuredDTO,
    CarrierDTO,
    IntermediaryDTO,
    LineOfBusinessDTO,
    FeeDTO,
    FeesDTO,
    PolicyDTO,
    FinanceApplicationResponseDTO
)

from app.utils.strings import generate_uid
from app.utils.constants import Constants

class FinanceApplicationService:
    
    def __init__(self, db: Session, application_id: str = None, lobUid: str = None):
        self.db = db
        self.application_id = application_id
        self.lobUid = lobUid

    def create(self) -> FinanceApplicationDTO:
        
        # APPLICATION DATA
        # ==============================================================================
        application_data =  self.db.query(Application).filter(
                                Application.id == self.application_id
                            ).first()
        
        # AGENCY DATA
        # ==============================================================================
        agency_data =   self.db.query(Agency).filter(
                            Agency.agency_uid == application_data.agency_uid
                        ).first()
        
        agency = AgencyDTO(
            uid=agency_data.agency_uid,
            name=agency_data.name,
            contact=ContactDTO(
                name=agency_data.contact.name,
                email=agency_data.contact.email,
                phone=agency_data.contact.phone 
            ),
            address=AddressDTO(
                address1=agency_data.business_address.address1,
                address2=agency_data.business_address.address2 if agency_data.business_address.address2 else None,
                city=agency_data.business_address.city,
                state=agency_data.business_address.state,
                zip=agency_data.business_address.zip
            )
        )

        # INSURED DATA
        # ==============================================================================
        insured_data =  self.db.query(Insured).filter(
                            Insured.insured_uid == application_data.insured_uid
                        ).first()
        
        insured = InsuredDTO(
            uid=insured_data.insured_uid,
            name=insured_data.name,
            dba=insured_data.dba if insured_data.dba else None,
            contact=ContactDTO(
                name=insured_data.contact.name,
                email=insured_data.contact.email,
                phone=insured_data.contact.phone 
            ),
            business_address=AddressDTO(
                address1=insured_data.business_address.address1,
                address2=insured_data.business_address.address2 if insured_data.business_address.address2 else None,
                city=insured_data.business_address.city,
                state=insured_data.business_address.state,
                zip=insured_data.business_address.zip
            ),
            risk_address=AddressDTO(
                address1=insured_data.risk_address.address1,
                address2=insured_data.risk_address.address2 if insured_data.risk_address.address2 else None,
                city=insured_data.risk_address.city,
                state=insured_data.risk_address.state,
                zip=insured_data.risk_address.zip
            ) if insured_data.risk_address else None
        )

        # POLICIES DATA
        # ==============================================================================
        policies_data = self.db.query(Policy).filter(
                            Policy.application_id == self.application_id,
                            Policy.deleted_at == None
                        ).all()
        
        policies = []
        for policy in policies_data:
            carrier_data = self.db.query(Carrier).filter(
                                Carrier.carrier_uid == policy.carrier_uid
                            ).first()
            
            carrier = CarrierDTO(
                uid=carrier_data.carrier_uid,
                name=carrier_data.name,
                city=carrier_data.city if carrier_data.city else None,
                state=carrier_data.state if carrier_data.state else None,
                address=AddressDTO(
                    address1=carrier_data.address.address1,
                    address2=carrier_data.address.address2 if carrier_data.address.address2 else None,
                    city=carrier_data.address.city,
                    state=carrier_data.address.state,
                    zip=carrier_data.address.zip
                ) if carrier_data.address else None
            )

            intermediary_1 =    self.db.query(PolicyIntermediary).filter(
                                    PolicyIntermediary.policy_uid == policy.policy_uid,
                                    PolicyIntermediary.placement == 1,
                                    PolicyIntermediary.deleted_at == None
                                ).first()
            intermediary_data = self.db.query(Intermediary).filter(
                                    Intermediary.intermediary_uid == intermediary_1.intermediary_uid
                                ).first()
            
            intermediary = IntermediaryDTO(
                uid=intermediary_data.intermediary_uid,
                name=intermediary_data.name,
                city=intermediary_data.city if carrier_data.city else None,
                state=intermediary_data.state if carrier_data.state else None,
                address=AddressDTO(
                    address1=intermediary_data.address.address1,
                    address2=intermediary_data.address.address2 if intermediary_data.address.address2 else None,
                    city=intermediary_data.address.city,
                    state=intermediary_data.address.state,
                    zip=intermediary_data.address.zip
                ) if intermediary_data.address else None
            ) if intermediary_data else None

            if self.lobUid:
                line_of_business_data = self.db.query(LineOfBusiness).filter(
                                        LineOfBusiness.line_of_business_uid == self.lobUid
                                    ).first()
            else:
                line_of_business_data = self.db.query(LineOfBusiness).filter(
                                        LineOfBusiness.line_of_business_uid == policy.line_of_business_uid
                                    ).first()
            
            line_of_business = LineOfBusinessDTO(
                uid=line_of_business_data.line_of_business_uid,
                name=line_of_business_data.name if line_of_business_data.name else None
            )

            fees_data = (
                self.db.query(PolicyFee)
                    .filter(PolicyFee.policy_uid == policy.policy_uid)
                    .options(
                        joinedload(PolicyFee.fee)
                    )
                    .all()
            )
            
            for fee_data in fees_data:
                if fee_data.fee.fee_type_id == Constants.FEETYPE_POLICY:
                    policy_fee = FeeDTO(
                        amount=fee_data.fee.amount,
                    )
                elif fee_data.fee.fee_type_id == Constants.FEETYPE_BROKER:
                    broker_fee = FeeDTO(
                        amount=fee_data.fee.amount,
                    )
                elif fee_data.fee.fee_type_id == Constants.FEETYPE_TAXSTAMP:
                    tax_stamp_fee = FeeDTO(
                        amount=fee_data.fee.amount,
                    )
            
            fees = FeesDTO(
                tax_stamp_fee=tax_stamp_fee if tax_stamp_fee else None,
                policy_fee=policy_fee if policy_fee else None,
                broker_fee=broker_fee if broker_fee else None
            )

            policy_dto = PolicyDTO(
                uid=policy.policy_uid,
                policy_number=policy.policy_number if policy.policy_number else None,
                carrier=carrier,
                intermediary=intermediary,
                line_of_business=line_of_business,
                effective_date=policy.effective_date.strftime("%Y-%m-%d"),
                expiration_date=policy.expiration_date.strftime("%Y-%m-%d"),
                policy_term=policy.policy_term if policy.policy_term else None,
                premium=policy.premium,
                fees=fees,
                minimum_earned_percent=policy.minimum_earned_percent if policy.minimum_earned_percent else None,
                days_to_cancel=policy.days_to_cancel if policy.days_to_cancel else None,
                has_short_rate_terms=policy.has_short_rate_terms if policy.has_short_rate_terms else None,
                has_filings=policy.has_filings if policy.has_filings else None,
                auditable_policy=policy.auditable_policy if policy.auditable_policy else None,
            )

            policies.append(policy_dto)

        
        return FinanceApplicationDTO(
            application_id=self.application_id,
            broker_email=application_data.broker_email,
            agency=agency,
            insured=insured,
            policies=policies
        )