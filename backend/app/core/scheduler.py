from apscheduler.schedulers.asyncio import AsyncIOScheduler

scheduler = AsyncIOScheduler()


def reschedule_poller(seconds: int):
    if scheduler.running and scheduler.get_job("ping_poller"):
        scheduler.reschedule_job("ping_poller", trigger="interval", seconds=max(15, int(seconds)))
