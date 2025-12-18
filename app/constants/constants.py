SLACK_MESSAGES = {
    "carrier": "A new carrier has been added. Pending of Approval. - {name}",
    "wholesaler": "A new wholesaler/GA has been added. Pending of Approval - {name}"
}

EMAIL_RECIPIENT = "hello@pavoinsure.com"
EMAIL_SUBJECT = "New carrier or wholesaler has been added"

ROLE_ADMIN = "ADMIN"

LOGGER_INFO_UPDATE_APPLICATION_FILE_SERVICE = "Service: update_application_file"
LOGGER_INFO_DELETE_APPLICATION_FILE_SERVICE = "Service: delete_application_file"
LOGGER_INFO_ADMIN_UPDATE_AGENCY_SERVICE = "Service: update_agency_details"
LOGGER_INFO_GET_S3_UPLOADS_SERVICE = "Service: get_s3_uploads_by_applicationuid"
LOGGER_INFO_ADMIN_UPDATE_QUOTE_SERVICE = "Service: admin_update_quote"
LOGGER_INFO_ADMIN_CREATE_PROVIDER_AGENCY_SERVICE = "Service: create_provider_agency"
LOGGER_INFO_ADMIN_UPDATE_PROVIDER_AGENCY_SERVICE = "Service: update_provider_agency_by_id"
LOGGER_INFO_ADMIN_CREATE_PROVIDER_BLACKLIST_SERVICE = "Service: create_provider_blacklist"
LOGGER_INFO_ADMIN_UPDATE_PROVIDER_BLACKLIST_SERVICE = "Service: update_provider_blacklist_by_id"
LOGGER_INFO_ADMIN_DELETE_PROVIDER_BLACKLIST_SERVICE = "Service: delete_provider_blacklist_by_provider_uid"
LOGGER_INFO_ADMIN_CREATE_PROVIDER_AGENCY = "create_provider_agency"
LOGGER_INFO_ADMIN_UPDATE_PROVIDER_AGENCY = "update_provider_agency_by_id"
LOGGER_INFO_ADMIN_CREATE_PROVIDER_BLACKLIST = "create_provider_blacklist"
LOGGER_INFO_ADMIN_UPDATE_PROVIDER_BLACKLIST = "update_provider_blacklist_by_id"
LOGGER_INFO_ADMIN_DELETE_PROVIDER_BLACKLIST = "delete_provider_blacklist_by_provider_uid"

LOGGER_INFO_ADMIN_UPDATE_QUOTE_REPO = "Repository: admin_update_quote"
LOGGER_INFO_ADMIN_UPDATE_AGENCY = "Repository: update_agency_details"
MSG_NO_UPDATE = "No changes to update"

LOGGER_INFO_FIRSTLINK_SERVICE = "Calling FirstLink service"
LOGGER_INFO_FIRSTLINK = "FirstLink account_details response"
FIRSTLINK_PROVIDER_UID = "prov_2oCrYhrD7UEqKb5DfYWFwXpchqJ"
ACCEPTED_QUOTE_STATUS = "accepted"
CURRENT_PRIMARY_STATUS = "Current"
ACTIVE_SECONDARY_STATUS = "Active"
FLATTED_SECONDARY_STATUS = "Flatted"
NOITC_PRIMARY_STATUS = "Under Notice of Intent to Cancel"
CANCELLED_PRIMARY_STATUS = "Cancelled"
CLOSED_SECONDARY_STATUS = "Closed"