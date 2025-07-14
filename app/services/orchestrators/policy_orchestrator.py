from app.schemas.policy import PolicyDTOUpdateOrchestrators, PolicyServiceDTO
from app.schemas.fee import PolicyFeesServiceDTO


from app.services.policy_service import PolicyService
from app.services.policy_fees_service import PolicyFeesService
from app.services.fees_service import FeesService
from app.services.policy_intermediaries_service import PolicyIntermediariesService




class PolicyOrchestrator:
    """
    Orchestrator class for managing policy updates.
    This class serves as a mediator between the API layer and the service layer,
    coordinating the update of policy information and associated fees.
    """
    def __init__(
            self, 
            policy_service: PolicyService, 
            policy_fee_service: PolicyFeesService, 
            fees_service: FeesService, 
            policy_intermediaries_service: PolicyIntermediariesService
        ):
        """
        Initialize the PolicyOrchestrator with the required services.
        :param policy_service: Instance of PolicyService
        :param policy_fee_service: Instance of PolicyFeesService
        :param fees_service: Instance of FeesService
        :param policy_intermediaries_service: Instance of PolicyIntermediariesService
        """

        self.policy_service = policy_service
        self.policy_fee_service = policy_fee_service
        self.fees_service = fees_service
        self.policy_intermediaries_service = policy_intermediaries_service

    def update_policy_complete(self, policy_uid: str, policy_info: PolicyDTOUpdateOrchestrators):
        """
        Updates a policy with the provided information.
        Args:
            policy_uid (str): The unique identifier of the policy to be updated.
            policy_info (PolicyDTOUpdateOrchestrators): An object containing the updated policy details.
        Returns:
            The result of the policy modification operation, as returned by the repository.
        """

        policy_info = policy_info.model_dump(by_alias=False, exclude_none=True)

        policy_fields= ["carrier_uid", "line_of_business_uid", "premium", "effective_date", "expiration_date", "days_to_cancel", "minimum_earned_percent", "has_short_rate_terms", "has_filings", "auditable_policy"]
        if any(policy_info.get(field) for field in policy_fields):

            policy_service_info = PolicyServiceDTO(**policy_info)

            self.policy_service.update_policy(policy_uid, policy_service_info)

        if policy_info.get("intermediary_uid"):
            self.policy_intermediaries_service.update_policy_intermediaries(policy_uid, policy_info["intermediary_uid"])


        fee_fields = ["tax_stamp_fee", "policy_fee", "broker_fee"]
        if any(policy_info.get(field) for field in fee_fields):
            fee_info = PolicyFeesServiceDTO(**policy_info)

            fees_ids = self.policy_fee_service.get_fee_id(policy_uid)
            self.fees_service.modify_fees(fees_ids, fee_info)
        
        return { "message": "Policy updated successfully" }


