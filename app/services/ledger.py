from app.services.application import ApplicationService
from app.services.payments.payment import PaymentService

from sqlalchemy.orm import Session, aliased
from sqlalchemy import and_, exists, func, case, select
from app.models.application.application import Application
from app.models.application.application_payment import ApplicationPayment
from app.models.application.policy import Policy
from app.models.application.policy_fee import PolicyFee
from app.models.application.fee import Fee
from app.models.application.quote import Quote
from app.models.address import Address
from app.models.line_of_business import LineOfBusiness
from app.models.agency import Agency
from app.models.carrier import Carrier
from app.models.provider.provider import Provider
from app.models.insured import Insured
from app.models.application.endorsement import Endorsement

class LedgerService:
    def __init__(self, db: Session):
        self.db = db
        self.application_service = ApplicationService(db)

    async def get_ledger_for_agency(self, agency_id: str,application_uid: str = None):
        
        # Create a subquery for checking existence of recurring scheduled payments
        recurring_scheduled_exists = exists().where(
            and_(
                ApplicationPayment.application_id == Application.id,
                ApplicationPayment.payment_type == 'recurring_scheduled'
            )
        ).correlate(Application)
        
        # Create aliases for Address
        addr_insured = aliased(Address)
        addr_agency = aliased(Address)

        # get all accepted quotes
        endorsement_table = self.db.query(Endorsement).all()
        
        # Creating a dictionary for O(1) lookup
        endorsement_policy_dict = {item.endorsement_uid: item.created_at for item in endorsement_table}

        # Build the query
        query = (
            self.db.query(
                Application.application_uid.label('application_id'),
                Agency.name.label('agency_name'),
                func.concat(addr_agency.city, ", ", addr_agency.state).label('broker_office_address'),
                Application.broker_email.label('user_email'),
                Insured.name.label('insured_name'),
                func.concat(addr_insured.city, ", ", addr_insured.state).label('insured_address'),
                Policy.policy_number,
                Policy.effective_date,
                Carrier.name.label('carrier'),
                Application.application_uid.label('pavo_id'),
                Policy.premium,
                func.sum(case(
                    (Fee.fee_type_id == 2, Fee.amount),
                    else_=0
                )).label('total_broker_fee'),
                func.sum(case(
                    (Fee.fee_type_id.in_([1, 3]), Fee.amount),
                    else_=0
                )).label('total_tax_fee'),
                (Policy.premium + func.sum(case(
                    (Fee.fee_type_id.in_([1, 2, 3]), Fee.amount),
                    else_=0
                ))).label('total'),
                func.group_concat(LineOfBusiness.name.distinct()).label('coverage_type'),
                ApplicationPayment.transaction_id,
                Quote.amount_financed,
                case(
                    (recurring_scheduled_exists, 'Yes'),
                    else_='No'
                ).label('has_recurring_scheduled'),
                #case(
                #    (ApplicationPayment.payment_type == 'down_payment', ApplicationPayment.payment_amount),
                #    else_=0
                #).label('down_payment'),
                Quote.due_at_signing.label('down_payment'),
                Quote.number_of_payments.label('number_of_payments'),
                Quote.payment_amount,
                ApplicationPayment.payment_amount.label('paid_amount'),
                ApplicationPayment.payment_type,
                ApplicationPayment.created_at.label('payment_date'),
                case(
                    (ApplicationPayment.payment_type == 'down_payment', 1), 
                    else_=0
                ).label('pf_down_payment'),
                case(
                    (ApplicationPayment.payment_type == 'monthly_payment', 1),
                    else_=0
                ).label('pf_installment_payment'),
                ApplicationPayment.payment_method,
                Provider.name.label('pf_company'),
                ApplicationPayment.endorsement_uid.label('endorsement_uid'), 
            
            )
            .join(ApplicationPayment, ApplicationPayment.application_id == Application.id)
            .join(Agency, Agency.agency_uid == Application.agency_uid)
            .join(Insured, Insured.insured_uid == Application.insured_uid)
            .join(addr_insured, Insured.business_address_uid == addr_insured.address_uid)  # Use alias for insured address
            .join(addr_agency, Agency.business_address_uid == addr_agency.address_uid)  # Use alias for agency address
            .join(Policy, Policy.application_id == Application.id)
            .join(Carrier, Carrier.carrier_uid == Policy.carrier_uid)
            .join(PolicyFee, Policy.policy_uid == PolicyFee.policy_uid)
            .join(Fee, Fee.id == PolicyFee.fee_id)
            .join(LineOfBusiness, LineOfBusiness.line_of_business_uid == Policy.line_of_business_uid)
            .join(Quote, Quote.application_id == Application.id)
            .join(Provider, Provider.provider_uid == Quote.provider_uid)
            .filter( 
                ApplicationPayment.payment_type.in_(['down_payment', 'monthly_payment']),
                Quote.quote_uid == ApplicationPayment.quote_uid
            )
            .group_by(Application.id, ApplicationPayment.id)
        )

        if application_uid != "None":
            query = query.filter(Application.application_uid == application_uid)

        # if agency is not the hello@ agency.
        if agency_id != "agcy_2d60j06BwV9YpCEiEJ4f6WSP2aV":
            query = query.filter(Agency.agency_uid == agency_id)

        # Execute the query and fetch results
        results = self.db.execute(query)

        records=results.fetchall()

        keys = results.keys()  # Get column names
        records = [dict(zip(keys, record)) for record in records]


        for item in records:
           item_endorsement= item.get("endorsement_uid")
           if (item_endorsement):
               item["effective_date"]=endorsement_policy_dict.get(item_endorsement)
           

        return records
