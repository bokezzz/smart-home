"""FastAPI 应用入口与五层依赖装配（归属：组员 1）。"""

from fastapi import FastAPI, WebSocket, WebSocketDisconnect
from fastapi.middleware.cors import CORSMiddleware

from backend.config import settings
from backend.control.ws_manager import WSManager
from backend.models.schemas import ApiResponse

app = FastAPI(title=settings.app_name, version="2.0.0")
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

ws_manager = WSManager()


@app.get("/api/health", response_model=ApiResponse[dict])
async def health_check() -> ApiResponse[dict]:
    return ApiResponse(
        data={
            "status": "ok",
            "device_adapter": settings.device_adapter,
            "architecture": "5-layer-unidirectional",
        }
    )


@app.websocket("/ws/state")
async def ws_state_endpoint(ws: WebSocket) -> None:
    await ws_manager.connect(ws)
    try:
        while True:
            await ws.receive_text()
    except WebSocketDisconnect:
        ws_manager.disconnect(ws)
