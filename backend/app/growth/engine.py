"""The task queue and scheduler.

Tasks live in the database. A task has a key that can be used once, a limit on attempts and a limit on
how many agents can pass work on in a chain, so nothing runs twice or loops. One agent runs one task at
a time. The emergency stop halts everything before a task is claimed.
"""

import logging
import uuid
from collections.abc import Awaitable, Callable
from dataclasses import dataclass, field
from datetime import datetime, timedelta, timezone

from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.config.settings import Settings
from app.growth.ai import AiService, NeedsApproval
from app.growth.core import add_action, request_approval
from app.growth.domain.rules import due_slot, ist
from app.growth.models import GrowthAgentModel, GrowthExecutionModel, GrowthTaskModel
from app.growth.settings import AGENTS, GrowthSettings, ensure_agents, load_settings
from app.growth.web import Web

logger = logging.getLogger(__name__)
MAX_DEPTH = 4
_LOCK = timedelta(minutes=10)


class NotConfigured(Exception):
    """Something the owner has to set up. Trying again would not help."""


@dataclass
class Context:
    session: AsyncSession
    settings: Settings
    growth: GrowthSettings
    agent: GrowthAgentModel
    task: GrowthTaskModel
    now: datetime
    ai: AiService
    web: Web
    steps: list[dict[str, str]] = field(default_factory=list)

    def step(self, message: str) -> None:
        self.steps.append({"at": datetime.now(timezone.utc).isoformat(), "message": message[:500]})

    async def hand_over(self, agent_key: str, kind: str, key: str, payload: dict | None = None) -> bool:
        task = await enqueue(
            self.session, agent_key, kind, key, payload=payload, depth=self.task.depth + 1, now=self.now
        )
        if task:
            self.step(f"Passed work to {agent_key}: {kind}")
        return task is not None


Handler = Callable[[Context], Awaitable[str]]


async def enqueue(
    session: AsyncSession,
    agent_key: str,
    kind: str,
    idempotency_key: str,
    *,
    payload: dict | None = None,
    depth: int = 0,
    now: datetime | None = None,
    max_attempts: int = 3,
) -> GrowthTaskModel | None:
    """Returns None when this key was already used, or the chain of agents is too long."""
    if depth > MAX_DEPTH:
        return None
    key = idempotency_key[:200]
    if await session.scalar(select(GrowthTaskModel.id).where(GrowthTaskModel.idempotency_key == key)):
        return None
    moment = now or datetime.now(timezone.utc)
    task = GrowthTaskModel(
        agent_key=agent_key,
        kind=kind,
        idempotency_key=key,
        payload=payload or {},
        depth=depth,
        run_after=moment,
        created_at=moment,
        max_attempts=max_attempts,
    )
    try:
        async with session.begin_nested():
            session.add(task)
    except IntegrityError:
        return None
    return task


class Engine:
    def __init__(
        self,
        sessions: async_sessionmaker[AsyncSession],
        settings: Settings,
        handlers: dict[tuple[str, str], Handler],
        web: Web | None = None,
    ) -> None:
        self.sessions = sessions
        self.settings = settings
        self.handlers = handlers
        self.web = web or Web(settings.tavily_api_key, enabled=not settings.disable_external_side_effects)

    async def schedule(self, now: datetime) -> int:
        """Create the task for every schedule slot that has come due."""
        async with self.sessions() as session:
            growth = await load_settings(session, lock=True)
            agents = await ensure_agents(session)
            created = 0
            if not growth.emergency_stop:
                for key, agent in agents.items():
                    if not agent.enabled:
                        continue
                    slot = due_slot(agent.schedule, now, (growth.business_start, growth.business_end))
                    kind = SCHEDULED_KIND.get(key)
                    if slot and kind and await enqueue(session, key, kind, f"{key}:schedule:{slot}", now=now):
                        created += 1
            await session.commit()
        return created

    async def _claim(self, now: datetime, only: uuid.UUID | None) -> uuid.UUID | None:
        async with self.sessions() as session:
            growth = await load_settings(session, lock=True)  # one claimer at a time
            if growth.emergency_stop:
                return None
            agents = await ensure_agents(session)
            running = list(
                (
                    await session.execute(select(GrowthTaskModel).where(GrowthTaskModel.status == "running"))
                ).scalars()
            )
            busy: set[str] = set()
            for task in running:
                if task.locked_until and task.locked_until > now:
                    busy.add(task.agent_key)
                    continue
                # the process stopped mid-task: try again, or give up
                task.status = "queued" if task.attempts < task.max_attempts else "failed"
                task.error = "Interrupted before it finished."
            query = select(GrowthTaskModel).where(
                GrowthTaskModel.status == "queued", GrowthTaskModel.run_after <= now
            )
            if only:
                query = query.where(GrowthTaskModel.id == only)
            chosen = None
            for task in (
                await session.execute(query.order_by(GrowthTaskModel.created_at).limit(50))
            ).scalars():
                agent = agents.get(task.agent_key)
                # work passed between agents waits while the receiving agent is switched off
                if (
                    agent is None
                    or task.agent_key in busy
                    or not (agent.enabled or task.payload.get("manual"))
                ):
                    continue
                if not task.payload.get("manual"):
                    day_runs = len(
                        (
                            await session.execute(
                                select(GrowthExecutionModel.id).where(
                                    GrowthExecutionModel.agent_key == task.agent_key,
                                    GrowthExecutionModel.started_at >= now - timedelta(hours=24),
                                )
                            )
                        ).all()
                    )
                    if day_runs >= agent.daily_run_limit:
                        continue
                chosen = task
                break
            if chosen:
                chosen.status = "running"
                chosen.attempts += 1
                chosen.locked_until = now + _LOCK
            await session.commit()
            return chosen.id if chosen else None

    async def run_one(self, task_id: uuid.UUID, now: datetime) -> str:
        async with self.sessions() as session:
            task = await session.get(GrowthTaskModel, task_id)
            assert task is not None
            growth = await load_settings(session)
            agent = (await ensure_agents(session))[task.agent_key]
            execution = GrowthExecutionModel(task_id=task.id, agent_key=task.agent_key, started_at=now)
            session.add(execution)
            agent.last_run_at = now
            await session.commit()
            execution_id = execution.id

            ai = AiService(
                self.settings,
                growth,
                agent,
                self.sessions,
                now,
                approved=bool(task.payload.get("cost_approved")),
            )
            context = Context(session, self.settings, growth, agent, task, now, ai, self.web)
            status, summary, error = "completed", "", None
            try:
                handler = self.handlers.get((task.agent_key, task.kind))
                if handler is None:
                    raise NotConfigured(f"No handler for {task.kind}.")
                summary = await handler(context)
                await session.commit()
            except NeedsApproval as exc:
                await session.rollback()
                status, summary = "waiting_approval", str(exc)
            except NotConfigured as exc:
                await session.rollback()
                status, error = "failed", str(exc)
            except Exception as exc:  # anything else is retried, with a short reason kept for the owner
                await session.rollback()
                logger.exception("Growth task %s failed", task_id)
                status, error = "retry", f"{type(exc).__name__}: {exc}"[:1000]

            task = await session.get(GrowthTaskModel, task_id)
            stored = await session.get(GrowthExecutionModel, execution_id)
            assert task is not None and stored is not None
            execution = stored
            if status == "retry" and task.attempts < task.max_attempts:
                task.status = "queued"
                task.run_after = now + timedelta(minutes=5 * task.attempts)
            else:
                task.status = {"completed": "completed", "waiting_approval": "waiting_approval"}.get(
                    status, "failed"
                )
                task.finished_at = now if task.status != "waiting_approval" else None
            task.error = error
            task.result = {"summary": summary}
            task.locked_until = None
            execution.status = "failed" if status in ("retry", "failed") else status
            execution.summary = summary[:1000]
            execution.error = error
            execution.steps = context.steps
            execution.finished_at = datetime.now(timezone.utc)
            if status == "waiting_approval":
                await request_approval(
                    session,
                    kind="ai_cost",
                    ref_id=task.id,
                    title=f"Higher-cost AI task: {task.kind}",
                    body=summary,
                    requested_by=task.agent_key,
                )
            if task.status == "failed":
                await add_action(
                    session,
                    # once a day for one cause, however many tasks hit it
                    key=f"failed:{task.agent_key}:{ist(now).date()}:{(error or '')[:100]}",
                    title=f"{AGENTS[task.agent_key]['name']} failed",
                    detail=error or "",
                    priority=1,
                    source="engine",
                )
            await session.commit()
            return task.status

    async def tick(self, now: datetime | None = None, *, limit: int = 10) -> dict[str, int]:
        now = now or datetime.now(timezone.utc)
        created = await self.schedule(now)
        ran = 0
        while ran < limit:
            task_id = await self._claim(now, None)
            if task_id is None:
                break
            await self.run_one(task_id, now)
            ran += 1
        return {"created": created, "ran": ran}

    async def run_now(self, task_id: uuid.UUID, now: datetime | None = None) -> str | None:
        """Run one task straight away. None means it could not be started just now."""
        now = now or datetime.now(timezone.utc)
        claimed = await self._claim(now, task_id)
        return await self.run_one(claimed, now) if claimed else None


SCHEDULED_KIND = {
    "lead_generation": "discover",
    "outreach": "prepare",
    "sales": "review",
    "market_intelligence": "research",
    "business_manager": "daily",
}
