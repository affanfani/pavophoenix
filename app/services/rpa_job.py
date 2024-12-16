from sqlalchemy.orm import Session
from app.models.application.quote import Quote
from app.models.application.application_status import ApplicationStatus
from app.utils.slack import Slack

class RPAJOBS():
    def __init__(self, db: Session):
        self.db = db

    async def rpa_quote_status_verify(self, quote_number: str, account_number: str):
        # Query to find the record by QuoteNumber
        results = (
            self.db.query(Quote.quote_uid, Quote.external_identifiers)
            .filter(Quote.external_identifiers.like(f"%{quote_number}%"))
            .first()
        )

        if not results:
            return {"message": False, "details": "QuoteNumber not found."}

        quote_uid, external_identifiers = results

        # Parse the external_identifiers string into a dictionary
        external_data = eval(external_identifiers)

        if "AccountNumber" not in external_data or external_data["AccountNumber"] != account_number:
            # Update AccountNumber if it's missing or mismatched
            external_data["AccountNumber"] = account_number
            updated_external_identifiers = str(external_data)
            print("updating....", updated_external_identifiers)

            # Perform the update in the database
            self.db.query(Quote).filter(Quote.quote_uid == quote_uid).update(
                {"external_identifiers": updated_external_identifiers}
            )
            self.db.commit()

            return {"message": True, "details": "AccountNumber updated."}

        return {"message": True, "details": "Record found, no update needed."}


    async def rpa_application_status_verify(self, quote_number, account_status):
        # Map statuses from account to application
        Status_mapped = {
            "Current": "activated",
            "Overdue": "latePayment"
        }

        # Fetch application_id using quote_number
        application_record = (
            self.db.query(Quote.application_id)
            .filter(Quote.external_identifiers.like(f"%{quote_number}%"))
            .first()
        )

        if not application_record:
            print("No application found for quote_number")
            return False

        application_id = application_record.application_id

        # Get the latest application status
        latest_application_status = (
            self.db.query(ApplicationStatus)
            .filter(ApplicationStatus.application_id == application_id)
            .order_by(ApplicationStatus.created_at.desc())
            .first()
        )

        if not latest_application_status:
            print(f"No application status found for application_id: {application_id}")
            return False

        print(f"Latest application status: {latest_application_status.status}, Application ID: {application_id}")

        # Map and validate the provided account status
        mapped_status = Status_mapped.get(account_status)
        if not mapped_status:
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
            print("The account status matches the latest application status.")
            return True

        # Log and update if there is a mismatch
        print(
            f"Mismatch detected: Mapped account status '{mapped_status}' "
            f"does not match latest application status '{latest_application_status.status}' "
            f"for application_id: {application_id}."
        )

        # Insert a new application status in the database
        new_application_status = ApplicationStatus(
            application_id=application_id,
            status=mapped_status,
        )
        self.db.add(new_application_status)
        self.db.commit()

        print(f"Updated the database with the new application status: '{mapped_status}'.")
        return False
