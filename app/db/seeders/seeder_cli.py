import typer

from app.db.seeders.seed_all import seed_all
from app.db.seeders.seed_partners import seed_partners
from app.db.seeders.seed_providers import seed_providers

app = typer.Typer()

@app.command()
def seedall():
    """Run All database seeders."""
    seed_all()

@app.command()
def seedpartners():
    """Seed partners."""
    seed_partners()

@app.command()
def seedproviders():
    """Seed providers."""
    seed_providers()

if __name__ == "__main__":
    app()
