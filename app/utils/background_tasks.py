from functools import wraps
from app.db.database import session_scope_context
from app.models import Quote, ApplicationStatus
from app.utils.email import EmailQueue
from app.templates.send_quotes import body_data_agent, finance_option_card
import locale 
import logging

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

def with_session_scope(func):
    """
    Decorator to ensure that the database session is properly managed.
    Creates a session scope for the decorated function.
    """

    @wraps(func)
    def wrapper(*args, **kwargs):
        with session_scope_context() as db_session:
            return func(db_session, *args, **kwargs)
    return wrapper

def send_mail(recipient, subject, body):
    """
    Sends an email using the EmailQueue.
    """
    
    email_queue = EmailQueue()
    try:
        email_queue.send_message(recipient, subject, body)
    except Exception as e:
        logger.error("Failed to send email: %s", e)


@with_session_scope
def check_quote_accepted(db_session):
    """
    Checks if any of the quotes are accepted by the agent or not for the specific
    insured. If not than email is being sent to agent to accept the quote for the
    insured.

    Args:
        db_session (Session): The SQLAlchemy database session.

    """
    try:
        locale.setlocale(locale.LC_ALL, 'en_US.UTF-8')
    except locale.Error:
        locale.setlocale(locale.LC_ALL, 'en_US')
    

    # Subquery to find application IDs with statuses other than 'created'
    non_created_ids_subquery = (
            db_session.query(ApplicationStatus.application_id)
            .filter(ApplicationStatus.status != 'created')
            .distinct()
    ).subquery()
    
    # Main query
    applications_status = (
        db_session.query(ApplicationStatus)
        .filter( 
            ApplicationStatus.application_id.notin_(non_created_ids_subquery)
        )
        .all()
    )
    
    for application_status in applications_status:
        quotes = (
            db_session.query(Quote)
            .filter(
                Quote.application_id == application_status.application_id
            )
            .all()
        )
        
        if not quotes:
            logger.info("No quotes found for application ID %s", application_status.application_id)
            continue
        finance_options_content = ""
        for quote in quotes:
            due_at_signing = locale.currency(quote.due_at_signing, grouping=True)
            payment_amount = locale.currency(quote.payment_amount, grouping=True)
            card_data = finance_option_card.format(
                provider_image="https://prod-pavo-email-assets-bucket.s3.amazonaws.com/"+quote.provider.short_name+".png",
                provider_name=quote.provider.name,
                due_at_signing=due_at_signing,
                payment_amount=payment_amount,
                number_of_payments=quote.number_of_payments,
            )
            finance_options_content += card_data
        
        # Sending emails to agents
        email_content = body_data_agent.format(
            email_content=finance_options_content, 
            insured_name=application_status.application.insured.name,
            insured_email=application_status.application.agency.contact.email
        )
        subject = "Select Premium Finance Options for your insured"
        send_mail(application_status.application.agency.contact.email, subject, email_content)