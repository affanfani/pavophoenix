from app.repository.policy_fees_repository import PolicyFeesRepository



class PolicyFeesService:
    """
    Service class for managing Policies Fees Service.
    """
    
    def __init__(self, repository: PolicyFeesRepository):
        """
        Initialize the PolicyFeesService with a repository.

        :param repository: Instance of PolicyFeesRepository
        """
        self.repository = repository

    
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

        return self.repository.get_fee_id(policy_uid)
    

