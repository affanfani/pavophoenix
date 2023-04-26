import asyncio
import sys
from pathlib import Path

project_root = str(Path(__file__).resolve().parents[2])
sys.path.append(project_root)
from app.utils.params import get_parameters


async def check_get_parameters():
    parameters = await get_parameters("jonahstest", ["test"], parameter_store=None)
    print(parameters)


if __name__ == "__main__":
    asyncio.run(check_get_parameters())
