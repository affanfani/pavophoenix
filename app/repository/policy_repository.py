from fastapi import HTTPException
from sqlalchemy.orm import Session
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy import text
from app.core.log import logger


class PolicyRepository:
    """
    Class to handle the policy repository.
    """
    def __init__(self, db: Session):
        """
        Initialize the PolicyRepository class.
        :param db: SQLAlchemy Session object.
        """
        self.db = db

    def modify_policy(self, policy_uid: str, body: dict):
        """
        Modify a policy in the database using raw SQL.
        Args:
            policy_uid (str): The unique identifier of the policy to be modified.
            body (dict): A dictionary containing the data to update the policy.
        Returns:
            dict: A dictionary indicating the success of the operation.
        Raises:
            HTTPException: If the policy is not found or the database operation fails.
        """
        try:

            # Check if the policy exists
            query = text("SELECT COUNT(*) FROM phoenix.policies WHERE policy_uid = :policy_uid")
            result = self.db.execute(query, {"policy_uid": policy_uid}).scalar()

            if result == 0:
                logger.error(
                    "Policy not found",
                    extra={"policy_uid": policy_uid}
                )
                raise HTTPException(
                    status_code=404,
                    detail={"message": "Policy not found", "policy_uid": policy_uid}
                )

            # Dynamically build the SQL UPDATE statement
            set_clause = ", ".join([f"{key} = :{key}" for key in body.keys()])
            logger.info(
                "Building SQL update statement",
                extra={"set_clause": set_clause}
            )
            update_query = text(f"UPDATE policies SET {set_clause} WHERE policy_uid = :policy_uid")

            # Execute the update query
            self.db.execute(update_query, {**body, "policy_uid": policy_uid})
            self.db.commit()

            logger.info(
                "Policy updated successfully",
                extra={"policy_uid": policy_uid}
            )

            return {"message": "Policy updated successfully", "policy_uid": policy_uid}

        except SQLAlchemyError as err:
            logger.error("Error updating policy in the database", extra={"error": str(err)})
            self.db.rollback()
            raise HTTPException(
                status_code=500,
                detail={"message": "Database operation error", "error": str(err)}
            )
