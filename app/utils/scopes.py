from app.utils.exceptions import BadRequestException

API_SCOPES = [
    "*:api",
    "post:partner",
    "post:agency",
    "post:application",
    "get:quotes",
    "select:quote",
]

EMBED_SCOPES = [
    "*:embed",
    "access:embed",
]

INTERNAL_SCOPES = [
    "*:internal",
    "check:heartbeat",
    "use:internal",
    "check:heartbeat",
]

def validate_requested_scopes(requested_scopes: str, allowed_scopes: str):
    requested_scopes_list = requested_scopes.split()
    allowed_scopes_list = allowed_scopes.split()

    # Rule 1: Check that no requested scopes are from INTERNAL_SCOPES
    # These scopes are exclusively reserved for internal use by PAVO.  They should never be requested by a partner
    # We currently do not handle wildcards in the INTERNAL_SCOPES list
    if any(scope in INTERNAL_SCOPES for scope in requested_scopes_list):
        raise BadRequestException("Invalid scope")

    # Validate each requested scope against the allowed scopes
    for requested_scope in requested_scopes_list:
        if not matches_allowed_scope(requested_scope, allowed_scopes_list):
            raise BadRequestException("Invalid scope")
    
    # Helper variables to simplify the logic
    requested_api_scopes = [scope for scope in requested_scopes_list if scope in API_SCOPES or matches_allowed_scope(scope, API_SCOPES)]
    requested_embed_scopes = [scope for scope in requested_scopes_list if scope in EMBED_SCOPES or matches_allowed_scope(scope, EMBED_SCOPES)]
    
    # Rule 2: Ensure that requested scopes belong either entirely to API_SCOPES or EMBED_SCOPES
    # An access_token can only be generate for the Embed OR the API.  Not both !!
    # When a partner is using our Embed, they will need to request 2 different access_tokens
    # One for the Embed and one for the API
    if requested_api_scopes and requested_embed_scopes:
        raise BadRequestException("Invalid scope")
    
    if not requested_api_scopes and not requested_embed_scopes:
        raise BadRequestException("Invalid scope")
    
    # If the function hasn't raised a BadRequestException by this point, the requested scopes are valid.
    return requested_scopes

def matches_allowed_scope(requested_scope: str, allowed_scopes: list) -> bool:
    if requested_scope in API_SCOPES and "*:api" in allowed_scopes:
       return True
    if requested_scope in EMBED_SCOPES and "*:embed" in allowed_scopes:
       return True
    if requested_scope in INTERNAL_SCOPES and "*:internal" in allowed_scopes:
       return True
    
    requested_action, requested_resource = requested_scope.split(":")
    
    for allowed_scope in allowed_scopes:
        allowed_action, allowed_resource = allowed_scope.split(":")
        
        if requested_scope == allowed_scope:
            return True
        
        # Check for full wildcard or partial matches
        if allowed_action == "*" and requested_resource == allowed_resource:
            return True
        
    return False

def has_overlap_or_wildcard(active_scopes_set, requested_scopes_set):
    """
    Check if there is an overlap between active scopes and requested scopes,
    including handling wildcard scopes.
    """
    # Extract the resource from our buckets
    api_scope_resources = extract_resources(API_SCOPES)
    embed_scope_resources = extract_resources(EMBED_SCOPES)
    internal_scope_resources = extract_resources(INTERNAL_SCOPES)
    
    # Extract the resources from the requested scopes
    requested_resources = extract_resources(requested_scopes_set)

    # Identify which bucket the requested scopes belong to (API, EMBED, INTERNAL)
    def identify_bucket(resources):
        if resources.intersection(api_scope_resources):
            return "API"
        if resources.intersection(embed_scope_resources):
            return "EMBED"
        if resources.intersection(internal_scope_resources):
            return "INTERNAL"
    
    requested_buckets = identify_bucket(requested_resources)
    
    # Extract the resources from the active scopes
    active_resources = extract_resources(active_scopes_set)
    
    # Identify which bucket the active scopes belong to (API, EMBED, INTERNAL)
    active_buckets = identify_bucket(active_resources)

    # If the buckets match, return True
    if requested_buckets == active_buckets:
        return True
    
    return False

def extract_resources(scope_list):
    resources = set()
    for scope in scope_list:
        action, resource = scope.split(":")
        resources.add(resource)
    return resources