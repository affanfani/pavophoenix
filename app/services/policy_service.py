from app.schemas.policy import PolicyServiceDTO
from app.repository.policy_repository import PolicyRepository



class PolicyService:
    """
    Service class for managing Policies.
    """
    
    def __init__(self, repository: PolicyRepository):
        """
        Initialize the PolicyService with a repository.

        :param repository: Instance of PolicyRepository
        """
        self.repository = repository

    
    def update_policy(self, policy_uid: str, policy_info: PolicyServiceDTO):
        """
        Updates an existing policy with the provided information.

        Args:
            policy_uid (str): The unique identifier of the policy to be updated.
            policy_info (PolicyDTO): An object containing the updated policy details.

        Returns:
            The result of the policy modification operation, as returned by the repository.
        """
        policy_info = policy_info.model_dump(by_alias=False, exclude_none=True)

        return self.repository.modify_policy(policy_uid, policy_info)


