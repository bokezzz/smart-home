"""M10 独立设备与环境模拟器服务入口（默认端口 8001，归属：组员 2）。"""

from __future__ import annotations

import asyncio
from typing import Any
from fastapi import FastAPI, HTTPException
from pydantic import BaseModel

from simulator.device_engine import VirtualDeviceEngine
from simulator.env_engine import EnvironmentEngine
from simulator.fault_injector import FaultInjector, FaultType

app = FastAPI(title="Smart Home Device Simulator", version="2.0.0")
device_engine = VirtualDeviceEngine()
env_engine = EnvironmentEngine()
fault_injector = FaultInjector()


class ExecutePayload(BaseModel):
    deviceId: str
    capability: str
    value: Any
    requestId: str


class FaultPayload(BaseModel):
    device_id: str
    fault_type: FaultType = "none"


@app.post("/sim/devices/{device_id}/execute")
async def execute_device_command(device_id: str, payload: ExecutePayload) -> dict[str, Any]:
    fault = fault_injector.get_fault(device_id)
    if fault == "offline_503":
        raise HTTPException(status_code=503, detail=f"模拟故障：设备 {device_id} 离线")
    if fault == "timeout":
        await asyncio.sleep(5.0)
    state = device_engine.apply_command(device_id, payload.capability, payload.value)
    return {"requestId": payload.requestId, "accepted": True, "state": state, "latency_ms": 20}


@app.post("/sim/faults")
async def set_fault(payload: FaultPayload) -> dict[str, Any]:
    fault_injector.set_fault(payload.device_id, payload.fault_type)
    return {"device_id": payload.device_id, "fault_type": payload.fault_type}


@app.get("/sim/env/snapshot")
async def get_env_snapshot() -> dict[str, Any]:
    return env_engine.snapshot()
