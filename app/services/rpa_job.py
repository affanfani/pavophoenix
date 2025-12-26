import json
import ast
from sqlalchemy.orm import Session
from app.models.application.quote import Quote
from app.models.application.application import Application
from app.models.application.application_status import ApplicationStatus
from app.models.application.application_payment_fees import ApplicationPaymentFees
from app.models.application.application_payment import ApplicationPayment
from app.models.application.policy import Policy
from app.models.provider.provider import Provider
from app.repository.rpa_job_repository import RpaJobRepository
from app.repository.application_repository import ApplicationRepository
from app.schemas.rpa.application_payment import PaymentRequestDTO
from app.utils.slack import Slack
from app.utils import logging
from app.utils.constants import Constants
from app.constants import constants

from datetime import datetime, date, timezone
from sqlalchemy import and_, func
import os

logger = logging.Logger(level=os.environ.get("ENV", "LOCAL"))

class RPAJOBS():
    def __init__(self, db: Session):
        self.db = db
        self.repo_rpa = RpaJobRepository(db)
        self.application_repo = ApplicationRepository(db)
    
    def _get_latest_version_subquery(self):
        """Get subquery for latest application versions"""
        return (
            self.db.query(
                Application.application_uid,
                func.max(Application.version_id).label("max_version_id"),
            )
            .group_by(Application.application_uid)
            .subquery()
        )
    
    def _get_latest_status_subquery(self):
        """Get subquery for latest application statuses"""
        return (
            self.db.query(
                ApplicationStatus.id.label("status_id"),
                ApplicationStatus.application_id,
                ApplicationStatus.status,
                ApplicationStatus.created_at.label("status_created"),
                func.row_number().over(
                    partition_by=ApplicationStatus.application_id,
                    order_by=ApplicationStatus.created_at.desc()
                ).label("row_num"),
            )
            .subquery()
        )
    
    def _get_applications_with_latest_status(self, status_filter=None, select_columns=None):
        """Get applications with their latest status, optionally filtered by status"""
        latest_version_subquery = self._get_latest_version_subquery()
        latest_status_subquery = self._get_latest_status_subquery()
        
        # Default to selecting full Application model
        if select_columns is None:
            query = self.db.query(Application)
        else:
            query = self.db.query(*select_columns)
            
        query = query.join(
            latest_version_subquery,
            and_(
                Application.application_uid == latest_version_subquery.c.application_uid,
                Application.version_id == latest_version_subquery.c.max_version_id,
            )
        ).join(
            latest_status_subquery,
            and_(
                Application.id == latest_status_subquery.c.application_id,
                latest_status_subquery.c.row_num == 1,
            )
        )
        
        if status_filter:
            if isinstance(status_filter, list):
                query = query.filter(latest_status_subquery.c.status.in_(status_filter))
            else:
                query = query.filter(latest_status_subquery.c.status == status_filter)
        
        return query, latest_status_subquery

    async def rpa_quote_status_verify(self, quote_number: str, account_number: str):
        logs = []
        logger.info(f"Starting quote status verification for QuoteNumber: {quote_number}")
        
        # Query to find the record by QuoteNumber
        results = (
            self.db.query(Quote.quote_uid, Quote.external_identifiers)
            .filter(Quote.external_identifiers.like(f"%{quote_number}%"))
            .first()
        )

        if not results:
            warning_message = f"QuoteNumber {quote_number} not found."
            logger.warning(warning_message)
            logs.append(warning_message)
            return {"message": False, "details": "QuoteNumber not found.", "logs": logs}

        quote_uid, external_identifiers = results
        debug_message = f"Record in DB Quote UID: {quote_uid}, External Identifiers: {external_identifiers}"
        logger.debug(debug_message)
        logs.append(debug_message)

        # Parse the external_identifiers string into a dictionary
        external_data = eval(external_identifiers)

        if "AccountNumber" not in external_data or external_data["AccountNumber"] != account_number:
            # Update AccountNumber if it's missing or mismatched
            external_data["AccountNumber"] = account_number
            updated_external_identifiers = str(external_data)
            info_message = f"Updating AccountNumber to: {account_number}"
            logger.info(info_message)
            logs.append(info_message)

            # Perform the update in the database
            self.db.query(Quote).filter(Quote.quote_uid == quote_uid).update(
                {"external_identifiers": updated_external_identifiers}
            )
            self.db.commit()
            
            success_message = f"Successfully updated AccountNumber for Quote UID: {quote_uid}"
            logger.info(success_message)
            logs.append(success_message)
            return {"message": True, "details": "AccountNumber updated.", "logs": logs}

        no_update_message = f"No updates needed for Quote UID: {quote_uid}"
        logger.info(no_update_message)
        logs.append(no_update_message)
        return {"message": True, "details": "Record found, no update needed.", "logs": logs}


    async def rpa_application_status_verify(self, quote_number, account_status):
        logs = []
        logger.info(f"Starting application status verification for QuoteNumber: {quote_number}")

        # Map statuses from account to application
        Status_mapped = {
            "New": "activated",
            "Current": "activated",
            "Overdue": "latePayment",
            "Intent To Cancel": "intentToCancel",
        }

        # Fetch application_id using quote_number
        application_record = (
            self.db.query(Quote.application_id)
            .filter(Quote.external_identifiers.like(f"%{quote_number}%"))
            .first()
        )

        if not application_record:
            error_message = f"No application found for QuoteNumber: {quote_number}"
            logger.error(error_message)
            logs.append(error_message)
            return {"message": False, "details": "Application not found.", "logs": logs}

        application_id = application_record.application_id
        info_message = f"Retrieved Application ID: {application_id}"
        logger.info(info_message)
        logs.append(info_message)

        # Get the latest application status
        latest_application_status = (
            self.db.query(ApplicationStatus)
            .filter(ApplicationStatus.application_id == application_id)
            .order_by(ApplicationStatus.created_at.desc())
            .first()
        )

        if not latest_application_status:
            error_message = f"No application status found for Application ID: {application_id}"
            logger.error(error_message)
            logs.append(error_message)
            return {"message": False, "details": "Application status not found.", "logs": logs}

        debug_message = f"Application Status in DB: {latest_application_status.status}"
        logger.debug(debug_message)
        logs.append(debug_message)

        # Map and validate the provided account status
        mapped_status = Status_mapped.get(account_status)
        if not mapped_status:
            warning_message = (
                f"Unmapped account status '{account_status}' for QuoteNumber '{quote_number}', Application ID '{application_id}'."
            )
            logger.warning(warning_message)
            logs.append(warning_message)

            # Notify via Slack for unmapped statuses
            slack_util = Slack()
            slack_message = (
                f"Unmapped account status: '{account_status}' "
                f"for quote_number: '{quote_number}' and application_id: '{application_id}'."
            )
            slack_util.send_message(slack_message, "#rpa-job-alert")

            error_message = f"ERROR: Unmapped account status: {account_status}"
            logs.append(error_message)
            logger.error(error_message)
            return {"message": False, "details": "Unmapped account status.", "logs": logs}

        # Compare the mapped status with the latest application status
        if latest_application_status.status == mapped_status:
            success_message = (
                f"Account status matches the latest application status for Application ID: {application_id}"
            )
            logger.info(success_message)
            logs.append(success_message)
            return {"message": True, "details": "Status matches.", "logs": logs}

        # Log and update if there is a mismatch
        mismatch_message = (
            f"Mismatch detected. Updating Application ID: {application_id} with status: '{mapped_status}'"
        )
        logger.info(mismatch_message)
        logs.append(mismatch_message)

        # Insert a new application status in the database
        try:
            new_application_status = ApplicationStatus(
                application_id=application_id,
                status=mapped_status,
            )
            self.db.add(new_application_status)
            self.db.commit()

            update_message = (
                f"Updated database with new application status '{mapped_status}' for Application ID: {application_id}"
            )
            logger.info(update_message)
            logs.append(update_message)
            return {"message": True, "details": "Status updated.", "logs": logs}

        except Exception as e:
            error_message = f"An error occurred while updating status: {e}"
            logger.error(error_message)
            logs.append(error_message)
            self.db.rollback()
            return {"message": False, "details": "Failed to update status.", "logs": logs}


    async def rpa_application_payment_fee(self, quote_number: str, fee_data: PaymentRequestDTO):
        logs = []
        logger.info(f"Starting payment fee for QuoteNumber: {quote_number}")

        try:
            # Fetch the application_id associated with the quote number
            application_record = (
                self.db.query(Quote.application_id)
                .filter(Quote.external_identifiers.like(f"%{quote_number}%"))
                .first()
            )

            if not application_record:
                error_message = f"No application found for QuoteNumber: {quote_number}"
                logger.error(error_message)
                logs.append(error_message)
                return {"message": False, "details": "Application not found.", "logs": logs}

            application_id = application_record.application_id
            info_message = f"Retrieved Application ID: {application_id}"
            logger.info(info_message)
            logs.append(info_message)

            # Extract values from fee_data
            next_due_date = fee_data["Next Due Date"]
            late_fee_amount = float(fee_data["Late fees"])
            cancel_fee_amount = float(fee_data["Cancel Fees"])

            # Process each fee type
            for fee_type, fee_amount in [("late", late_fee_amount), ("cancel", cancel_fee_amount)]:
                if fee_amount > 0:
                    # Check if there’s an existing unpaid fee of the same type
                    existing_fee = self.db.query(ApplicationPaymentFees).filter(
                        and_(
                            ApplicationPaymentFees.application_id == application_id,
                            ApplicationPaymentFees.fee_type == fee_type,
                            ApplicationPaymentFees.paid == False,
                        )
                    ).first()

                    if not existing_fee:
                        # Insert a new fee record
                        new_fee = ApplicationPaymentFees(
                            application_id=application_id,
                            fee_type=fee_type,
                            amount=fee_amount,
                            next_due_date=next_due_date,
                            paid=False,
                        )
                        self.db.add(new_fee)
                        insert_message = f"Inserted new '{fee_type}' fee record with amount: {fee_amount}"
                        logger.info(insert_message)
                        logs.append(insert_message)
                    else:
                        no_new_record_message = f"'{fee_type}' fee already exists, no new record added."
                        logger.info(no_new_record_message)
                        logs.append(no_new_record_message)

                elif fee_amount == 0:
                    # Mark existing fee as paid if it exists
                    existing_fee = self.db.query(ApplicationPaymentFees).filter(
                        and_(
                            ApplicationPaymentFees.application_id == application_id,
                            ApplicationPaymentFees.fee_type == fee_type,
                            ApplicationPaymentFees.paid == False,
                        )
                    ).first()

                    if existing_fee:
                        existing_fee.paid = True
                        existing_fee.updated_at = datetime.now(timezone.utc)
                        paid_message = f"Updated '{fee_type}' fee status to paid."
                        logger.info(paid_message)
                        logs.append(paid_message)
                    else:
                        no_existing_record_message = f"No existing unpaid '{fee_type}' fee record found to mark as paid."
                        logger.warning(no_existing_record_message)
                        logs.append(no_existing_record_message)

            # Commit all changes
            self.db.commit()
            success_message = "Changes committed to the database."
            logger.info(success_message)
            logs.append(success_message)
            return {"message": True, "details": "Payment fees processed successfully.", "logs": logs}

        except Exception as e:
            error_message = f"An error occurred: {e}"
            logger.error(error_message)
            logs.append(error_message)
            self.db.rollback()
            return {"message": False, "details": "An error occurred during processing.", "logs": logs}

    # Get all account numbers
    async def get_all_account_numbers(self):
        try:
            # Only include FinancePro-integrated providers - JIRA ticket PAPI-703
            financepro_providers = [
                Constants.PROVIDER_STETSON,
                Constants.PROVIDER_AGILE, 
                Constants.PROVIDER_CAPITAL,
                Constants.PROVIDER_SIUPREM
            ]
            
            # Query to fetch non-None external_identifiers from FinancePro providers only
            account_records = (
                self.db.query(Quote.external_identifiers, Provider.short_name)
                .join(Provider, Quote.provider_uid == Provider.provider_uid)  
                .filter(
                    Quote.external_identifiers.isnot(None),
                    Provider.provider_uid.in_(financepro_providers)
                )
                .all()
            )

            extracted_account_numbers = []
            for record in account_records:
                external_id = record.external_identifiers

                # Ensure external_id is a string before parsing
                if isinstance(external_id, str):
                    try:
                        # Safely evaluate the string to a Python dict
                        parsed_external_id = ast.literal_eval(external_id)
                    except (SyntaxError, ValueError) as parse_err:
                        logger.error(f"Failed to parse external_identifiers: {external_id} - Error: {parse_err}")
                        continue  # Skip this record or handle as needed
                elif isinstance(external_id, dict):
                    parsed_external_id = external_id
                else:
                    logger.error(f"Unexpected type for external_identifiers: {type(external_id)} - Value: {external_id}")
                    continue  # Skip this record or handle as needed

                # Safely extract "AccountNumber"
                account_number = parsed_external_id.get("AccountNumber")
                account_record = {
                    "accountNumber": account_number,
                    "providerShortName": record.short_name,
                }
                if account_number:
                    extracted_account_numbers.append(account_record)

            return extracted_account_numbers

        except Exception as e:
            logger.error(f"Error in get_all_account_numbers: {e}", exc_info=True)
            return {"message": False, "details": "An error occurred while fetching account numbers."}
    
    # setting  application voided 

    async def set_application_voided(self):
        logs = []
        logger.info("Checking for applications to void after 35 days of creation")
        
        try:
            # Main query: Find applications that are older than 35 days and still in "created" or "quoteAccepted" status
            from datetime import timedelta
            void_date = datetime.today() - timedelta(days=35)
            
            # Only select the columns we need for voiding
            select_columns = [Application.id, Application.application_uid]
            query, latest_status_subquery = self._get_applications_with_latest_status(
                status_filter=["created", "quoteAccepted"],
                select_columns=select_columns
            )
            query = query.filter(Application.created_at <= void_date)

            # Fetch applications to be voided
            applications_to_void = query.all()

            if not applications_to_void:
                no_apps_message = "No applications to void at this time."
                logger.info(no_apps_message)
                logs.append(no_apps_message)
                return {"message": True, "details": no_apps_message, "logs": logs}

            found_message = f"Found {len(applications_to_void)} applications to void."
            logger.info(found_message)
            logs.append(found_message)

            # Create a new ApplicationStatus record for each application
            for application in applications_to_void:
                application_id = application.id

                new_application_status = ApplicationStatus(
                    application_id=application_id,
                    status="voided",
                )
                try:
                    self.db.add(new_application_status)
                    insert_message = f"Application ID {application_id} has been voided successfully."
                    logger.info(insert_message)
                    logs.append(insert_message)
                except Exception as e:
                    error_message = f"Failed to void Application ID {application_id}: {str(e)}"
                    logger.error(error_message)
                    logs.append(error_message)

            # Commit all changes
            self.db.commit()
            success_message = f"Successfully voided {len(applications_to_void)} applications."
            logger.info(success_message)
            logs.append(success_message)
            return {"message": True, "details": success_message, "logs": logs}

        except Exception as e:
            error_message = f"Error occurred while voiding applications: {str(e)}"
            logger.error(error_message)
            logs.append(error_message)
            self.db.rollback()
            return {"message": False, "details": "An error occurred during processing.", "logs": logs}

    async def analyze_applications_for_completion(self, dry_run=False):
        """Analyze applications for completion based on business criteria"""
        logs = []
        application_details = []
        
        # Initialize counters
        total_active = 0
        eligible_count = 0
        pending_payments_count = 0
        active_policies_count = 0
        completed_count = 0
        
        try:
            # Query for active applications using shared method
            query, _ = self._get_applications_with_latest_status("activated")
            active_applications = query.all()
            
            total_active = len(active_applications)
            logs.append(f"Found {total_active} active applications")
            
            for application in active_applications:
                app_detail = {
                    "id": application.id,
                    "application_uid": application.application_uid,
                    "status": "pending",
                    "reason": ""
                }
                
                # Check for pending payments
                pending_payments = (
                    self.db.query(ApplicationPayment)
                    .filter(
                        ApplicationPayment.application_id == application.id,
                        ApplicationPayment.payment_status == "pending"
                    )
                    .count()
                )
                
                if pending_payments > 0:
                    app_detail["status"] = "skipped"
                    app_detail["reason"] = f"Has {pending_payments} pending payments"
                    pending_payments_count += 1
                    logs.append(f"Application {application.id}: {app_detail['reason']} - skipping")
                    application_details.append(app_detail)
                    continue
                
                # Check if all policies have expired
                today = date.today()
                active_policies = (
                    self.db.query(Policy)
                    .filter(
                        Policy.application_id == application.id,
                        Policy.expiration_date > today
                    )
                    .count()
                )
                
                if active_policies > 0:
                    app_detail["status"] = "skipped"
                    app_detail["reason"] = f"Has {active_policies} active policies"
                    active_policies_count += 1
                    logs.append(f"Application {application.id}: {app_detail['reason']} - skipping")
                    application_details.append(app_detail)
                    continue
                
                # Application is eligible for completion
                eligible_count += 1
                
                if dry_run:
                    app_detail["status"] = "eligible"
                    app_detail["reason"] = "Would be completed"
                    logs.append(f"Application {application.id}: Eligible for completion (DRY RUN)")
                else:
                    # Create new completed status
                    new_status = ApplicationStatus(
                        application_id=application.id,
                        status="completed"
                    )
                    self.db.add(new_status)
                    
                    # Update application with completion metadata
                    application.completed_at = datetime.now(timezone.utc)
                    application.completed_by = "RPA_AUTOMATION"
                    
                    completed_count += 1
                    app_detail["status"] = "completed"
                    app_detail["reason"] = "Successfully completed"
                    logs.append(f"Application {application.id}: Updated to Completed status")
                
                application_details.append(app_detail)
            
            if not dry_run and completed_count > 0:
                self.db.commit()
            
            summary = f"DRY RUN: Processed {total_active} applications, {eligible_count} eligible for completion" if dry_run else f"Processed {total_active} applications, completed {completed_count}"
            
            return {
                "status": "success",
                "total_active": total_active,
                "eligible_count": eligible_count,
                "pending_payments_count": pending_payments_count,
                "active_policies_count": active_policies_count,
                "completed_count": completed_count,
                "logs": logs,
                "summary": summary,
                "application_details": application_details,
                "timestamp": datetime.now(timezone.utc).isoformat()
            }
            
        except Exception as e:
            error_message = f"Error in application completion: {str(e)}"
            logger.error(error_message)
            logger.error(f"Traceback: {e.__traceback__}")
            self.db.rollback()
            
            return {
                "status": "error",
                "error": str(e),
                "logs": logs,
                "timestamp": datetime.now(timezone.utc).isoformat()
            }
    
    async def check_applications_for_completion(self):
        """Check which applications are eligible for completion without making changes"""
        return await self.analyze_applications_for_completion(dry_run=True)
    
    async def set_applications_completed(self):
        """Actually update eligible applications to completed status"""
        return await self.analyze_applications_for_completion(dry_run=False)

    
    async def sync_firstlink_application_statuses(self):
        """
        Synchronizes the application statuses with FirstLink.

        This method retrieves a list of active FirstLink applications and processes each account.
        It fetches the `AccountNumber` from the external identifiers and updates the application status 
        using the `account_number`. If any error occurs during the status update process, an error message 
        is logged, and the error is appended to the logs.

        The method logs important events, such as the start of the service and the completion of updates.

        Args:
            None

        Returns:
            None

        Raises:
            Exception: If there is an issue calling the FirstLink service, the error will be logged and added to the logs.
        """    
        logger.info("Service: sync_firstlink_application_statuses")
        
        firstlink_applications = self.repo_rpa.get_active_firstlink_applications()
        logger.info(
            "FirstLink applications fetched",
            extra={"count": len(firstlink_applications)}
        )
        logs = []
        
        for account in firstlink_applications:
            logger.info(
                "Processing application",
                extra={
                    "application_id": account.application_id,
                    "external_identifiers": account.external_identifiers
                }
            )

            external_ids = self.get_external_identifiers(account)            
            account_number = external_ids.get("AccountNumber")

            if account_number: 
                logger.info(
                    constants.LOGGER_INFO_FIRSTLINK_SERVICE,
                    extra={"Account_number": account_number}
                ) 
                
                try:
                    logger.info(
                        "LINAAAA is in the try",
                        extra={
                            "application_id": account.application_id, 
                            "account_number": account_number
                        }
                    ) 
                    account_details = await self.application_repo.update_application_status_from_firstlink(account.application_id, account_number)  
                    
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
                    logs.append(f"Error with account number {account_number}: {str(e)}")
                    
        return {"message": "Sync job completed", "logs": logs}    
                        
    def get_external_identifiers(self, account) -> dict:
        """
        Returns the external_identifiers as a dictionary.
        If the text is invalid or null, returns an empty dictionary.
        """
        try:
            logger.info(
                "Service: get_external_identifiers",
                extra={
                    "external_identifiers": account.external_identifiers 
                }
            ) 
            return ast.literal_eval(account.external_identifiers or "{}")
        except (ValueError, SyntaxError):
            return {}