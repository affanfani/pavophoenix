from datetime import datetime
from typing import Optional

import pytz
from sqlalchemy import update
from sqlalchemy.orm import Session

from ..models.application.application import Application
from app.schemas.application import (
    AdminAddressIdDTO,
    AdminInsuredIdDTO,   
    AdminLineOfBusinessIdDTO,
    AdminIntermediaryIdDTO,
    AdminCarrierIdDTO,
    AdminFeeDTO,
    AdminProviderIdDTO,    
    AdminPolicyIdDTO,
    AdminEndorsementIdDTO,    
    AdminQuoteIdDTO,
    AdminFileIdDTO,
    AdminPaymentIdDTO,
    AdminApplicationDTO, 
)
import app.utils.aws


class ApplicationRepository:
    def __init__(self, db: Session):
        self.db = db

    async def get_application_uid(self, applicationuid: str) -> AdminApplicationDTO:
        # Query to get application, policy, and insured details
        query_applications: str = """
            WITH latest_status AS (
                SELECT 
                    application_id, 
                    status, 
                    created_at, 
                    updated_at,
                    ROW_NUMBER() OVER (PARTITION BY application_id ORDER BY created_at DESC) AS rn
                FROM 
                    application_statuses
                WHERE 
                    status IS NOT NULL
            )
            SELECT 
                a.id AS application_id,
                a.application_uid,
                a.version_id,
                a.custom_guid,
                a.application_type,
                a.agency_uid,
                ag.name AS agency_name,
                a.insured_uid,
                a.abandoned,
                a.broker_signature_email,
                a.insured_signature_email,
                a.broker_email,
                a.created_at AS application_created_at,
                a.updated_at AS application_updated_at,
                a.deleted_at AS application_deleted_at,
                i.insured_uid,
                i.name AS insured_name,
                i.dba AS insured_dba,
                i.business_address_uid,
                i.contact_uid,
                c.name AS contact_name,
                c.email AS contact_email,
                c.phone AS contact_phone,
                c.fax AS contact_fax,
                ba.address1 AS business_address1,
                ba.address2 AS business_address2,
                ba.zip AS business_zip,
                ba.city AS business_city,
                ba.state AS business_state,
                ba.country AS business_country,
                pcy.policy_uid,
                pcy.policy_number,
                pcy.line_of_business_uid,
                pcy.effective_date,
                pcy.expiration_date,
                pcy.premium,
                pcy.minimum_earned_percent,
                pcy.policy_term,
                pcy.policy_term_unit,
                pcy.has_short_rate_terms,
                pcy.has_filings,
                pcy.days_to_cancel,
                pcy.auditable_policy,
                pcy.created_at,
                pcy.updated_at,
                s.status AS application_status,
                s.created_at AS status_created_at,
                s.updated_at AS status_updated_at,
                car.carrier_uid,
                car.name AS carrier_name,         
                car.state AS carrier_state,
                lob.name AS line_of_business_name,
                intm.intermediary_uid AS intermediary_uid,
                intm.name AS intermediary_name,
                f.amount AS fee_amount,
                ft.name AS fee_type_name 
            FROM 
                applications a
            INNER JOIN 
                insureds i ON a.insured_uid = i.insured_uid AND i.deleted_at IS NULL
            LEFT JOIN 
                contacts c ON i.contact_uid = c.contact_uid AND c.deleted_at IS NULL
            LEFT JOIN 
                addresses ba ON i.business_address_uid = ba.address_uid AND ba.deleted_at IS NULL
            LEFT JOIN 
                policies pcy ON a.id = pcy.application_id AND pcy.deleted_at IS NULL
            INNER JOIN 
                latest_status s ON a.id = s.application_id AND s.rn = 1
            LEFT JOIN
                agencies ag ON a.agency_uid = ag.agency_uid AND ag.deleted_at IS NULL
            LEFT JOIN
                carriers car ON pcy.carrier_uid = car.carrier_uid AND car.deleted_at IS NULL
            LEFT JOIN
                lines_of_business lob ON pcy.line_of_business_uid = lob.line_of_business_uid AND lob.deleted_at IS NULL
            LEFT JOIN
                policy_intermediaries pi ON pcy.policy_uid = pi.policy_uid AND pi.deleted_at IS NULL
            LEFT JOIN
                intermediaries intm ON pi.intermediary_uid = intm.intermediary_uid AND intm.deleted_at IS NULL
            LEFT JOIN 
                policy_fees pf ON pcy.policy_uid = pf.policy_uid AND pf.deleted_at IS NULL
            LEFT JOIN 
                fees f ON pf.fee_id = f.id AND f.deleted_at IS NULL
            LEFT JOIN 
                fee_types ft ON f.fee_type_id = ft.id AND ft.deleted_at IS NULL
            WHERE 
                a.application_uid = :application_uid
                AND a.deleted_at IS NULL
                AND EXISTS (SELECT 1 FROM application_statuses WHERE application_uid = a.application_uid)
        """

        result = self.db.execute(
            text(query_applications), {"application_uid": applicationuid}
        )
        applications = result.mappings().fetchall()

        if not applications:
            raise HTTPException(status_code=404, detail="Application not found")

        # Query to get quote details
        query_quote: str = """
            SELECT
                a.id, 
                a.application_uid, 
                qt.quote_uid,
                qt.quote_id,
                qt.external_identifiers,
                qt.apr,
                qt.interest_rate,
                qt.finance_charge,
                qt.fee,
                qt.due_at_signing,
                qt.amount_financed,
                qt.payment_amount,
                qt.number_of_payments,
                qt.first_payment_due,
                qt.quote_url,
                qt.status AS quote_status,
                p.provider_uid,
                p.name AS provider_name
            FROM
                quotes qt
            LEFT JOIN 
                providers p ON qt.provider_uid = p.provider_uid AND p.deleted_at IS NULL
            WHERE 
                a.application_uid = :application_uid 
                AND qt.deleted_at IS NULL
        """

        quote_result = self.db.execute(
            text(query_quote), {"application_uid": applicationuid}
        )
        quotes_data = quote_result.mappings().fetchall()


        # fetching the files of quote accepted
        accepted_quotes = (
            self.db.query(AcceptedQuote)
            .filter(AcceptedQuote.application_uid == applications[0].application_uid)
            .all()
        )

        # Initialize file list
        file_list = []
        for accepted_quote in accepted_quotes:
            filename = f"FinanceAgreement_{accepted_quote.quote_uid}_signed.pdf"
            presigned_url = await generate_presigned_url(filename)

            file_list.append(
                AdminFileIdDTO(
                    name=filename,
                    file_type="Signed PFA",
                    created_at=accepted_quote.created_at,
                    url=presigned_url,
                )
            )

        else:
            presigned_url = None
            file_dto = None

        # get all the file uploaded
        url = "/applications/" + applications[0].application_uid + "/files"

        response = self.api.make_request("GET", url)
        if response.status_code == 200:
            files_data = response.json()

            # Append all files from the response to file_list
            for file in files_data["files"]:
                file_dto = AdminFileIdDTO(
                    id=file["id"],
                    name=file["name"],
                    file_type=file["type"],
                    created_at=file["createdAt"],
                    url=await generate_presigned_url(file["name"]),
                )
                file_list.append(file_dto)


        policies = []
        quotes = []

        # Handling policies and fees
        for app in applications:
            if app.policy_uid and not any(
                p.policy_uid == app.policy_uid for p in policies
            ):
                carrier = (
                    AdminCarrierIdDTO(uid=app.carrier_uid, name=app.carrier_name)
                    if app.carrier_uid
                    else None
                )
                line_of_business = (
                    AdminLineOfBusinessIdDTO(
                        uid=app.line_of_business_uid, name=app.line_of_business_name
                    )
                    if app.line_of_business_uid
                    else None
                )
                intermediary = (
                    AdminIntermediaryIdDTO(
                        uid=app.intermediary_uid, name=app.intermediary_name
                    )
                    if app.intermediary_uid
                    else None
                )

                fees = [
                    AdminFeeDTO(fee_type_name=f.fee_type_name, fee_amount=f.fee_amount)
                    for f in applications
                    if f.policy_uid == app.policy_uid
                ]

                policy = AdminPolicyIdDTO(
                    policy_uid=app.policy_uid,
                    policy_number=app.policy_number,
                    line_of_business=line_of_business,
                    intermediary=intermediary,
                    effective_date=app.effective_date,
                    expiration_date=app.expiration_date,
                    carrier=carrier,
                    premium=app.premium,
                    minimum_earned_percent=app.minimum_earned_percent,
                    policy_term=app.policy_term,
                    policy_term_unit=app.policy_term_unit,
                    has_short_rate_terms=app.has_short_rate_terms,
                    days_to_cancel=app.days_to_cancel,
                    has_filings=app.has_filings,
                    auditable_policy=app.auditable_policy,
                    created_at=app.created_at,
                    updated_at=app.updated_at,
                    fees=fees,
                )
                policies.append(policy)

        # Handling quotes
        for q in quotes_data:
            if q.quote_uid and not any(qt.quote_uid == q.quote_uid for qt in quotes):
                quote = AdminQuoteIdDTO(
                    quote_uid=q.quote_uid,
                    quote_id=q.quote_id,
                    provider=AdminProviderIdDTO(
                        uid=q.provider_uid, name=q.provider_name
                    ),
                    external_identifiers=q.external_identifiers,
                    apr=q.apr,
                    interest_rate=q.interest_rate,
                    finance_charge=q.finance_charge,
                    fee=q.fee,
                    due_at_signing=q.due_at_signing,
                    amount_financed=q.amount_financed,
                    payment_amount=q.payment_amount,
                    number_of_payments=q.number_of_payments,
                    first_payment_due=q.first_payment_due,
                    quote_url=q.quote_url,
                    status=q.quote_status,
                )
                quotes.append(quote)

        endorsements = self.get_endorsements_by_application_id(application_id)


        # Handling insured details
        insured = AdminInsuredIdDTO(
            insured_uid=applications[0].insured_uid,
            name=applications[0].insured_name,
            dba=applications[0].insured_dba,
            business_address_uid=applications[0].business_address_uid,
            contact_uid=applications[0].contact_uid,
            contact_name=applications[0].contact_name,
            contact_email=applications[0].contact_email,
            contact_phone=applications[0].contact_phone,
            contact_fax=applications[0].contact_fax,
            business_address=AdminAddressIdDTO(
                address1=applications[0].business_address1,
                address2=applications[0].business_address2,
                zip=applications[0].business_zip,
                city=applications[0].business_city,
                state=applications[0].business_state,
                country=applications[0].business_country,
            ),
        )

        # Create the AdminApplicationDTO
        response_dto = AdminApplicationDTO(
            id=applications[0].application_id,
            application_uid=applications[0].application_uid,
            version_id=applications[0].version_id,
            custom_guid=applications[0].custom_guid,
            application_type=applications[0].application_type,
            agency_uid=applications[0].agency_uid,
            agency_name=applications[0].agency_name,
            insured_uid=applications[0].insured_uid,
            abandoned=applications[0].abandoned,
            broker_signature_email=applications[0].broker_signature_email,
            insured_signature_email=applications[0].insured_signature_email,
            broker_email=applications[0].broker_email,
            created_at=applications[0].application_created_at,
            updated_at=applications[0].application_updated_at,
            deleted_at=applications[0].application_deleted_at,
            insured=insured,
            policies=policies,
            quotes=quotes,
            file=file_list,
            endorsements=endorsements,
            application_status=applications[0].application_status,
            status_created_at=applications[0].status_created_at,
            status_updated_at=applications[0].status_updated_at,
        )

        return response_dto
    
    

