import os
import ast
from datetime import datetime, timezone, timedelta
from typing import Optional
from fastapi import HTTPException
import ast

import pytz
from urllib.parse import urlparse, unquote

from sqlalchemy import update, text, desc
from sqlalchemy.orm import Session

from ..models.application.application import Application
from app.models.application.application_status import ApplicationStatus
from app.models.accepted_quotes import AcceptedQuote
from app.models.provider.provider import Provider
from app.models.application.endorsement import Endorsement
from app.models.application.quote import Quote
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
from app.utils.aws import generate_presigned_url
from app.services.providers.firstlink import FirstLinkService
import app.services.providers.firstlink as fl
from app.core.log import logger
from app.constants import constants


class ApplicationRepository:
    def __init__(self, db: Session):
        self.db = db
        
        provider_obj = self.db.query(Provider).filter(
            Provider.provider_uid == constants.FIRSTLINK_PROVIDER_UID
        ).first()

        self.firstlink_service = FirstLinkService(db, provider_obj)


    async def get_last_version_application_id(self, application_uid: str) -> Optional[dict]:
        """
        Retrieves the latest version record for a given application UID.

        Args:
            application_uid (str): The unique identifier of the application.

        Returns:
            Optional[dict]: A dictionary containing the fields `id`, `application_uid`, and `version_id` 
                            of the latest version of the application if found; otherwise, None.

        Notes:
            - The query orders the records by `created_at` in descending order to get the most recent entry.
            - This method assumes `created_at` is a timestamp column in the `applications` table.
        """
        query_last_version: str = """
            SELECT id, application_uid, version_id 
            FROM applications
            WHERE application_uid = :application_uid
            ORDER BY created_at DESC
            LIMIT 1;    
        """
        result = self.db.execute(
            text(query_last_version), {"application_uid": application_uid}
        )
        row = result.mappings().first()

        return dict(row) if row else None
    
            
    async def get_application_uid(self, application_uid: str) -> AdminApplicationDTO:
        """
        Retrieves detailed information about an application by its UID, including its latest version,
        associated policies, quotes, files, endorsements, insured details, and status.

        Args:
            application_uid (str): The unique identifier of the application to retrieve.

        Returns:
            AdminApplicationDTO: A data transfer object containing comprehensive details of the application,
                                including metadata, insured info, policies, quotes, uploaded files, endorsements,
                                and current application status.

        Raises:
            HTTPException: 
                - 404 if no application matching the provided UID is found.
                - 500 for other unexpected errors during database or external calls.

        Details:
            - Fetches the latest version of the application using the application UID.
            - Retrieves application, policy, insured, agency, carrier, intermediary, and fee details.
            - Retrieves quotes and their associated providers.
            - Retrieves signed finance agreements (accepted quotes) and other application files with presigned URLs.
            - Aggregates policies and their associated fees.
            - Aggregates quotes related to the application.
            - Retrieves endorsements related to the application.
            - Constructs nested DTOs to organize and return all gathered data.

        Notes:
            - Uses SQL queries with multiple joins and common table expressions (CTEs) to fetch related data.
            - Generates presigned URLs asynchronously for files to allow secure access.
            - Relies on other service methods such as `get_application_files`, `get_endorsements_by_application_id`, and `generate_presigned_url`.
        """        
        last_version = await self.get_last_version_application_id(application_uid)
        if last_version:
            application_id = last_version["id"]
            version = last_version["version_id"]
            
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
                a.id = :application_id
                AND a.deleted_at IS NULL
                AND EXISTS (SELECT 1 FROM application_statuses WHERE application_uid = a.application_uid)
        """

        result = self.db.execute(
            text(query_applications), {"application_id": application_id}
        )
        applications = result.mappings().fetchall()

        if not applications:
            raise HTTPException(status_code=404, detail="Application not found")

        # Query to get quote details
        query_quote: str = """
            SELECT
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
                qt.endorsement_uid,
                p.provider_uid,
                p.name AS provider_name
            FROM
                quotes qt
            JOIN 
                providers p ON qt.provider_uid = p.provider_uid AND p.deleted_at IS NULL
            WHERE 
                qt.application_id = :application_id
                AND qt.deleted_at IS NULL
        """

        quote_result = self.db.execute(
            text(query_quote), {"application_id": application_id}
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

        try:
            # get all the file uploaded        
            files_data = await self.get_application_files(application_id)        

            # Append all files from the response to file_list
            for file in files_data["files"]:
                s3_key = file.get("url")
                if not s3_key:
                    continue

                # If it is a complete URL, we extract only the path
                if s3_key.startswith("http://") or s3_key.startswith("https://"): 
                    parsed_url = urlparse(s3_key)
                    s3_key = parsed_url.path.lstrip("/")
                     
                # Decode special characters such as %20
                s3_key = unquote(s3_key)
                presigned_url = await generate_presigned_url(s3_key, created_at=file["createdAt"])
                
                file_dto = AdminFileIdDTO(
                    id=file["id"],
                    name=file["name"],
                    file_type=file["type"],
                    created_at=file["createdAt"],
                    url=presigned_url,
                )
                file_list.append(file_dto)
        except Exception as e:
            logger.error(f"Error getting application files: {e}")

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
            if not q or not q.provider_uid:
                logger.warning(f"Skipping quote because provider_uid is missing: {q}")
                continue
            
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
                    endorsement_uid=q.endorsement_uid,
                )
                quotes.append(quote)
                
            # If the provider is FirstLink, check whether you need 
            # to insert the new status in application_statuses
            provider_uid = getattr(q, "provider_uid", None)
            if not provider_uid:
                logger.error(f"Quote has no provider_uid: {q}")
                continue
            
            if provider_uid == constants.FIRSTLINK_PROVIDER_UID and q.quote_status == constants.ACCEPTED_QUOTE_STATUS:
                    
                external_ids = {}
                try:
                    external_ids = ast.literal_eval(q.external_identifiers)
                except (ValueError, SyntaxError):
                    logger.warning(
                        "Invalid external_identifiers format",
                        extra={"external_identifiers": q.external_identifiers}
                    )
                
                account_number = external_ids.get("AccountNumber")
                
                if account_number: 
                    logger.info(
                        constants.LOGGER_INFO_FIRSTLINK_SERVICE,
                        extra={"Account_number": account_number}
                    ) 
                    
                    try:
                        account_details = await self.update_application_status_from_firstlink(application_id, account_number)             
                        
                        logger.info(
                            constants.LOGGER_INFO_FIRSTLINK
                        )
                    except Exception as e:
                        logger.error(
                            "Error calling FirstLink service",
                            extra={
                                "account_number": account_number,
                                "error": str(e)
                            }
                        )
                             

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
    
    async def get_application_files(self, application_id: str):
        """
        Get all files for an application.
        
        Parameters:
        - application_uid: The UID of the application
        
        Returns:
        - A list of files associated with the application
        
        Raises:
        - HTTPException: If there's an error getting the files
        """ 
        # First, get the application ID from the application UID
        query = """
        SELECT id FROM applications
        WHERE id = :id
        """
        
        result = self.db.execute(text(query), {"id": application_id})
        application = result.fetchone()
        
        if not application:
            raise HTTPException(status_code=404, detail="Application not found")
        
        application_id = application[0]
        # Get all files for the application
        query = """
        SELECT * FROM application_files
        WHERE application_id = :application_id
        AND deleted_at is null
        """
        
        result = self.db.execute(text(query), {"application_id": application_id})
        files = result.mappings().fetchall()        
                
        # Generate presigned URLs for each file
        file_list = []
        for file in files:
            try:               
                                                                        
                file_dto = {
                    "id": file.id,
                    "name": file.name,
                    "type": file.type,
                    "createdAt": file.created_at,
                    "url": file.url
                }
                
                file_list.append(file_dto)
            except Exception as e:
                logger.error(f"Error generating presigned URL for {file.url}, : {e}")
        
        return {"files": file_list}

    def get_endorsements_by_application_id(self, application_id: int) -> list[AdminEndorsementIdDTO]:
        """
        Retrieves a list of endorsements related to a specific application by its ID,
        including associated policies, fees, carriers, lines of business, intermediaries, 
        and payment details.

        Args:
            application_id (int): The database ID of the application for which endorsements are fetched.

        Returns:
            list[AdminEndorsementIdDTO]: A list of endorsement DTOs containing detailed information about each endorsement,
                                        including nested fees and related policy metadata.

        Details:
            - Uses a SQL query joining multiple tables such as endorsements, endorsement_policies, fees, policies,
            carriers, lines_of_business, intermediaries, and application_payments to gather comprehensive data.
            - Aggregates fee information related to each endorsement policy.
            - Avoids duplication by mapping endorsement UIDs and appending fees accordingly.
            - Returns an empty list if no endorsements exist for the given application.

        Notes:
            - Assumes all joined tables exclude logically deleted records (`deleted_at IS NULL`).
            - Maps database rows into structured AdminEndorsementIdDTO objects with nested AdminFeeDTO lists.
        """
        query = """ 
            SELECT
                e.endorsement_uid,
                ep.id AS endorsement_policy_id, 
                ep.policy_uid,
                ep.effective_date,
                ep.premium,
                ep.created_at AS endorsement_created_at,
                ep.updated_at AS endorsement_updated_at,
                f.amount AS fee_amount,
                ft.name AS fee_type_name,
                q.external_identifiers,
                -- From policies
                p.policy_number,
                p.expiration_date,
                p.minimum_earned_percent,
                p.days_to_cancel,
                p.auditable_policy,
                p.has_filings,
                p.has_short_rate_terms,
                p.carrier_uid,
                p.line_of_business_uid,
                -- From carriers
                c.carrier_uid AS carrier_uid,
                c.name AS carrier_name,
                -- From lines_of_business
                lob.line_of_business_uid AS line_of_business_uid,
                lob.name AS line_of_business_name,
                -- From intermediaries via policy_intermediaries
                i.intermediary_uid AS intermediary_uid,
                i.name AS intermediary_name,
                ap.payment_amount AS down_payment
            FROM endorsements e
            LEFT JOIN endorsement_policies ep ON e.endorsement_uid = ep.endorsement_uid AND ep.deleted_at IS NULL
            LEFT JOIN endorsement_policy_fees epf ON ep.id = epf.endorsement_policy_id AND epf.deleted_at IS NULL
            LEFT JOIN fees f ON epf.fee_id = f.id AND f.deleted_at IS NULL
            LEFT JOIN fee_types ft ON f.fee_type_id = ft.id AND ft.deleted_at IS NULL
            -- Join with policies
            LEFT JOIN policies p ON ep.policy_uid = p.policy_uid AND p.deleted_at IS NULL
            -- Join with carriers
            LEFT JOIN carriers c ON p.carrier_uid = c.carrier_uid AND c.deleted_at IS NULL
            -- Join with line_of_business
            LEFT JOIN lines_of_business lob ON p.line_of_business_uid = lob.line_of_business_uid AND lob.deleted_at IS NULL
            -- Join with policy_intermediaries and intermediaries
            LEFT JOIN policy_intermediaries pi ON p.policy_uid = pi.policy_uid AND pi.deleted_at IS NULL
            LEFT JOIN application_payments ap ON e.endorsement_uid = ap.endorsement_uid AND ap.deleted_at IS NULL
            LEFT JOIN intermediaries i ON pi.intermediary_uid = i.intermediary_uid AND i.deleted_at IS NULL
            LEFT JOIN phoenix.quotes q ON q.endorsement_uid = e.endorsement_uid  AND q.deleted_at IS NULL
            WHERE
                e.application_id = :application_id
                AND e.deleted_at IS NULL
        """

        result = self.db.execute(text(query), {"application_id": application_id})
        rows = result.mappings().fetchall()

        endorsements = []
        endorsement_map = {}

        for row in rows:
            uid = row.endorsement_uid
            
            raw_ext = row.external_identifiers

            if raw_ext:
                try:
                    ext_dict = ast.literal_eval(raw_ext)
                    quote_number = ext_dict.get("QuoteNumber")
                except Exception:
                    ext_dict = None
                    quote_number = None
            else:
                ext_dict = None
                quote_number = None

            
            if uid not in endorsement_map:
                endorsement = AdminEndorsementIdDTO(
                    endorsement_uid=uid,
                    policies=[],
                    policy_uid=row.policy_uid,
                    effective_date=row.effective_date,
                    premium=row.premium,
                    created_at=row.endorsement_created_at,
                    updated_at=row.endorsement_updated_at,
                    expiration_date=row.expiration_date,
                    minimum_earned_percent=row.minimum_earned_percent,
                    days_to_cancel=row.days_to_cancel,
                    auditable_policy=row.auditable_policy,
                    has_filings=row.has_filings,
                    has_short_rate_terms=row.has_short_rate_terms,
                    carrier_name=row.carrier_name,
                    line_of_business_name=row.line_of_business_name,
                    intermediary_name=row.intermediary_name,
                    fees=[],
                    down_payment=row.down_payment,
                    external_identifiers=ext_dict,
                    quote_number=quote_number,
                )
                endorsement_map[uid] = endorsement
                endorsements.append(endorsement)
            else:
                endorsement = endorsement_map[uid]    
                
            fees = []
            if row.fee_amount is not None and row.fee_type_name is not None:
                fees.append(AdminFeeDTO(fee_type_name=row.fee_type_name, fee_amount=row.fee_amount))

        
            policy = next((p for p in endorsement.policies if p.policy_uid == row.policy_uid), None)
            if not policy and row.policy_uid:
                policy = AdminPolicyIdDTO(
                    policy_uid=row.policy_uid,
                    policy_number=row.policy_number,
                    effective_date=row.effective_date,
                    expiration_date=row.expiration_date,
                    premium=row.premium,
                    minimum_earned_percent=row.minimum_earned_percent,
                    days_to_cancel=row.days_to_cancel,
                    auditable_policy=row.auditable_policy,
                    has_filings=row.has_filings,
                    has_short_rate_terms=row.has_short_rate_terms,
                    carrier=AdminCarrierIdDTO(uid=row.carrier_uid, name=row.carrier_name) if row.carrier_uid else None,
                    line_of_business=AdminLineOfBusinessIdDTO(uid=row.line_of_business_uid, name=row.line_of_business_name) if row.line_of_business_uid else None,
                    intermediary=AdminIntermediaryIdDTO(uid=row.intermediary_uid, name=row.intermediary_name) if row.intermediary_uid else None,
                    fees=fees,
                    policy_term=0,
                    policy_term_unit="",
                    created_at=row.endorsement_created_at,
                    updated_at=row.endorsement_updated_at,
                )
                endorsement.policies.append(policy)
            elif policy:
                policy.fees.extend(fees)


        return endorsements
    
    async def delete_application_endorsement(self, endorsement_uid):
        """
        Delete an endorsement and its associated quotes.

        This service method logs the deletion request and delegates
        the deletion operation to the repository layer.

        Args:
            endorsement_uid (str): The unique identifier of the endorsement to delete.

        Returns:
            The deleted endorsement object returned by the repository.
        """
        logger.info(
            "delete_application_endorsement", 
            extra={"endorsement_uid": endorsement_uid}
        )
        now = datetime.now(timezone.utc)
               
        endorsement = self.db.query(Endorsement).filter(
            Endorsement.endorsement_uid == endorsement_uid,
            Endorsement.deleted_at.is_(None)
        ).first()
        

        if not endorsement:
            raise HTTPException(status_code=404, detail="Endorsement not found")
        
        endorsement.deleted_at = now

        quotes = (
            self.db.query(Quote)
            .filter(Quote.endorsement_uid == endorsement_uid)
            .all()
        )

        for q in quotes:
            q.deleted_at = now

        self.db.commit()

        return endorsement
    
    
    def get_last_application_status(self, application_id: int):
        """
        Get the latest status of the application according to created_at..
        """
        last_status = (
            self.db.query(ApplicationStatus)
            .filter(ApplicationStatus.application_id == application_id)
            .order_by(desc(ApplicationStatus.created_at))
            .first()
        )
        return last_status

    async def update_application_status_from_firstlink(self, application_id: int, account_number):
        """
        Get the FirstLink status and insert it as a new record in application_statuses.
        """
        
        last_status = self.get_last_application_status(application_id)

        # Get new status from FirstLinkService
        account_details = await self.firstlink_service.get_account_details(account_number=account_number)
        
        if not account_details:
            logger.error(f"Account details could not be obtained. {account_number}")
            return None
        
        primary_status = account_details.get("primary_status") 
        secondary_status = account_details.get("secondary_status") 
        loan_next_due_date = account_details.get("next_payment_due_date") 
        
        if not primary_status:
            logger.error(f"There is no status in account_details for the account. {account_number}")
            return None
        
        if isinstance(loan_next_due_date, datetime):
            loan_next_due_date = loan_next_due_date.date()
            
        new_status = None 
        yesterday = datetime.now(timezone.utc).date() - timedelta(days=1) 

        if (
            primary_status in { 
                constants.CURRENT_PRIMARY_STATUS,
                constants.CANCELLED_PRIMARY_STATUS,
                constants.NOITC_PRIMARY_STATUS,
            }    
            and secondary_status == constants.FLATTED_SECONDARY_STATUS
        ):            
            new_status = "flat_cancelled"

        # 2. NOITC / Active
        elif (
            primary_status == constants.NOITC_PRIMARY_STATUS
            and secondary_status == constants.ACTIVE_SECONDARY_STATUS
        ):              
            new_status = "intentToCancel"

        # 3. Cancelled / Active
        elif (
            primary_status == constants.CANCELLED_PRIMARY_STATUS
            and secondary_status == constants.ACTIVE_SECONDARY_STATUS
        ):            
            new_status = "canceledForNonPayment"

        # 4. Cancelled / Closed
        elif (
            primary_status == constants.CANCELLED_PRIMARY_STATUS
            and secondary_status == constants.CLOSED_SECONDARY_STATUS
        ):            
            new_status = "canceledForNonPayment"

        # 5. Current / Closed
        elif (
            primary_status == constants.CURRENT_PRIMARY_STATUS
            and secondary_status == constants.CLOSED_SECONDARY_STATUS
        ):            
            new_status = "completed"

        # 6. Current / Active + overdue
        elif (
            primary_status == constants.CURRENT_PRIMARY_STATUS
            and secondary_status == constants.ACTIVE_SECONDARY_STATUS
            and loan_next_due_date
            and loan_next_due_date <= yesterday
        ):
            new_status = "latePayment"
        
            
        if not new_status:
            logger.info(
                f"No status change required. Primary={primary_status}, Secondary={secondary_status}"
            )
            return None
        
        if last_status and last_status.status == new_status:
            logger.info(f"Status '{new_status}' already exists. Skipping insert.")
            return None

        logger.info(f"New status from FirstLink resolved: {new_status}")

        new_status_record = ApplicationStatus(
            application_id=application_id,
            status=new_status,
            created_at=datetime.now(timezone.utc)
        )
        self.db.add(new_status_record)
        self.db.commit()
        self.db.refresh(new_status_record)

        logger.info(f"Status updated in DB: {new_status_record}")
        return new_status_record

