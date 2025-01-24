import typer

from app.db.seeders.seed_all import seed_all
from app.db.seeders.seed_partners import seed_partners
from app.db.seeders.seed_providers import seed_providers
from app.db.seeders.seed_scopelevels import seed_scopelevels
from app.db.seeders.seed_contacttypes import seed_contacttypes
from app.db.seeders.seed_feetypes import seed_feetypes
from app.db.seeders.seed_lines_of_business import seed_lines_of_business
from app.db.seeders.seed_new_lines_of_business import seed_new_lines_of_business
from app.db.seeders.seed_carriers import seed_carriers
from app.db.seeders.seed_intermediaries import seed_intermediaries
from app.db.seeders.seed_provider_carriers import seed_provider_carriers
from app.db.seeders.seed_provider_intermediaries import seed_provider_intermediaries
from app.db.seeders.seed_provider_lines_of_business import seed_provider_lines_of_business

app = typer.Typer()

@app.command()
def seedall():
    """Run All database seeders."""
    seed_all()

@app.command()
def seedscopelevels():
    """Seed scope_levels."""
    seed_scopelevels()

@app.command()
def seedpartners():
    """Seed partners."""
    seed_partners()

@app.command()
def seedproviders():
    """Seed providers."""
    seed_providers()

@app.command()
def seedcontacttypes():
    """Seed contact types."""
    seed_contacttypes()

@app.command()
def seedfeetypes():
    """Seed fee types."""
    seed_feetypes()

@app.command()
def seedlinesofbusiness():
    """Seed lines of business."""
    seed_lines_of_business()

@app.command()
def seednewlinesofbusiness():
    """Seed new lines of business."""
    seed_new_lines_of_business()

@app.command()
def seedcarriers():
    """Seed carriers."""
    seed_carriers()

@app.command()
def seedintermediaries():
    """Seed intermediaries."""
    seed_intermediaries()

@app.command()
def seedprovidercarriers():
    """Seed provider carriers."""
    seed_provider_carriers()

@app.command()
def seedproviderintermediaries():
    """Seed provider intermediaries."""
    seed_provider_intermediaries()

@app.command()
def seedproviderlinesofbusiness():
    """Seed provider lines of business."""
    seed_provider_lines_of_business()

if __name__ == "__main__":
    app()
