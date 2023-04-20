# import pytest
# from datetime import date
# from app.utils import models, address


# # Test data
# test_intake = Intake(
#     client_name=Answer(qid="client.name", answer="Test Company"),
#     client_address1=Answer(qid="client.address1", answer="123 Test St"),
#     client_city=Answer(qid="client.city", answer="Test City"),
#     client_state=Answer(qid="client.state", answer="TX"),
#     client_zipcode=Answer(qid="client.zipcode", answer="12345"),
#     riskAddressSameAsBusinessAddress=Answer(
#         qid="riskAddressSameAsBusinessAddress", answer="YES"
#     ),
# )

# test_intake_different_risk_address = Intake(
#     client_name=Answer(qid="client.name", answer="Test Company"),
#     client_address1=Answer(qid="client.address1", answer="123 Test St"),
#     client_city=Answer(qid="client.city", answer="Test City"),
#     client_state=Answer(qid="client.state", answer="TX"),
#     client_zipcode=Answer(qid="client.zipcode", answer="12345"),
#     riskAddressSameAsBusinessAddress=Answer(
#         qid="riskAddressSameAsBusinessAddress", answer="NO"
#     ),
#     insuredStreetAddress=Answer(qid="insuredStreetAddress", answer="789 Risk St"),
#     insuredCity=Answer(qid="insuredCity", answer="Risk City"),
#     insuredState=Answer(qid="insuredState", answer="TX"),
#     insuredZip=Answer(qid="insuredZip", answer="67890"),
# )


# # Test cases
# def test_application_same_risk_business_address():
#     dais_application = DaisApplication(
#         clientId="test_client_id", intake=test_intake, effectiveDate=date.today()
#     )
#     application = dais_application.application()

#     assert application.insured.addresses.riskMatchesBusinessAddress == True
#     assert application.insured.addresses.business == application.insured.addresses.risk


# def test_application_different_risk_business_address():
#     dais_application = DaisApplication(
#         clientId="test_client_id",
#         intake=test_intake_different_risk_address,
#         effectiveDate=date.today(),
#     )
#     application = dais_application.application()

#     assert application.insured.addresses.riskMatchesBusinessAddress == False
#     assert application.insured.addresses.business != application.insured.addresses.risk


# def test_application_format_phone():
#     dais_application = DaisApplication(
#         clientId="test_client_id", intake=test_intake, effectiveDate=date.today()
#     )
#     application = dais_application.application()

#     # Assuming the phone number is formatted as "123-456-7890"
#     assert len(application.insured.contact.phone.split("-")) == 3
#     assert len(application.insured.contact.phone.split("-")[0]) == 3
#     assert len(application.insured.contact.phone.split("-")[1]) == 3
#     assert len(application.insured.contact.phone.split("-")[2]) == 4


# if __name__ == "__main__":
#     pytest.main()


# # Test case 1: Empty intake data
# def test_application_empty_intake():
#     intake = Intake()
#     dais_application = DaisApplication(
#         clientId="1", intake=intake, effectiveDate=date.today()
#     )
#     application = dais_application.application()

#     assert application.insured.name is None
#     assert application.insured.addresses.business.address1 is None
#     assert application.agency.name is None
#     assert application.carrier.uid is not None
#     assert application.intermediaries[0].uid is not None
#     assert application.policies[0].policyNumber is None


# # Test case 2: Valid intake data
# def test_application_valid_intake():
#     intake = Intake(
#         client_name=Answer(qid="client.name", answer="John Doe"),
#         client_address1=Answer(qid="client.address1", answer="123 Main St"),
#         client_city=Answer(qid="client.city", answer="New York"),
#         client_state=Answer(qid="client.state", answer="NY"),
#         client_zipcode=Answer(qid="client.zipcode", answer="10001"),
#         agency_name=Answer(qid="agency.name", answer="Test Agency"),
#         policyNumber=Answer(qid="policyNumber", answer="POL12345"),
#     )
#     dais_application = DaisApplication(
#         clientId="1", intake=intake, effectiveDate=date.today()
#     )
#     application = dais_application.application()

#     assert application.insured.name == "John Doe"
#     assert application.insured.addresses.business.address1 == "123 Main St"
#     assert application.insured.addresses.business.city == "New York"
#     assert application.insured.addresses.business.state == "NY"
#     assert application.insured.addresses.business.zip == "10001"
#     assert application.agency.name == "Test Agency"
#     assert application.carrier.uid is not None
#     assert application.intermediaries[0].uid is not None
#     assert application.policies[0].policyNumber == "POL12345"


# # Test case 3: Invalid intake data types
# def test_application_invalid_data_types():
#     intake = Intake(
#         client_name=Answer(qid="client.name", answer=123),
#         client_address1=Answer(qid="client.address1", answer=True),
#         client_city=Answer(qid="client.city", answer=["New York"]),
#         client_state=Answer(qid="client.state", answer=("NY",)),
#         client_zipcode=Answer(qid="client.zipcode", answer={"zipcode": "10001"}),
#         agency_name=Answer(qid="agency.name", answer=None),
#         policyNumber=Answer(qid="policyNumber", answer=1.23),
#     )
#     dais_application = DaisApplication(
#         clientId="1", intake=intake, effectiveDate=date.today()
#     )

#     with pytest.raises(TypeError):
#         dais_application.application()
