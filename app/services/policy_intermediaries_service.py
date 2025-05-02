from app.repository.policy_intermediaries_repository import PolicyIntermediariesRepository



class PolicyIntermediariesService:
    """
    Service class for managing Policies Intermediaries Service.
    """
    
    def __init__(self, repository: PolicyIntermediariesRepository):
        """
        Initialize the PolicyIntermediariesService with a repository.

        :param repository: Instance of PolicyIntermediariesRepository
        """
        self.repository = repository

    
    def update_policy_intermediaries(self, policy_uid: str, intermediary_uid: str):
        """
        Updates an existing policy with the provided information.
        Args:
            policy_uid (str): The unique identifier of the policy to be updated.
            intermediary_uid (str): The unique identifier of the policy intermediary.
        Returns:
            The result of the policy modification operation, as returned by the repository.
        Raises:
            HTTPException: If the user does not have the required roles or if the policy update fails.
        """

        return self.repository.update_policy_intermediaries(policy_uid, intermediary_uid)
    



