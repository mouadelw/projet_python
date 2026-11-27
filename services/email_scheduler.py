"""Planificateur APScheduler unique (synchronisation, filtres, alertes)."""

from __future__ import annotations

import atexit
import threading
from datetime import datetime

from apscheduler.schedulers.background import BackgroundScheduler

from database.db import get_session, session_scope
from database.models import AutomationRun
from services import (
    email_alerts,
    email_filter,
    email_receiver,
    settings_service,
    statistics_service,
)

_scheduler: BackgroundScheduler | None = None
_lock = threading.Lock()
_run_lock = threading.Lock()
_last_status = {"state": "stopped", "message": "Planificateur arrêté."}


def run_automation(trigger: str = "manual") -> dict:
    """Exécute une passe complète : synchronisation → filtres → alertes."""
    if not _run_lock.acquire(blocking=False):
        return {
            "success": False,
            "busy": True,
            "message": "Une exécution automatique est déjà en cours.",
            "synced": 0,
            "filtered": 0,
            "archived": 0,
            "alerts": 0,
        }

    started = datetime.now()
    run_id = None
    try:
        with session_scope() as session:
            run = AutomationRun(started_at=started, status="running", trigger=trigger)
            session.add(run)
            session.flush()
            run_id = run.id

        sync_result = email_receiver.sync_inbox()
        filter_result = email_filter.apply_rules_to_pending()
        alert_count = email_alerts.process_pending_alerts()

        status = "success" if sync_result.get("success") else "partial"
        detail_parts = [sync_result.get("message", "")]
        if not sync_result.get("success"):
            detail_parts.append("Synchronisation indisponible ; filtres et alertes exécutés sur les données locales.")

        with session_scope() as session:
            run = session.get(AutomationRun, run_id)
            if run:
                run.finished_at = datetime.now()
                run.status = status
                run.synced = int(sync_result.get("fetched", 0))
                run.filtered = int(filter_result.get("filtered", 0))
                run.archived = int(filter_result.get("archived", 0))
                run.alerts = int(alert_count)
                run.detail = " ".join(part for part in detail_parts if part)

        statistics_service.invalidate_cache()
        _last_status.update(
            {
                "state": "running" if _scheduler and _scheduler.running else "stopped",
                "message": "Exécution terminée.",
            }
        )
        return {
            "success": sync_result.get("success", False),
            "busy": False,
            "message": (
                f"Automatisation terminée : {sync_result.get('fetched', 0)} synchronisé(s), "
                f"{filter_result.get('filtered', 0)} filtré(s), "
                f"{filter_result.get('archived', 0)} archivé(s), "
                f"{alert_count} alerte(s)."
            ),
            "synced": int(sync_result.get("fetched", 0)),
            "filtered": int(filter_result.get("filtered", 0)),
            "archived": int(filter_result.get("archived", 0)),
            "alerts": int(alert_count),
            "sync_success": bool(sync_result.get("success")),
        }
    except Exception as exc:
        with session_scope() as session:
            run = session.get(AutomationRun, run_id) if run_id else None
            if run:
                run.finished_at = datetime.now()
                run.status = "failed"
                run.detail = f"Erreur ({type(exc).__name__})."
        return {
            "success": False,
            "busy": False,
            "message": f"L'automatisation a échoué ({type(exc).__name__}).",
            "synced": 0,
            "filtered": 0,
            "archived": 0,
            "alerts": 0,
        }
    finally:
        _run_lock.release()


def _scheduled_job() -> None:
    run_automation(trigger="scheduler")


def start_scheduler(interval_minutes: int | None = None) -> dict:
    global _scheduler
    with _lock:
        interval = max(1, int(interval_minutes or settings_service.get_sync_interval()))
        if _scheduler is not None and _scheduler.running:
            try:
                _scheduler.reschedule_job(
                    "mailflow_automation", trigger="interval", minutes=interval
                )
            except Exception:
                _scheduler.add_job(
                    _scheduled_job,
                    "interval",
                    minutes=interval,
                    id="mailflow_automation",
                    replace_existing=True,
                    max_instances=1,
                    coalesce=True,
                )
        else:
            _scheduler = BackgroundScheduler(daemon=True)
            _scheduler.add_job(
                _scheduled_job,
                "interval",
                minutes=interval,
                id="mailflow_automation",
                replace_existing=True,
                max_instances=1,
                coalesce=True,
                next_run_time=datetime.now(),
            )
            _scheduler.start()
            atexit.register(stop_scheduler)
        _last_status.update({"state": "running", "message": "Planificateur démarré."})
        return scheduler_status()


def stop_scheduler() -> dict:
    global _scheduler
    with _lock:
        if _scheduler is not None and _scheduler.running:
            _scheduler.shutdown(wait=False)
        _scheduler = None
        _last_status.update({"state": "stopped", "message": "Planificateur arrêté."})
        return scheduler_status()


def scheduler_status() -> dict:
    job = None
    running = False
    next_run = None
    interval = settings_service.get_sync_interval()
    if _scheduler is not None:
        running = bool(_scheduler.running)
        job = _scheduler.get_job("mailflow_automation")
        if job is not None:
            next_run = job.next_run_time
            try:
                interval = max(1, int(job.trigger.interval.total_seconds() // 60))
            except Exception:
                interval = settings_service.get_sync_interval()

    session = get_session()
    try:
        last_run = (
            session.query(AutomationRun)
            .filter(AutomationRun.status.in_(["success", "partial", "failed"]))
            .order_by(AutomationRun.started_at.desc())
            .first()
        )
        last_payload = last_run.to_dict() if last_run else None
    finally:
        session.close()

    return {
        "running": running,
        "state": "running" if running else "stopped",
        "interval": interval,
        "next_run": next_run.isoformat() if next_run else None,
        "last_run": last_payload,
        "message": _last_status.get("message", ""),
    }


def last_runs(limit: int = 8) -> list[dict]:
    session = get_session()
    try:
        rows = (
            session.query(AutomationRun)
            .order_by(AutomationRun.started_at.desc())
            .limit(limit)
            .all()
        )
        return [row.to_dict() for row in rows]
    finally:
        session.close()
