from functools import wraps
from app.db.database import session_scope_context
from app.models import Quote
from sqlalchemy.orm import aliased
from sqlalchemy import and_, or_, exists
from app.utils.email import EmailQueue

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
        print("Email successfully sent")
    except Exception as e:
        print(f"Failed to send email: {e}")


@with_session_scope
def quotes_criteria_verification_task(db_session):
    """
    Verifies quotes based on criteria and performs actions based on their status.
    Queries for quotes with specific conditions and processes them accordingly.

    Args:
        db_session (Session): The SQLAlchemy database session.

    """

    # Aliasing the Quote table for subqueries
    QuoteAlias = aliased(Quote)

    # Subquery to find all application_ids with at least one accepted quote
    subquery_accepted = (
        db_session.query(Quote.application_id)
        .filter(Quote.status == 'accepted')
        .subquery()
    )

    # Subquery to find all application_ids with at least one selected quote and no accepted quotes
    subquery_selected_no_accepted = (
        db_session.query(Quote.application_id)
        .filter(Quote.status == 'selected')
        .filter(~exists().where(and_(Quote.application_id == QuoteAlias.application_id, QuoteAlias.status == 'accepted')))
        .subquery()
    )

    # Main query
    quotes = (
        db_session.query(Quote)
        .filter(
            Quote.application_id == 150,
            or_(
                exists().where(and_(Quote.application_id == subquery_accepted.c.application_id, Quote.status == 'accepted')),
                and_(Quote.application_id == subquery_selected_no_accepted.c.application_id, Quote.status == 'selected')
            )
        )
    ).\
    order_by(Quote.application_id).\
    group_by(Quote.application_id).\
    all()


    for quote in quotes:
        application = quote.application
        print(f"Quote UID: {quote.quote_uid}")
        print(f"Application ID: {application.id}")
        if quote.status == "accepted":
            insured = application.insured
            insured_contact = insured.contact
            print("runnning code for the accepted part")
            print(f"Insured Contact Email: {insured_contact.email}")
            # send_mail(insured_contact.email, "Down Payment Due", "Your Quote has successfully be selected please pay your down payment for further processing.")
        else:
            provider = quote.provider
            agency = application.agency
            agency_contact = agency.contact
            print("Running code for selected quotes")
            print(f"The provider nameis: {provider.name}")
            print(f"The agency contact email is: {agency_contact.email}")

         