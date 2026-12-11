import asyncio
import logging
import signal

from sqlalchemy import inspect

from app.core.config import settings
from app.core.database import engine
from app.core.scheduler import scheduler
from app.services.monitor import poll_all_routers, prune_old_uptime_events

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


async def _wait_for_schema() -> None:
    for _ in range(60):
        try:
            if inspect(engine).has_table("routers"):
                return
        except Exception:
            pass
        await asyncio.sleep(1)
    raise RuntimeError("Database schema is not ready for the poller")


async def main() -> None:
    await _wait_for_schema()
    stop_event = asyncio.Event()
    loop = asyncio.get_running_loop()
    for sig in (signal.SIGINT, signal.SIGTERM):
        try:
            loop.add_signal_handler(sig, stop_event.set)
        except NotImplementedError:
            pass

    scheduler.add_job(
        poll_all_routers,
        "interval",
        seconds=settings.PING_INTERVAL_SECONDS,
        id="ping_poller",
        replace_existing=True,
    )
    scheduler.add_job(
        prune_old_uptime_events,
        "interval",
        hours=24,
        id="prune_uptime",
        replace_existing=True,
    )
    scheduler.start()
    logger.info("Dedicated poller started")
    await stop_event.wait()
    scheduler.shutdown(wait=False)
    engine.dispose()


if __name__ == "__main__":
    asyncio.run(main())
