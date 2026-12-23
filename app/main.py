import hmac
import os
from pathlib import Path

from fastapi import FastAPI, Header, HTTPException, WebSocket, WebSocketDisconnect
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field, field_validator

from .errors import AppError
from .graph import load
from .nlu import analyze
from .service import AmbulanceService
from .store import CaseStore
from .world import make_world


BASE = Path(__file__).resolve().parent.parent
if os.getenv("SMART_AMBULANCE_DB"):
    DB_PATH = Path(os.environ["SMART_AMBULANCE_DB"])
elif os.getenv("VERCEL"):
    DB_PATH = Path("/tmp/smart_ambulance.db")
else:
    DB_PATH = BASE / "data" / "smart_ambulance.db"
DEMO_MODE = os.getenv("SMART_AMBULANCE_DEMO", "1") == "1"
ADMIN_PASSWORD = os.getenv(
    "SMART_AMBULANCE_ADMIN_PASSWORD",
    "" if os.getenv("VERCEL") else "demo-admin-123",
)
DRIVER_PASSWORD = os.getenv(
    "SMART_AMBULANCE_DRIVER_PASSWORD",
    "" if os.getenv("VERCEL") else "demo-driver-123",
)

graph = load(cache=str(BASE / "data" / "graph.pkl"))
ambulances, hospitals = make_world(graph)
store = CaseStore(DB_PATH)
CENTER = [
    sum(value[0] for value in graph.nodes.values()) / len(graph.nodes),
    sum(value[1] for value in graph.nodes.values()) / len(graph.nodes),
]
service = AmbulanceService(graph, ambulances, hospitals, store)
clients = set()


class StaffLogin(BaseModel):
    role: str
    password: str


class NewCase(BaseModel):
    lat: float = Field(ge=-90, le=90)
    lon: float = Field(ge=-180, le=180)
    description: str = Field(min_length=3, max_length=2000)

    @field_validator("description")
    @classmethod
    def clean_description(cls, value):
        value = value.strip()
        if len(value) < 3:
            raise ValueError("Vui long mo ta tinh trang can ho tro (it nhat 3 ky tu).")
        return value


class Dispatch(BaseModel):
    ambulance_id: str | None = None
    hospital_id: int | None = None


class Status(BaseModel):
    stage: str


def require_staff(role, supplied_role, supplied_password):
    expected = ADMIN_PASSWORD if role == "dispatcher" else DRIVER_PASSWORD
    if not expected:
        raise HTTPException(503, "Chua cau hinh mat khau nhan vien tren deployment.")
    if supplied_role != role or not hmac.compare_digest(supplied_password or "", expected):
        raise HTTPException(401, "Thong tin dang nhap nhan vien khong chinh xac.")


async def broadcast():
    data = snapshot()
    for socket in list(clients):
        try:
            await socket.send_json(data)
        except Exception:
            clients.discard(socket)


def snapshot():
    return service.snapshot(
        CENTER,
        "demo" if DEMO_MODE else "configured",
        "Danh mục cơ sở y tế dùng địa chỉ thực tại TP.HCM. Xe, giường, định vị và điều phối vẫn là dữ liệu mô phỏng; chưa kết nối tổng đài 115.",
    )


app = FastAPI(title="Smart Ambulance", version="3.0.0")


@app.exception_handler(AppError)
async def app_error_handler(_request, exc):
    from fastapi.responses import JSONResponse

    return JSONResponse(status_code=exc.status_code, content={"detail": str(exc)})


@app.get("/api/health")
def health():
    return {
        "status": "ok",
        "service": "Smart Ambulance",
        "version": "3.0.0",
        "database": "sqlite",
        "demo_mode": DEMO_MODE,
        "staff_authentication": True,
        "road_nodes": len(graph.nodes),
        "road_edges": sum(len(edges) for edges in graph.adj.values()),
        "road_source": getattr(graph, "source", "cached_or_unknown"),
    }


@app.get("/api/state")
def state():
    return snapshot()


@app.post("/api/staff/login")
def staff_login(body: StaffLogin):
    expected = ADMIN_PASSWORD if body.role == "dispatcher" else DRIVER_PASSWORD if body.role == "driver" else None
    if body.role in ("dispatcher", "driver") and not expected:
        raise HTTPException(503, "Chua cau hinh mat khau nhan vien tren deployment.")
    if expected is None or not hmac.compare_digest(body.password or "", expected):
        raise HTTPException(401, "Mat khau hoac vai tro khong chinh xac.")
    return {"ok": True, "role": body.role}


@app.post("/api/cases", status_code=201)
async def create_case(body: NewCase):
    item = store.create_case(
        body.lat,
        body.lon,
        body.description.strip(),
        analyze(body.description),
    )
    await broadcast()
    return item


@app.get("/api/cases/{cid}")
def case_detail(cid: int):
    item = store.get(cid)
    if not item:
        raise HTTPException(404, "Khong tim thay yeu cau")
    return item


@app.post("/api/cases/{cid}/dispatch")
async def dispatch(
    cid: int,
    body: Dispatch,
    x_staff_role: str = Header(default=""),
    x_staff_password: str = Header(default=""),
):
    require_staff("dispatcher", x_staff_role, x_staff_password)
    if not DEMO_MODE:
        raise HTTPException(409, "Chua cau hinh ket noi dieu pho that.")
    item = service.dispatch(cid, body.ambulance_id, body.hospital_id)
    await broadcast()
    return item


@app.post("/api/cases/{cid}/status")
async def update_status(
    cid: int,
    body: Status,
    x_staff_role: str = Header(default=""),
    x_staff_password: str = Header(default=""),
    x_ambulance_id: str = Header(default=""),
):
    require_staff("driver", x_staff_role, x_staff_password)
    item = service.update_status(cid, body.stage, x_ambulance_id or None)
    await broadcast()
    return item


@app.websocket("/ws")
async def websocket(socket: WebSocket):
    await socket.accept()
    clients.add(socket)
    try:
        await socket.send_json(snapshot())
        while True:
            await socket.receive_text()
    except WebSocketDisconnect:
        clients.discard(socket)


app.mount("/", StaticFiles(directory=str(BASE / "static"), html=True), name="ui")
