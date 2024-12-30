from sqlalchemy.orm import Session
from app.models.application.quote import Quote
from app.models.application.application_status import ApplicationStatus
from app.models.application.application_payment_fees import ApplicationPaymentFees
from app.schemas.rpa.application_payment import PaymentRequestDTO
from app.utils.slack import Slack
from app.utils import logging
from datetime import datetime
from sqlalchemy import and_
import os

logger = logging.Logger(level=os.environ.get("ENV", "LOCAL"))

class RPAJOBS():
    def __init__(self, db: Session):
        self.db = db

    async def rpa_quote_status_verify(self, quote_number: str, account_number: str):
        logger.info(f"Starting quote status verification for QuoteNumber: {quote_number}")
        # Query to find the record by QuoteNumber
        results = (
            self.db.query(Quote.quote_uid, Quote.external_identifiers)
            .filter(Quote.external_identifiers.like(f"%{quote_number}%"))
            .first()
        )

        if not results:
            logger.warning(f"QuoteNumber {quote_number} not found.")
            return {"message": False, "details": "QuoteNumber not found."}

        quote_uid, external_identifiers = results
        logger.debug(f"Record in DB Quote UID: {quote_uid}, External Identifiers: {external_identifiers}")

        # Parse the external_identifiers string into a dictionary
        external_data = eval(external_identifiers)

        if "AccountNumber" not in external_data or external_data["AccountNumber"] != account_number:
            # Update AccountNumber if it's missing or mismatched
            external_data["AccountNumber"] = account_number
            updated_external_identifiers = str(external_data)
            logger.info(f"Updating AccountNumber to: {account_number}")

            # Perform the update in the database
            self.db.query(Quote).filter(Quote.quote_uid == quote_uid).update(
                {"external_identifiers": updated_external_identifiers}
            )
            self.db.commit()
            
            logger.info(f"Successfully updated AccountNumber for Quote UID: {quote_uid}")
            return {"message": True, "details": "AccountNumber updated."}

        logger.info(f"No updates needed for Quote UID: {quote_uid}")
        return {"message": True, "details": "Record found, no update needed."}


    async def rpa_application_status_verify(self, quote_number, account_status):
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
            logger.error(f"No application found for QuoteNumber: {quote_number}")
            return False

        application_id = application_record.application_id
        logger.info(f"Retrieved Application ID: {application_id}")

        # Get the latest application status
        latest_application_status = (
            self.db.query(ApplicationStatus)
            .filter(ApplicationStatus.application_id == application_id)
            .order_by(ApplicationStatus.created_at.desc())
            .first()
        )

        if not latest_application_status:
            logger.error(f"No application status found for Application ID: {application_id}")
            return False

        logger.debug(f"Application Status in DB: {latest_application_status.status}")

        # Map and validate the provided account status
        mapped_status = Status_mapped.get(account_status)
        if not mapped_status:
            logger.warning(
                f"Unmapped account status '{account_status}' for QuoteNumber '{quote_number}', Application ID '{application_id}'."
            )
            # Notify via Slack for unmapped statuses
            slack_util = Slack()
            slack_message = (
                f"Unmapped account status: '{account_status}' "
                f"for quote_number: '{quote_number}' and application_id: '{application_id}'."
            )
            slack_util.send_message(slack_message, "#rpa-job-alert")

            print(f"ERROR: Unmapped account status: {account_status}")
            return False

        # Compare the mapped status with the latest application status
        if latest_application_status.status == mapped_status:
            logger.info(f"Account status matches the latest application status for Application ID: {application_id}")
            return True

        # Log and update if there is a mismatch
        logger.info(
            f"Mismatch detected. Updating Application ID: {application_id} with status: '{mapped_status}'"
        )

        # Insert a new application status in the database
        new_application_status = ApplicationStatus(
            application_id=application_id,
            status=mapped_status,
        )
        self.db.add(new_application_status)
        self.db.commit()

        logger.info(f"Updated database with new application status '{mapped_status}' for Application ID: {application_id}")
        return False


    async def rpa_application_payment_fee(self, quote_number: str, fee_data: PaymentRequestDTO):
        logger.info(f"Starting payment fee for QuoteNumber: {quote_number}")
        try:
            # Fetch the application_id associated with the quote number
            application_record = (
                self.db.query(Quote.application_id)
                .filter(Quote.external_identifiers.like(f"%{quote_number}%"))
                .first()
            )

            if not application_record:
                logger.error(f"No application found for QuoteNumber: {quote_number}")
                return False

            application_id = application_record.application_id
            logger.info(f"Retrieved Application ID: {application_id}")

            # Extract values from fee_data
            next_due_date = fee_data.next_due_date
            late_fee_amount = fee_data.late_fees 
            cancel_fee_amount = fee_data.cancel_fees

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
                        logger.info(f"Inserted new '{fee_type}' fee record.")
                    else:
                        logger.info(f"'{fee_type}' fee already exists, no new record added.")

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
                        existing_fee.updated_at = datetime.utcnow()
                        logger.info(f"Updated '{fee_type}' fee status to paid.")
                    else:
                        logger.warning(f"No existing unpaid '{fee_type}' fee record found to mark as paid.")

            # Commit all changes
            self.db.commit()
            logger.info("Changes committed to the database.")
            return True

        except Exception as e:
            logger.error(f"An error occurred: {e}")
            self.db.rollback()
            return False