from fastapi import HTTPException
from sqlalchemy.orm import Session
from sqlalchemy.exc import SQLAlchemyError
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
