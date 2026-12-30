import asyncio
import logging
from collections.abc import AsyncGenerator
from contextlib import asynccontextmanager, suppress

from fastapi import FastAPI

from app.bootstrap.container import get_container

logger = logging.getLogger(__name__)


async def _growth_scheduler() -> None:
    """Runs the AI Growth Center's schedule while the server is up. Duplicate runs are prevented by the
    database, so a second server or the external cron calling as well does no harm."""
    from app.growth.registry import get_engine

    while True:
        await asyncio.sleep(60)
        try:
            await get_engine().tick()
        except Exception:
            logger.exception("Growth scheduler tick failed")


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncGenerator[None, None]:
    container = get_container()
    scheduler = asyncio.create_task(_growth_scheduler()) if container.settings.growth_scheduler else None
    yield
    if scheduler:
        scheduler.cancel()
        with suppress(asyncio.CancelledError):
            await scheduler
    await container.dispose()
