import os
import base64
import requests
import time
from sqlalchemy.orm import Session
from sqlalchemy import update, or_, and_
from datetime import datetime

from app.models.application.application_status import ApplicationStatus
from app.models.application.application_payment_fees import ApplicationPaymentFees
from app.models.application.fee import Fee
from app.models.application.quote import Quote
from app.models.application.application_payment import ApplicationPayment
from app.models.provider.provider import Provider


from app.utils.logging import Logger
from app.utils.slack import Slack
from app.utils.constants import Constants
from app.utils.epay_api import EPayAPI

logger = Logger(level=os.environ.get("ENV", "LOCAL"))


class RpaJobApi:
    def __init__(self, db: Session, provider_short_name = None, log_import = False):
        self.slack_util = Slack()
        self.db = db
        self.log_import = log_import
        self.base_url = 'https://secure.financepro.net/financepro/api/v1/accounts/'
        self.provider_short_name = provider_short_name
        self.username = os.getenv(f"PROVIDERS_{self.provider_short_name}_login_name".upper())
        self.password = os.getenv(f"PROVIDERS_{self.provider_short_name}_password".upper())
        self.importer_key = os.getenv(f"PROVIDERS_{self.provider_short_name}_key".upper())

    async def FinancePro_auth_headers(self):
        credentials = f"{self.username}:{self.password or ''}".encode("utf-8")
        encoded_credentials = base64.b64encode(credentials).decode("utf-8")

        headers = {
            "Authorization": f"Basic {encoded_credentials}",
            "VND.financepro.importerkey": self.importer_key,
        }

        if self.log_import:
            headers["VND.financepro.logimport"] = "true"

        print("Auth Headers: ", headers)

        return headers
    
    async def epay_auth_headers(self):
        headers = None
        key = "EPAY_" + self.provider_short_name.upper() + "_KEY"
        self.impersonationKey = os.environ.get(key)
        headers = {
            "impersonationAccountKey": self.impersonationKey
        }
        
        return headers
    
    async def fetch_account_details(self, account_number):
        try:
            headers = await self.FinancePro_auth_headers()
            url = f"{self.base_url}{account_number}"
            response = requests.get(url, headers=headers)
            response.raise_for_status()
            return response.json()

        except Exception as e:
            logger.error(f"Error fetching account details: {e}")
            return None
    
    """
    async def rpa_account_number(self, quote_number, account_number):
        logs = []
        logger.info(f"Starting checking Account Number verification for QuoteNumber: {quote_number}")
        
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
    """
    
    async def rpa_account_status(self, account_number):
        logs = []
        logger.info(f"Starting application status verification for AccountNumber: {account_number}")

        # Map statuses from account to application
        Status_mapped = {
            "New": "activated",
            "Open": "activated",
            "Current": "activated",
            "Overdue": "latePayment",
            "IntentCancel": "intentToCancel",
            "FlatCancel": "canceled",
            "Cancel": "canceled",
        }
        
        # Fetch the application_id associated with the quote number
        application_record = (
                self.db.query(Quote.application_id)
                .filter(Quote.external_identifiers.like(f"%{account_number}%"))
                .first()
            )

        if not application_record:
            error_message = f"No application found for AccountNumber: {account_number}"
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

        application_status = latest_application_status.status
        debug_message = f"Application Status in DB: {latest_application_status.status}"
        logger.debug(debug_message)
        logs.append(debug_message)


        # get account details from the financepro
        account_details = await self.fetch_account_details(account_number)

        # current status of account on financepro
        account_status = account_details["curStatusCode"]
        
        # Map and validate the provided account status
        mapped_status = Status_mapped.get(account_status)
        debug_message = f"Account Status in FinancePro: {account_status}.  Mapped to {mapped_status}"
        logger.debug(debug_message)
        logs.append(debug_message)

        if account_status == "Open":
            next_payment_due_date = account_details["nextPaymentDueDate"]
            next_due_date = datetime.strptime(next_payment_due_date, "%m/%d/%Y %I:%M:%S %p")
            curr_amount_due = account_details["accountCalculations"]["totalCurrentAmountDue"]

            print(f"Next Payment Due Date: {next_payment_due_date}")
            print("Next Due Date: ", next_due_date)
            print("Current date: ", datetime.now())
            print("Current Amount Due: ", curr_amount_due)

            if next_due_date.date() < datetime.now().date() and curr_amount_due > 0:
                mapped_status = "latePayment"
                debug_message = f"New mapped status: {mapped_status}"
                logger.debug(debug_message)
                logs.append(debug_message)
        
        if not mapped_status:
            warning_message = (
            f"Unmapped account status '{account_status}' for AccountNumber '{account_number}', Application ID '{application_id}'."
        )
            logger.warning(warning_message)
            logs.append(warning_message)

            # Notify via Slack for unmapped statuses
            slack_message = (
                f"Unmapped account status: '{account_status}' "
                f"for Account Number: '{account_number}' and application_id: '{application_id}'."
            )
            self.slack_util.send_message(slack_message, "#rpa-job-alert")

            error_message = f"ERROR: Unmapped account status: {account_status}"
            logs.append(error_message)
            logger.error(error_message)
            return {"message": False, "details": "Unmapped account status.", "logs": logs}

        # Compare the mapped status with the application status
        if application_status == mapped_status:
            success_message = (
                f"Account status matches the application status for Application ID: {application_id}"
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

        self.slack_util.send_message(mismatch_message, "#rpa-job-alert")

        # Insert a new application status in the database
        try:
            new_application_status = ApplicationStatus(
                application_id=application_id,
                status=mapped_status,
                next_status_date = datetime.strptime(account_details["cancellationDate"], "%m/%d/%Y %I:%M:%S %p") if mapped_status == "intentToCancel" and account_details["cancellationDate"] else None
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
        
    
    async def rpa_account_payment_details(self, account_number):
        logs = []
        logger.info(f"Starting Application Payment Fee for AccountNumber: {account_number}")

        try:
            # Fetch the application_id associated with the quote number
            application_record = (
                self.db.query(Quote.application_id)
                .filter(Quote.external_identifiers.like(f"%{account_number}%"))
                .first()
            )

            if not application_record:
                error_message = f"No application found for AccountNumber: {account_number}"
                logger.error(error_message)
                logs.append(error_message)
                return {"message": False, "details": "Application not found.", "logs": logs}
            
            application_id = application_record.application_id
            info_message = f"Retrieved Application ID: {application_id}"
            logger.info(info_message)
            logs.append(info_message)

            # Extract values from fee_data
            account_details = await self.fetch_account_details(account_number=account_number)

            next_due_date = account_details["nextPaymentDueDate"]
            next_due_date = datetime.strptime(next_due_date, "%m/%d/%Y %I:%M:%S %p") 
            late_fee_amount = account_details["accountCalculations"]["lateChargesDue"]
            cancel_fee_amount = account_details["accountCalculations"]["cancelFeesDue"]

            fee_type_map = {"late_fee": 4, "cancel_fee": 5} 
            # Process each fee type
            for fee_type, fee_amount in [("late_fee", late_fee_amount), ("cancel_fee", cancel_fee_amount)]:
                fee_type_id = fee_type_map.get(fee_type)

                if fee_amount > 0:
                    # Check for an existing unpaid fee record of the same type
                    existing_fee = (
                        self.db.query(ApplicationPaymentFees)
                        .join(Fee, Fee.id == ApplicationPaymentFees.fee_id)
                        .filter(
                            ApplicationPaymentFees.application_id == application_id,
                            Fee.fee_type_id == fee_type_id,
                            ApplicationPaymentFees.paid == False,
                        )
                        .first()
                    )

                    if not existing_fee:
                        # Insert a new Fee record
                        new_fee = Fee(
                            fee_type_id=fee_type_id,
                            amount=fee_amount,
                        )
                        self.db.add(new_fee)
                        self.db.flush()

                        # Insert new ApplicationPaymentFee record
                        new_application_payment_fee = ApplicationPaymentFees(
                            application_id=application_id,
                            fee_id=new_fee.id,
                            next_due_date=next_due_date,
                            paid=False,
                        )
                        self.db.add(new_application_payment_fee)
                        self.db.commit()
                        logger.info(f"Inserted new '{fee_type}' fee record with amount: {fee_amount}")
                        logs.append(f"Inserted new '{fee_type}' fee record with amount: {fee_amount}")
                    else:
                        info_message = f"'{fee_type}' fee already exists, no new record added."
                        logger.info(info_message)
                        logs.append(info_message)

                elif fee_amount == 0:
                    # Check and mark an existing unpaid fee record as paid
                    existing_fee = (
                        self.db.query(ApplicationPaymentFees)
                        .join(Fee, Fee.id == ApplicationPaymentFees.fee_id)
                        .filter(
                            ApplicationPaymentFees.application_id == application_id,
                            Fee.fee_type_id == fee_type_id,
                            ApplicationPaymentFees.paid == False,
                        )
                        .first()
                    )

                    if existing_fee:
                        existing_fee.paid = True
                        existing_fee.updated_at = datetime.utcnow()
                        #self.db.commit()

                        info_message = f"Updated '{fee_type}' fee status to paid."
                        logger.info(info_message)
                        logs.append(info_message)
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
        

    async def rpa_account_job(self, account_number):
        logs = []
        logger.info(f"Starting rpa job for Provider {self.provider_short_name}.")

        try:
            #account_number_response = await self.rpa_account_number(quote_number, account_number)
            #time.sleep(3)
            application_status_response = await self.rpa_account_status(account_number)
            time.sleep(3)
            application_payment_fee_response = await self.rpa_account_payment_details(account_number)

            return {
                "application_status": application_status_response,
                "application_payment_fee": application_payment_fee_response
            }
        except Exception as e:
            error_message = f"An error occurred: {e}"
            logger.error(error_message)
            logs.append(error_message)
            self.db.rollback()
            return {"message": False, "details": "An error occurred during processing.", "logs": logs}


    async def rpa_payment_status(self):
        logs = []
        logger.info("Starting payment status verification for transactions.")
        logs.append("Starting payment status verification for transactions.")

        # Map statuses from account to application
        status_mapped = {
            "Sale": "Processed",
            "Void": "Declined",
        }
        
        # List of provider UIDs
        provider_uids = [Constants.PROVIDER_STETSON, Constants.PROVIDER_AGILE, Constants.PROVIDER_CAPITAL]

        # Fetch transaction IDs and payment statuses for the specified providers
        query = (
            self.db.query(ApplicationPayment.transaction_id, ApplicationPayment.payment_status)
            .join(Quote, ApplicationPayment.quote_uid == Quote.quote_uid)
            .join(Provider, Quote.provider_uid == Provider.provider_uid)
            .filter(Provider.provider_uid.in_(provider_uids))
        )

        result = self.db.execute(query)
        transaction_data = result.all()

        # Filter out specific transaction IDs and NULL values
        excluded_ids = {}
        transaction_data = [
            (tid, status) for tid, status in transaction_data
            if tid and tid not in excluded_ids
        ]

        if not transaction_data:
            warning_message = "No transactions found for the specified providers."
            logger.warning(warning_message)
            logs.append(warning_message)
            return {"message": False, "details": "No transactions found.", "logs": logs}

        debug_message = f"Fetched {len(transaction_data)} transactions for payment status verification."
        logger.info(debug_message)
        logs.append(debug_message)

        # Fetch payment status for each transaction ID
        epay_api = EPayAPI()
        for transaction_id, current_status in transaction_data:
            endpoint = f"/transactions/{transaction_id}"
            logger.info(f"Fetching payment status for transaction: {transaction_id}")
            logs.append(f"Fetching payment status for transaction: {transaction_id}")

            try:
                # Fetch payment status from the external API
                response = epay_api.make_request(method="GET", endpoint=endpoint)
                result = response.json()

                # Extract and process the latest event
                events = result.get("events", [])
                if events:
                    logger.info(f"Events for transaction: {transaction_id}")
                    logger.info(events)
                    logs.append(f"Events for transaction: {transaction_id}")
                    logs.append(events)
                    latest_event = max(events, key=lambda event: event['eventDate'])
                    event_status = latest_event["eventType"]
                    event_date_str = latest_event["eventDate"]

                    # Parse the eventDate string into a datetime object
                    event_date = datetime.fromisoformat(event_date_str)

                    mapped_status = status_mapped.get(event_status)
                    debug_message = f"Payment Status in Epay - Event: {event_status} / Mapped: {mapped_status} / Current Status: {current_status}"
                    logger.info(debug_message)
                    logs.append(debug_message)
                    # Update the payment_status and payment_status_date only if they differ
                    if mapped_status != current_status:
                        self.db.execute(
                            update(ApplicationPayment)
                            .where(ApplicationPayment.transaction_id == transaction_id)
                            .values(
                                payment_status=mapped_status,
                                payment_status_date=event_date,
                                updated_at=datetime.utcnow()
                            )
                        )
                        self.db.commit()

                        info_message = f"Updated payment status for transaction {transaction_id}: {mapped_status}"
                        logger.info(info_message)
                        logs.append(info_message)
                    else:
                        no_update_message = f"No update needed for transaction {transaction_id}. Status is already {mapped_status}"
                        logger.info(no_update_message)
                        logs.append(no_update_message)
                else:
                    debug_message = f"No events found for transaction: {transaction_id}"
                    logger.info(debug_message)
                    logs.append(debug_message)

            except Exception as e:
                error_message = f"Error fetching transaction {transaction_id}: {e}"
                logger.error(error_message)
                logs.append(error_message)
                self.db.rollback()

        success_message = "Payment status verification completed."
        logger.info(success_message)
        logs.append(success_message)
        return {"message": True, "details": "Payment status verification completed.", "logs": logs}
    
    async def rpa_payment_records(self):
        logs = []
        logger.info("Starting application payments verification for e-pay.")
        logs.append("Starting application payments verification for e-pay.")

        # Map statuses from account to application
        status_mapped = {
            "Sale": "Processed",
            "Reject": "Declined",
            "Void": "Declined",
        }

        payment_type_mapped = {
            "installment": "monthly_payment",
            "down": "down_payment",
        }

        payment_method_mapped = {
            "Visa": "cc",
            "MasterCard": "cc",
            "Ach": "ach",
            "Wire": "wire",
            "Cheque": "check"
        }

        try:
            epay_api = EPayAPI()
            header = await self.epay_auth_headers()
            print("Epay header: ", header)

            epay_response = await epay_api.make_request("GET", "/transactions", headers=header)

            print("Epay response: ", epay_response)
            
            response_data = epay_response.json()
            trans_ids = [t["id"] for t in response_data.get("transactions", []) if "id" in t]

            logs.append(f"Fetched {len(trans_ids)} transaction IDs for verification.")
            logger.info(f"Fetched {len(trans_ids)} transaction IDs for verification.")
        except Exception as e:
            error_msg = f"Failed to fetch transactions: {str(e)}"
            logger.error(error_msg)
            logs.append(error_msg)
            self.slack_util.send_message(error_msg, "#rpa-job-alert")
            return {"message": False, "details": error_msg, "logs": logs}

        for transaction_id in trans_ids:
            try:
                logs.append(f"Fetching transaction details for transaction_id: {transaction_id}")
                logger.info(f"Fetching transaction details for transaction_id: {transaction_id}")

                response = await epay_api.make_request("GET", f"/transactions/{transaction_id}", headers=header)

                response_by_id = response.json()

                epay_transaction = {
                    "transaction_id": response_by_id.get("id"),
                    "payment_method": payment_method_mapped.get(response_by_id.get("transactionType")),
                    "payment_amount": response_by_id.get("amount"),
                    "fees": response_by_id.get("fee"),
                    "payment_status": status_mapped.get(response_by_id["events"][0]["eventType"]) if response_by_id.get("events") else response_by_id["events"][0]["eventType"],
                    "payment_status_date": response_by_id["events"][0]["eventDate"] if response_by_id.get("events") else None,
                    "payment_type": payment_type_mapped.get(response_by_id["attributeValues"][0]["value"]) if response_by_id.get("attributeValues") else None,
                }
                account_number = response_by_id["attributeValues"][1]["value"] if response_by_id.get("attributeValues") and len(response_by_id["attributeValues"]) > 1 else None

                if response_by_id["events"][0]["eventType"] not in status_mapped:
                    msg = f"Unmapped account status: '{epay_transaction['payment_status']}' for Account Number: '{account_number}' and transaction_id: '{transaction_id}'."
                    logger.warning(msg)
                    logs.append(msg)
                    self.slack_util.send_message(msg, "#rpa-job-alert")

                try:
                    existing_payment = self.db.query(ApplicationPayment).filter_by(transaction_id=transaction_id).first()

                    if existing_payment:
                        updates_required = False
                        for key, new_val in epay_transaction.items():
                            if getattr(existing_payment, key) != new_val:
                                setattr(existing_payment, key, new_val)
                                updates_required = True

                        if updates_required:
                            self.db.add(existing_payment)
                            self.db.commit()
                            self.db.refresh(existing_payment)
                            update_msg = f"Updated transaction {transaction_id} in the database. {epay_transaction}"
                            logger.info(update_msg)
                            logs.append(update_msg)

                    else:
                        logs.append(f"No existing payment found for transaction_id: {transaction_id}")
                        logger.info(f"No existing payment found for transaction_id: {transaction_id}")

                        provider_uids = [Constants.PROVIDER_STETSON, Constants.PROVIDER_AGILE, Constants.PROVIDER_CAPITAL]

                        quote_query = self.db.query(Quote.quote_uid, Quote.application_id) \
                            .join(Provider, Quote.provider_uid == Provider.provider_uid) \
                            .filter(
                                or_(
                                    and_(
                                        Quote.external_identifiers.like("%AccountNumber%"),
                                        Quote.external_identifiers.like(f"%{account_number}%")
                                    ),
                                    and_(
                                        ~Quote.external_identifiers.like("%AccountNumber%"),
                                        Quote.external_identifiers.like("%QuoteNumber%"),
                                        Quote.external_identifiers.like(f"%{account_number}%")
                                    )
                                ),
                                Provider.provider_uid.in_(provider_uids)
                            )

                        results = quote_query.all()

                        if results:
                            new_payments = []
                            for quote_uid, application_id in results:
                                logs.append(f"Found matching quote for transaction_id {transaction_id}: {quote_uid}, {application_id}")
                                logger.info(f"Found matching quote for transaction_id {transaction_id}: {quote_uid}, {application_id}")

                                transaction_data = epay_transaction.copy()
                                transaction_data["quote_uid"] = quote_uid
                                transaction_data["application_id"] = application_id

                                new_payments.append(ApplicationPayment(**transaction_data))

                                added_message = f"Added new payment record for transaction_id {transaction_id}: {quote_uid}, {application_id}"
                                self.slack_util.send_message(added_message, "#rpa-job-alert")

                            # Uncomment to persist
                            self.db.add_all(new_payments)
                            self.db.commit()

                            logs.append(f"Ready to save new payments for transaction_id: {transaction_id}")
                            logger.info(f"Ready to save new payments for transaction_id: {transaction_id}")
                        else:
                            missing_quote_message = f"Missing quote record for transaction_id: '{transaction_id}' with Account Number or Quote Number: '{account_number}'."
                            logger.warning(missing_quote_message)
                            logs.append(missing_quote_message)
                            self.slack_util.send_message(missing_quote_message, "#rpa-job-alert")

                except Exception as db_error:
                    db_msg = f"Database error while processing transaction_id {transaction_id}: {str(db_error)}"
                    logger.error(db_msg)
                    logs.append(db_msg)
                    self.slack_util.send_message(db_msg, "#rpa-job-alert")

            except Exception as e:
                error_msg = f"Error processing transaction_id {transaction_id}: {str(e)}"
                logger.error(error_msg)
                logs.append(error_msg)
                self.slack_util.send_message(error_msg, "#rpa-job-alert")

        success_message = "Application payments verification completed."
        logger.info(success_message)
        logs.append(success_message)

        return {
            "message": True,
            "details": f"Application payments verification completed for the provider {self.provider_short_name}.",
            "logs": logs,
        }
