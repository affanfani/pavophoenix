from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session
from app.db.database import session_scope


from app.services.orchestrators.policy_orchestrator import PolicyOrchestrator
from app.repository.policy_repository import PolicyRepository
from app.services.policy_service import PolicyService
from app.repository.policy_fees_repository import PolicyFeesRepository
from app.services.policy_fees_service import PolicyFeesService
from app.repository.policy_intermediaries_repository import PolicyIntermediariesRepository
from app.services.policy_intermediaries_service import PolicyIntermediariesService
from app.repository.fees_repository import FeesRepository
from app.services.fees_service import FeesService
from app.schemas.policy import PolicyDTOUpdateOrchestrators

from app.core.log import logger


router = APIRouter()


@router.patch("/{policy_uid}")
async def update_policy(
    policy_uid: str,
    policy_info: PolicyDTOUpdateOrchestrators,
    db: Session = Depends(session_scope)

):
    """
    Update an existing policy.

    This endpoint allows updating the details of a policy identified by its unique ID.

    Args:
        policy_uid (str): The unique identifier of the policy to be updated.
        policy_info (PolicyDTO): The data transfer object containing the updated policy information.

    Returns:
        dict: The updated policy information.

    Raises:
        HTTPException: If the user does not have the required roles or if the policy update fails.
    """
    
    logger.info(
            "Updating policy",
            extra={"policy_uid": policy_uid}
        )
    policy_repository = PolicyRepository(db)
    policy_fees_repository = PolicyFeesRepository(db)
    policy_intermediaries_repository = PolicyIntermediariesRepository(db)
    fees_repository = FeesRepository(db)

    policy_service = PolicyService(repository=policy_repository)
    fees_service = FeesService(repository=fees_repository)
    policy_fees_service = PolicyFeesService(repository=policy_fees_repository)
    policy_intermediaries_service = PolicyIntermediariesService(repository=policy_intermediaries_repository)


    orchestrator_service = PolicyOrchestrator(
        policy_service=policy_service,
        policy_fee_service=policy_fees_service,
        fees_service=fees_service,
        policy_intermediaries_service=policy_intermediaries_service
    )

    return orchestrator_service.update_policy_complete(policy_uid, policy_info)
