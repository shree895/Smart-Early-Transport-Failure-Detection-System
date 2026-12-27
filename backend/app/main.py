from fastapi import Depends, FastAPI, HTTPException, status
from sqlalchemy import text
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.config import settings
from app.db import Base, engine, get_db
from app.models import Asset
from app.schemas import AssetCreate, AssetRead
from app.streaming import StreamProcessor
from app.alerts import AlertManager
from app.notifications import InAppNotificationService
from app.maintenance import MaintenanceService


app = FastAPI(title="Smart Transport Failure Detection API", version="0.1.0")
stream_processor = StreamProcessor()
alert_manager = AlertManager(stream_processor)
notification_service = InAppNotificationService()
maintenance_service = MaintenanceService()


@app.get("/api/v1/health/live")
def liveness() -> dict[str, str]:
    return {"status": "ok", "service": settings.app_name}


@app.get("/api/v1/health/ready")
def readiness(db: Session = Depends(get_db)) -> dict[str, str]:
    try:
        db.execute(text("SELECT 1"))
    except Exception as exc:
        raise HTTPException(status_code=503, detail="database unavailable") from exc
    return {"status": "ready", "database": "ok"}


@app.post("/api/v1/assets", response_model=AssetRead, status_code=status.HTTP_201_CREATED)
def create_asset(payload: AssetCreate, db: Session = Depends(get_db)) -> Asset:
    asset = Asset(**payload.model_dump())
    db.add(asset)
    try:
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        raise HTTPException(status_code=409, detail="asset_code already exists") from exc
    db.refresh(asset)
    return asset


@app.get("/api/v1/assets", response_model=list[AssetRead])
def list_assets(db: Session = Depends(get_db)) -> list[Asset]:
    return list(db.query(Asset).order_by(Asset.created_at.desc()).all())


@app.post("/api/v1/stream/process")
def process_telemetry_event(event: dict) -> dict:
    """Process one telemetry event through features, rules, and ML prediction."""
    return stream_processor.process(event).as_dict()


@app.post("/api/v1/risk/evaluate")
def evaluate_risk(event: dict, asset_criticality: int = 3, service_impact: int = 1) -> dict:
    alert = alert_manager.evaluate(event, asset_criticality=asset_criticality, service_impact=service_impact)
    if alert:
        notification = notification_service.notify_alert(alert)
        return {"alert": alert.as_dict(), "notification": notification.as_dict()}
    return {"alert": None, "notification": None}


@app.get("/api/v1/risk/alerts")
def list_risk_alerts() -> list[dict]:
    return [alert.as_dict() for alert in alert_manager.list_alerts()]


@app.post("/api/v1/risk/alerts/{alert_id}/acknowledge")
def acknowledge_risk_alert(alert_id: str) -> dict:
    try:
        return alert_manager.acknowledge(alert_id).as_dict()
    except KeyError as exc:
        raise HTTPException(status_code=404, detail="risk alert not found") from exc


@app.get("/api/v1/notifications")
def list_notifications(unread_only: bool = False) -> list[dict]:
    return [item.as_dict() for item in notification_service.list_notifications(unread_only)]


@app.post("/api/v1/notifications/{notification_id}/read")
def mark_notification_read(notification_id: str) -> dict:
    try:
        return notification_service.mark_read(notification_id).as_dict()
    except KeyError as exc:
        raise HTTPException(status_code=404, detail="notification not found") from exc


@app.get("/api/v1/maintenance/work-orders")
def list_work_orders(status: str | None = None) -> list[dict]:
    return [item.as_dict() for item in maintenance_service.list(status)]


@app.post("/api/v1/maintenance/work-orders")
def create_work_order(payload: dict) -> dict:
    required = {"asset_code", "priority", "work_type", "description"}
    missing = required - payload.keys()
    if missing:
        raise HTTPException(status_code=422, detail=f"Missing fields: {sorted(missing)}")
    return maintenance_service.create(
        asset_code=str(payload["asset_code"]),
        priority=str(payload["priority"]),
        work_type=str(payload["work_type"]),
        description=str(payload["description"]),
        assigned_team=payload.get("assigned_team"),
    ).as_dict()


@app.post("/api/v1/maintenance/work-orders/from-alert/{alert_id}")
def create_work_order_from_alert(alert_id: str, assigned_team: str | None = None) -> dict:
    try:
        alert = alert_manager.alerts[alert_id]
    except KeyError as exc:
        raise HTTPException(status_code=404, detail="risk alert not found") from exc
    return maintenance_service.create_from_alert(alert, assigned_team=assigned_team).as_dict()


@app.patch("/api/v1/maintenance/work-orders/{work_order_id}")
def update_work_order(work_order_id: str, payload: dict) -> dict:
    try:
        return maintenance_service.update_status(work_order_id, str(payload["status"])).as_dict()
    except KeyError as exc:
        raise HTTPException(status_code=404, detail="work order not found") from exc
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc


@app.get("/api/v1/dashboard/summary")
def dashboard_summary() -> dict:
    alerts = alert_manager.list_alerts()
    notifications = notification_service.list_notifications()
    work_orders = maintenance_service.list()
    return {
        "open_alerts": sum(alert.status == "open" for alert in alerts),
        "critical_alerts": sum(alert.assessment.severity == "critical" for alert in alerts),
        "unread_notifications": sum(not item.is_read for item in notifications),
        "open_work_orders": sum(order.status not in {"complete", "cancelled"} for order in work_orders),
        "assets_with_alerts": len({alert.asset_code for alert in alerts}),
    }


@app.on_event("startup")
def create_tables() -> None:
    # Used for Phase 1 bootstrap. Alembic will own migrations from Phase 2 onward.
    Base.metadata.create_all(bind=engine)

