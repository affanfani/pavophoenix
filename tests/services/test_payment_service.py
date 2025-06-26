import sys
import os
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), '..', '..')))

import pytest
from unittest.mock import MagicMock, patch
from sqlalchemy.orm import Session
from app.services.payments.payment import PaymentService

@pytest.fixture
def mock_db():
    return MagicMock(spec=Session)

@pytest.fixture
def payment_service(mock_db):
    return PaymentService(mock_db)

import json

import pytest
from unittest.mock import MagicMock, patch
from app.services.payments.payment import PaymentService, BEACONONLINE_DOMAIN, BEACONONLINE_BILLING_EMAIL, BEACONONLINE_SUSANA_EMAIL
from datetime import datetime

@pytest.mark.asyncio
async def test_beacononline_email_routing(payment_service, mock_db):
    # Mock application data
    payment_service.application = {
        'id': 1,
        'brokerEmail': 'broker@beacononline.com',
        'quotes': [{'uid': 'quote123'}],
        'insured': {'contact': {'name': 'Test Insured'}},
    }

    # Mock database queries
    mock_agency = MagicMock(name="Test Agency")
    mock_agency.name = "Test Agency Name"
    mock_insured = MagicMock(name="Test Insured")
    mock_insured.name = "Test Insured Name"

    mock_quote = MagicMock()
    mock_quote.external_identifiers = "{'QuoteNumber': '12345'}"
    
    mock_payment = MagicMock()
    mock_payment.created_at = datetime(2023, 1, 1)

    mock_db.query.return_value.join.return_value.filter.return_value.first.side_effect = [
        (mock_agency.name,),
        (mock_insured.name,),
        (mock_quote.external_identifiers,),
        (mock_payment.created_at,)
    ]

    payment_details = {
        'to': 'broker@beacononline.com',
        'subject': 'Test Subject',
        'body': {
            'application_id': 1,
            'payment_amount': 100,
            'payment_method': 'credit_card',
            'payment_type': 'down_payment',
            'fees': 5,
            'quote_uid': 'quote123',
        }
    }

    with patch('app.services.payments.payment.EmailQueue') as mock_email_queue, \
         patch('json.loads') as mock_json_loads:
        mock_json_loads.return_value = {"QuoteNumber": "12345"}
        await payment_service.send_payment_details(payment_details, True, 'http://unsubscribe.link')

    print(f"BEACONONLINE_DOMAIN: {BEACONONLINE_DOMAIN}")
    print(f"BEACONONLINE_BILLING_EMAIL: {BEACONONLINE_BILLING_EMAIL}")
    print(f"BEACONONLINE_SUSANA_EMAIL: {BEACONONLINE_SUSANA_EMAIL}")

    mock_email_queue.return_value.send_message.assert_called()
    calls = mock_email_queue.return_value.send_message.call_args_list
    print(f"Number of email calls: {len(calls)}")
    for i, call in enumerate(calls):
        print(f"Call {i + 1} recipient: {call.kwargs['recipient']}")

    assert len(calls) == 2, f"Expected 2 emails, but got {len(calls)}"
    recipients = [call.kwargs['recipient'] for call in calls]
    assert BEACONONLINE_BILLING_EMAIL in recipients, f"Expected {BEACONONLINE_BILLING_EMAIL} in recipients, but got {recipients}"
    assert BEACONONLINE_SUSANA_EMAIL in recipients, f"Expected {BEACONONLINE_SUSANA_EMAIL} in recipients, but got {recipients}"