from fastapi import HTTPException
from sqlalchemy.orm import Session
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy import text
from app.core.log import logger


class FeesRepository:
    """
    Class to handle the fees repository.
    """
    def __init__(self, db: Session):
        """
        Initialize the FeesRepository class.
        :param db: SQLAlchemy Session object.
        """
        self.db = db

    def get_fee_info(self, id_list: list):
        """
        Retrieves fee information based on the provided ID.
        Args:
            id_list (list): The unique identifier of the fee.
        Returns:
            The fee information associated with the given ID.
        """
        try:
            query = text("SELECT id, fee_type_id FROM phoenix.fees f WHERE f.id IN :id")
            result = self.db.execute(query, {"id": tuple(id_list)}).mappings().all()

            if not result:
                logger.error(
                    "Fee not found",
                    extra={"fee_id": id_list}
                )
                raise HTTPException(
                    status_code=404,
                    detail={"message": "Fee not found", "fee_id": id_list}
                )
            logger.info("result", extra={"result": result})

            return [dict(row) for row in result]

        except SQLAlchemyError as err:
            logger.error("Error retrieving fee from the database", extra={"error": str(err)})
            raise HTTPException(
                status_code=500,
                detail={"message": "Database operation error", "error": str(err)}
            )

    def update_fees(self, fees_id: int, body: dict):
        """
        Modify a fee in the database using raw SQL.
        Args:
            fees_id (int): The unique identifier of the fee to be modified.
            body (dict): A dictionary containing the data to update the fee.
        Returns:
            dict: A dictionary indicating the success of the operation.
        Raises:
            HTTPException: If the fee is not found or the database operation fails.
        """
        try:

            set_clause = ", ".join([f"{key} = :{key}" for key in body.keys()])

            update_query = text(f"UPDATE phoenix.fees SET {set_clause} WHERE id = :fees_id")

            # Execute the update query
            self.db.execute(update_query, {**body, "fees_id": fees_id})
            self.db.commit()

            return {"message": "Fee updated successfully", "fees_id": fees_id}

        except SQLAlchemyError as err:
            logger.error("Error updating fee in the database", extra={"error": str(err)})
            self.db.rollback()
            raise HTTPException(
                status_code=500,
                detail={"message": "Database operation error", "error": str(err)}
            )
        