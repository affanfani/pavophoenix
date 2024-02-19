from .seed_partners import seed_partners
from .seed_providers import seed_providers

def seed_all():
    print("Add Partners.")
    seed_partners()

    print("Add Providers.")
    seed_providers()

    print("All seeders executed successfully.")