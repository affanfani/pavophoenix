import typer

from app.db.seeders.seed_all import seed_all
from app.db.seeders.seed_partners import seed_partners
from app.db.seeders.seed_providers import seed_providers
from app.db.seeders.seed_scopelevels import seed_scopelevels
from app.db.seeders.seed_contacttypes import seed_contacttypes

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

if __name__ == "__main__":
    app()
