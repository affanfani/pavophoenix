from typing import TypedDict

class MailingAddress(TypedDict):
    address1: str
    address2: str
    city: str
    state: str
    zip: str

class PhysicalAddress(TypedDict):
    address1: str
    address2: str
    city: str
    state: str
    zip: str

class GeneralAgency(TypedDict):
    id: str
    name: str
    addresses: TypedDict('Addresses', {
        'mailing': MailingAddress,
        'physical': PhysicalAddress
    })
    phone: str
    fax: str
    email: str

class Contact(TypedDict):
    name: str
    phone: str
    fax: str
    email: str

class Agency(TypedDict):
    id: str
    name: str
    addresses: TypedDict('Addresses', {
        'mailing': MailingAddress,
        'physical': PhysicalAddress
    })
    contact: Contact

class Insured(TypedDict):
    name: str
    addresses: TypedDict('Addresses', {
        'mailing': MailingAddress,
        'physical': PhysicalAddress
    })
    phone: str
    fax: str
    email: str
    fein: str
    agentCustomerId: str
    dbaName: str
    contactName: str
    notes: str

class Fee(TypedDict):
    type: str
    amount: int

class Policies(TypedDict):
    id: str
    insurer: GeneralAgency
    generalAgency: GeneralAgency
    policyNumber: str
    coverageType: str
    inceptionDate: str
    effectiveDate: str
    expirationDate: str
    grossPremium: int
    minimumEarnedPercent: int
    fees: list[Fee]
    shortRate: bool
    auditable: bool
    pucFilings: bool

class InsuranceQuote(TypedDict):
    id: str
    type: str
    renewal: bool
    fees: list[Fee]
