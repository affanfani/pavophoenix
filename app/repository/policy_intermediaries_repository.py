from fastapi import HTTPException
from sqlalchemy.orm import Session
from sqlalchemy.exc import SQLAlchemyError
from app.models.application.policy_intermediary import PolicyIntermediary
from sqlalchemy import text
from app.core.log import logger


class PolicyIntermediariesRepository:
    """
    Class to handle the policy intermediaries repository.
    """
    def __init__(self, db: Session):
        """
        Initialize the PolicyIntermediariesRepository class.
        :param db: SQLAlchemy Session object.
        """
        self.db = db

    def update_policy_intermediaries(self, policy_uid: str, intermediary_uid: str):
        """
        Updates the intermediary associated with a specific policy in the database.

        Args:
            policy_uid (str): The unique identifier of the policy to be updated.
            intermediary_uid (str): The unique identifier of the intermediary to associate with the policy.

        Returns:
            dict: A dictionary containing a success message and the updated policy UID.

        Raises:
            HTTPException: If a database operation error occurs, an HTTP 500 error is raised with details.
        """

        try:

            update_query = text(
                f"UPDATE phoenix.policy_intermediaries SET intermediary_uid = :intermediary_uid WHERE policy_uid = :policy_uid"
            )

            # Execute the update query
            self.db.execute(update_query, {"policy_uid": policy_uid, "intermediary_uid": intermediary_uid})
            self.db.commit()

            logger.info(
                "Policy intermediaries updated successfully",
                extra={"policy_uid": policy_uid}
            )

            return {"message": "Policy intermediaries updated successfully", "policy_uid": policy_uid}

        except SQLAlchemyError as err:
            logger.error("Error updating policy intermediaries in the database", extra={"error": str(err)})
            self.db.rollback()
            raise HTTPException(
                status_code=500,
                detail={"message": "Database operation error", "error": str(err)}
            )

    def get_policy_itermediary_data(self, policy_uid: str) -> dict:
        """
        Retrieves agent (intermediary) details linked to a policy via PolicyIntermediary.
        """
        policy_intermediary = (
            self.db.query(PolicyIntermediary)
            .filter(
                PolicyIntermediary.policy_uid == policy_uid,
                PolicyIntermediary.deleted_at.is_(None)
            )
            .order_by(PolicyIntermediary.placement.asc())  # get primary intermediary
            .first()
        )

        if not policy_intermediary:
            raise Exception(f"No intermediary found for policy {policy_uid}")

        intermediary = policy_intermediary.intermediary
        if not intermediary:
            raise Exception(f"Intermediary record missing for policy {policy_uid}")

        address = intermediary.address
        contact = intermediary.contact

        GA_info = {
            "GA_Name": intermediary.name,
            "GA_Address": address.address1 if address else None,
            "GA_City": address.city if address else None,
            "GA_Region": address.state if address else None,
            "GA_Country": address.country if address else "US",
            "GA_Postal_Code": address.zip if address else None,
            "GA_Phone": contact.phone if contact else None
        }

        return GA_info