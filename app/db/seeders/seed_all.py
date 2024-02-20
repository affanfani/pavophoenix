from .seed_partners import seed_partners
from .seed_providers import seed_providers
from .seed_scopelevels import seed_scopelevels

def seed_all():
    print("Add Scope Levels.")
    seed_scopelevels()

    print("Add Partners.")
    seed_partners()

    print("Add Providers.")
    seed_providers()

    print("All seeders executed successfully.")