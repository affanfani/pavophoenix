"""
For now, this file just mocks up what the request and response XML look like
for creating a new agency with Agile.
"""
import os

url = "http://secure.financepro.net/financepro/webservices/settingsmanager.asmx"

request = f"""
<?xml version="1.0" encoding="utf-8"?>
<soap12:Envelope xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance" xmlns:xsd="http://www.w3.org/2001/XMLSchema" xmlns:soap12="http://www.w3.org/2003/05/soap-envelope">
  <soap12:Header>
    <AuthHeader xmlns="http://www.financepro.com/financepro/WebServices/">
      <Key>{os.environ.get("PROVIDERS_AGILE_INITIAL_TEST_KEY", "")}</Key>
      <Login>
        <LoginName>{os.environ.get("PROVIDERS_AGILE_INITIAL_TEST_LOGIN_NAME", "")}</LoginName>
        <LoginPassword>{os.environ.get("PROVIDERS_AGILE_INITIAL_TEST_LOGIN_PASSWORD__SKIP", "")}</LoginPassword>
        <UserID>{os.environ.get("PROVIDERS_AGILE_INITIAL_TEST_USER_ID__SKIP", "")}</UserID>
      </Login>
      <SiteID>0</SiteID>
    </AuthHeader>
  </soap12:Header>
  <soap12:Body>
    <SaveAgency xmlns="http://www.financepro.com/financepro/WebServices/">
      <company>
        <CompanyID>0</CompanyID>
        <CompanyType>Agent</CompanyType>
        <Name>Pavo Insurance Solutions Inc.</Name>
        <SearchCode>PV-0001</SearchCode>
        <ContactName>Katie Wexler</ContactName>
        <Phone>(949) 683-7050</Phone>
        <Email>hello@pavoinsure.com</Email>
        <Address1>59 Iron Horse Trail</Address1>
        <City>Ladera Ranch</City>
        <State>CA</State>
        <Zip>92694</Zip>
        <Country>US</Country>
        <OwnerSearchCode>PGA-0001</OwnerSearchCode>
        <ExternalCompanyGuid>00000000-0000-0000-0000-000000000000</ExternalCompanyGuid>
      </company>
      <addCompanyIfNotFound>true</addCompanyIfNotFound>
      <updateCompanyIfFound>true</updateCompanyIfFound>
    </SaveAgency>
  </soap12:Body>
</soap12:Envelope>
"""

response = """
<?xml version="1.0" encoding="utf-8"?>
<soap:Envelope xmlns:soap="http://www.w3.org/2003/05/soap-envelope" xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance" xmlns:xsd="http://www.w3.org/2001/XMLSchema">
    <soap:Body>
        <SaveAgencyResponse xmlns="http://www.financepro.com/financepro/WebServices/">
            <SaveAgencyResult>
                <CompanyID>16629</CompanyID>
                <UserID>0</UserID>
                <ImportID>5838483</ImportID>
                <Errors />
            </SaveAgencyResult>
        </SaveAgencyResponse>
    </soap:Body>
</soap:Envelope>
"""
