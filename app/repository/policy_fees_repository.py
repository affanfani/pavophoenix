from fastapi import HTTPException
from sqlalchemy.orm import Session
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy import text
from app.core.log import logger


class PolicyFeesRepository:
    """
    Class to handle the polycyfees repository.
    """
    def __init__(self, db: Session):
        """
        Initialize the PolicyFeesRepository class.
        :param db: SQLAlchemy Session object.
        """
        self.db = db

    def get_fee_id(self, policy_uid: str):
        """
        Get the fee ID associated with a policy UID.
        Args:
            policy_uid (str): The unique identifier of the policy.
        Returns:
            str: The fee ID associated with the policy UID.
        Raises:
            HTTPException: If the policy UID is not found or if there is a database error.
        """
        try:
            query = text("SELECT fee_id FROM phoenix.policy_fees WHERE policy_uid = :policy_uid")
            result = self.db.execute(query, {"policy_uid": policy_uid}).fetchall()

            if result is None:
                logger.error(
                    "Policy UID not found",
                    extra={"policy_uid": policy_uid}
                )
                raise HTTPException(
                    status_code=404,
                    detail={"message": "Policy UID not found", "policy_uid": policy_uid}
                )

            return [row[0] for row in result]

        except SQLAlchemyError as err:
            logger.error("Error retrieving fee ID from the database", extra={"error": str(err)})
            raise HTTPException(
                status_code=500,
                detail={"message": "Database operation error", "error": str(err)}
            )
