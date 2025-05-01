from app.repository.fees_repository import FeesRepository
from app.schemas.fee import PolicyFeesServiceDTO




class FeesService:
    """
    Service class for managing Fees Service.
    """
    
    def __init__(self, repository: FeesRepository):
        """
        Initialize the FeesService with a repository.

        :param repository: Instance of FeesRepository
        """
        self.repository = repository
    
    def get_fee_info(self, id_list: list):

        """
        Retrieves fee information based on the provided ID.

        Args:
            id_list (list): The unique identifier of the fee.

        Returns:
            The fee information associated with the given ID.
        """
        return self.repository.get_fee_info(id_list)

    
    def update_fees(self, fees_id: list, body: PolicyFeesServiceDTO):
        """
        Modify a fee in the database.
        Args:
            fees_id (list): A list with the unique identifier of the fee to be modified.
            body (PolicyFeesServiceDTO): A Class containing the data to update the fee.
        Returns:
            dict: A dictionary indicating the success of the operation.
        Raises:
            HTTPException: If the fee is not found or the database operation fails.
        """

        

        return self.repository.update_fees(fees_id, body)
    
    def modify_fees(self, fees_id_list: list, body: PolicyFeesServiceDTO):
        """
        Modify a fee in the database using raw SQL.
        Args:
            fees_id_list (list): A list with the unique identifier of the fee to be modified.
            body (PolicyFeesServiceDTO): A Class containing the data to update the fee.
        Returns:
            dict: A dictionary indicating the success of the operation.
        Raises:
            HTTPException: If the fee is not found or the database operation fails.
        """

        body = body.to_fee_details()

        response_fee_info = self.get_fee_info(fees_id_list)

        fee_lookup = {f["fee_type_id"]: f["id"] for f in response_fee_info}
        
        fees_to_update = [
            {"id": fee_lookup[item["fee_type_id"]], "amount": v}
            for item in body
            for k, v in item.items()
            if k != "fee_type_id"
            and item["fee_type_id"] in fee_lookup
        ]

        for fee in fees_to_update:
            fee_id = fee["id"]
            del fee["id"]
            self.update_fees(fee_id, fee)

        return {"updated_fees": fees_to_update, "original_fees": response_fee_info}
    

