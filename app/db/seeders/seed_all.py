from .seed_partners import seed_partners
from .seed_providers import seed_providers
from .seed_scopelevels import seed_scopelevels
from .seed_contacttypes import seed_contacttypes
from .seed_feetypes import seed_feetypes
from .seed_lines_of_business import seed_lines_of_business
from .seed_carriers import seed_carriers
from .seed_intermediaries import seed_intermediaries
from .seed_provider_carriers import seed_provider_carriers
from .seed_provider_intermediaries import seed_provider_intermediaries
from .seed_provider_lines_of_business import seed_provider_lines_of_business

def seed_all():
    print("Add Scope Levels.")
    seed_scopelevels()

    print("Add Partners.")
    seed_partners()

    print("Add Providers.")
    seed_providers()

    print("Add Contact Types.")
    seed_contacttypes()

    print("Add Fee Types.")
    seed_feetypes()

    print("Add Lines of Business.")
    seed_lines_of_business()

    print("Add Carriers.")
    seed_carriers()

    print("Add Intermediaries.")
    seed_intermediaries()

    print("Add Provider Carriers.")
    seed_provider_carriers()

    print("Add Provider Intermediaries.")
    seed_provider_intermediaries()

    print("Add Provider Lines of Business.")
    seed_provider_lines_of_business()

    print("All seeders executed successfully.")