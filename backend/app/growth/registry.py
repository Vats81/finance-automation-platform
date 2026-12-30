"""Which function does which agent's which task, and how to build the engine."""

from functools import lru_cache

from app.bootstrap.container import get_container
from app.growth.agents import lead_generation, manager, market, outreach, sales
from app.growth.engine import Engine, Handler

HANDLERS: dict[tuple[str, str], Handler] = {
    ("lead_generation", "discover"): lead_generation.discover,
    ("outreach", "prepare"): outreach.prepare,
    ("sales", "respond"): sales.respond,
    ("sales", "review"): sales.review,
    ("market_intelligence", "research"): market.research,
    ("business_manager", "daily"): manager.daily,
}


@lru_cache
def get_engine() -> Engine:
    container = get_container()
    return Engine(container.session_factory, container.settings, HANDLERS)
