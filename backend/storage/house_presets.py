"""三套真实后端数据库示例房屋预设：简单标准住宅 + 复杂大单层 + 复杂大双层。"""

from __future__ import annotations

from datetime import datetime, timezone
import json
from pathlib import Path
import sqlite3
from typing import Any

SQL_DIR = Path(__file__).resolve().parents[2] / "sql"

HOUSE_PRESETS: list[dict[str, Any]] = [
    {
        "preset_id": "demo-120",
        "floorplan_id": "fp-demo",
        "name": "120㎡ 现代三室两厅",
        "icon": "house",
        "floors": 1,
        "rooms": 5,
        "device_count": 10,
        "description": "单层标准 · 5 房间 · 10 台智能电器 · 8000W 配电",
    },
    {
        "preset_id": "demo-240",
        "floorplan_id": "fp-flat-240",
        "name": "240㎡ 云端大平层",
        "icon": "flat",
        "floors": 1,
        "rooms": 10,
        "device_count": 16,
        "description": "复杂大单层 · 10 房间 · 16 台智能电器 · 12000W 多回路",
    },
    {
        "preset_id": "demo-320",
        "floorplan_id": "fp-villa-320",
        "name": "320㎡ 双层独栋别墅",
        "icon": "villa",
        "floors": 2,
        "rooms": 10,
        "device_count": 16,
        "description": "复杂大双层 · 2 层 10 房间 · 16 台智能电器 · 14000W 别墅配电",
    },
]


def _furn_row(
    fid: str,
    type_id: str,
    room_id: str,
    name: str,
    x: float,
    y: float,
    z: float = 0.0,
    rotation: float = 0.0,
    extra: dict[str, Any] | None = None,
) -> tuple[Any, ...]:
    return (fid, type_id, room_id, name, x, y, z, rotation, json.dumps(extra or {}, ensure_ascii=False))


def _door(oid: str, room_id: str, edge: int, offset: float, width: float = 0.95) -> dict[str, Any]:
    return {
        "id": oid,
        "room_id": room_id,
        "edge": edge,
        "offset": offset,
        "width": width,
        "type": "door",
        "sill": 0,
        "height": 2.1,
        "cover": None,
        "contact": None,
        "tilt": None,
    }


def _win(oid: str, room_id: str, edge: int, offset: float, width: float = 2.0, sill: float = 0.85, height: float = 1.45) -> dict[str, Any]:
    return {
        "id": oid,
        "room_id": room_id,
        "edge": edge,
        "offset": offset,
        "width": width,
        "type": "window",
        "sill": sill,
        "height": height,
        "cover": None,
        "contact": None,
        "tilt": None,
    }


def _seed_flat_240(conn: sqlite3.Connection, now: str) -> None:
    """240㎡ 复杂大单层云端大平层（20m × 12m，10 个功能区，全独立动线门窗，零遮挡精装软装，16 台智能电器）。"""
    openings = [
        # 内部合理动线门（严禁厨房通客卫、主卫通次卧、次卧通书房）
        _door("f240-d-liv-din", "f240-living", 1, 3.5, 1.45),     # 客厅 <-> 开放餐厅 (7.5, 3.5)
        _door("f240-d-din-kit", "f240-dining", 1, 2.4, 1.1),      # 餐厅 <-> 中西双厨 (11.5, 2.4)
        _door("f240-d-kit-bal", "f240-kitchen", 1, 2.4, 1.35),    # 厨房 <-> 景观阳台 (16.5, 2.4)
        _door("f240-d-din-pb", "f240-dining", 1, 5.9, 0.9),       # 餐厅 <-> 客卫 (11.5, 5.9)
        _door("f240-d-kit-lau", "f240-laundry", 0, 1.2, 0.95),    # 厨房/公区 <-> 家政过厅 (15.7, 4.8)
        _door("f240-d-bal-lau", "f240-laundry", 0, 3.8, 0.95),    # 景观阳台 <-> 家政过厅 (18.3, 4.8)
        _door("f240-d-liv-mas", "f240-master", 0, 5.0, 0.95),     # 客厅 <-> 主卧套房 (5.0, 7.0)
        _door("f240-d-mas-mb", "f240-master", 1, 1.2, 0.9),       # 主卧套房 <-> 奢华主卫 (6.5, 8.2)
        _door("f240-d-din-gst", "f240-guest", 0, 0.85, 0.95),     # 餐厅 <-> 南向次卧 (10.85, 7.0)
        _door("f240-d-lau-std", "f240-study", 0, 1.4, 0.95),      # 家政过厅 <-> 行政书房 (16.4, 7.0)
        # 外墙采光窗（客厅电视挂北墙实墙，采光窗开西墙；餐厅/厨房/阳台/卧室/书房均配南/北/东向大窗）
        _win("f240-w-liv", "f240-living", 3, 3.5, 2.4),
        _win("f240-w-din", "f240-dining", 0, 2.0, 1.8),
        _win("f240-w-kit", "f240-kitchen", 0, 2.5, 2.0, 1.05, 1.2),
        _win("f240-w-bal-n", "f240-balcony", 0, 1.75, 2.2),
        _win("f240-w-bal-e", "f240-balcony", 1, 2.4, 2.2),
        _win("f240-w-mas-s", "f240-master", 2, 3.25, 2.4),
        _win("f240-w-mas-w", "f240-master", 3, 2.5, 1.8),
        _win("f240-w-mb", "f240-mbath", 2, 1.75, 1.3, 1.25, 1.0),
        _win("f240-w-gst", "f240-guest", 2, 2.5, 2.2),
        _win("f240-w-std", "f240-study", 2, 2.5, 2.2),
    ]
    structure = {
        "unit": "m",
        "width": 20.0,
        "depth": 12.0,
        "walls": [],
        "doors": [],
        "windows": [],
        "np3d_openings": openings,
    }
    conn.execute(
        "INSERT INTO floorplans (floorplan_id, name, data_json, updated_at) VALUES (?, ?, ?, ?)",
        ("fp-flat-240", "240㎡ 云端大平层", json.dumps(structure, ensure_ascii=False), now),
    )

    rooms = [
        ("f240-living", "fp-flat-240", "floor-1", "宽幕客厅", 52.5, [[0, 0], [7.5, 0], [7.5, 7], [0, 7]]),
        ("f240-dining", "fp-flat-240", "floor-1", "开放餐厅", 28.0, [[7.5, 0], [11.5, 0], [11.5, 7], [7.5, 7]]),
        ("f240-kitchen", "fp-flat-240", "floor-1", "中西双厨", 24.0, [[11.5, 0], [16.5, 0], [16.5, 4.8], [11.5, 4.8]]),
        ("f240-balcony", "fp-flat-240", "floor-1", "景观阳台", 16.8, [[16.5, 0], [20, 0], [20, 4.8], [16.5, 4.8]]),
        ("f240-pubbath", "fp-flat-240", "floor-1", "客卫", 6.6, [[11.5, 4.8], [14.5, 4.8], [14.5, 7], [11.5, 7]]),
        ("f240-laundry", "fp-flat-240", "floor-1", "家政过厅", 12.1, [[14.5, 4.8], [20, 4.8], [20, 7], [14.5, 7]]),
        ("f240-master", "fp-flat-240", "floor-1", "主卧套房", 32.5, [[0, 7], [6.5, 7], [6.5, 12], [0, 12]]),
        ("f240-mbath", "fp-flat-240", "floor-1", "奢华主卫", 17.5, [[6.5, 7], [10, 7], [10, 12], [6.5, 12]]),
        ("f240-guest", "fp-flat-240", "floor-1", "南向次卧", 25.0, [[10, 7], [15, 7], [15, 12], [10, 12]]),
        ("f240-study", "fp-flat-240", "floor-1", "行政书房", 25.0, [[15, 7], [20, 7], [20, 12], [15, 12]]),
    ]
    conn.executemany(
        "INSERT INTO rooms (room_id, floorplan_id, floor_id, name, area, polygon_json) VALUES (?, ?, ?, ?, ?, ?)",
        [(r[0], r[1], r[2], r[3], r[4], json.dumps(r[5])) for r in rooms],
    )

    furniture = [
        # 1. 宽幕客厅 [0,0]..[7.5,7]：北墙电视背景墙（实墙无窗），西墙大窗，东门(7.5,3.5)，南门(5.0,7.0)
        _furn_row("f240-furn-sofa", "sofa_3seat", "f240-living", "客厅U型真皮沙发", 3.6, 4.5, 0, 180, {"np3d_type": "sofa_u", "w": 3.3, "d": 2.0, "h": 0.86}),
        _furn_row("f240-furn-rug-liv", "sofa_3seat", "f240-living", "客厅羊毛大地毯", 3.6, 3.1, 0, 0, {"np3d_type": "rug", "w": 3.6, "d": 2.5, "h": 0.02}),
        _furn_row("f240-furn-ct-liv", "dining_table", "f240-living", "大理石茶几", 3.6, 3.0, 0, 0, {"np3d_type": "coffee_table", "w": 1.35, "d": 0.78, "h": 0.4}),
        _furn_row("f240-furn-tvb-liv", "sofa_3seat", "f240-living", "悬浮电视柜", 3.6, 0.52, 0, 0, {"np3d_type": "tv_board", "w": 2.8, "d": 0.46, "h": 0.46}),
        _furn_row("f240-furn-arm-liv", "sofa_3seat", "f240-living", "客厅单人休闲椅", 1.15, 2.7, 0, 75, {"np3d_type": "armchair", "w": 0.88, "d": 0.88, "h": 0.85}),
        _furn_row("f240-furn-sb-liv", "sofa_3seat", "f240-living", "入户玄关柜", 0.55, 5.5, 0, 90, {"np3d_type": "sideboard", "w": 1.5, "d": 0.42, "h": 0.95}),
        _furn_row("f240-furn-plt-liv1", "sofa_3seat", "f240-living", "客厅天堂鸟绿植", 6.6, 0.75, 0, 0, {"np3d_type": "plant", "w": 0.58, "d": 0.58, "h": 1.55}),
        _furn_row("f240-furn-plt-liv2", "sofa_3seat", "f240-living", "客厅琴叶榕", 0.75, 0.75, 0, 0, {"np3d_type": "plant", "w": 0.58, "d": 0.58, "h": 1.45}),
        _furn_row("f240-furn-l-liv", "light_ceiling", "f240-living", "客厅主灯", 3.6, 3.5, 2.8, 0),
        _furn_row("f240-furn-curt-liv", "curtain_motor", "f240-living", "客厅落地窗帘", 0.2, 3.5, 1.5, 90),
        _furn_row("f240-furn-ac-liv", "ac_wall", "f240-living", "客厅中央空调", 0.23, 1.5, 2.3, 90),
        _furn_row("f240-furn-sen-liv", "env_sensor", "f240-living", "客厅环境传感器", 7.41, 1.5, 1.14, 270),
        # 2. 开放餐厅 [7.5,0]..[11.5,7]：门在(7.5,3.5)/(11.5,2.4)/(11.5,5.9)/(10.85,7.0)，餐桌居中偏北留足通道
        _furn_row("f240-furn-tbl-din", "dining_table", "f240-dining", "六人岩板餐桌", 9.5, 3.3, 0, 90, {"np3d_type": "table", "w": 2.0, "d": 0.95, "h": 0.76}),
        _furn_row("f240-furn-ch1", "dining_table", "f240-dining", "餐椅1", 8.8, 2.6, 0, 90, {"np3d_type": "chair", "w": 0.46, "d": 0.46, "h": 0.86}),
        _furn_row("f240-furn-ch2", "dining_table", "f240-dining", "餐椅2", 8.8, 3.3, 0, 90, {"np3d_type": "chair", "w": 0.46, "d": 0.46, "h": 0.86}),
        _furn_row("f240-furn-ch3", "dining_table", "f240-dining", "餐椅3", 8.8, 4.0, 0, 90, {"np3d_type": "chair", "w": 0.46, "d": 0.46, "h": 0.86}),
        _furn_row("f240-furn-ch4", "dining_table", "f240-dining", "餐椅4", 10.2, 2.6, 0, 270, {"np3d_type": "chair", "w": 0.46, "d": 0.46, "h": 0.86}),
        _furn_row("f240-furn-ch5", "dining_table", "f240-dining", "餐椅5", 10.2, 3.3, 0, 270, {"np3d_type": "chair", "w": 0.46, "d": 0.46, "h": 0.86}),
        _furn_row("f240-furn-ch6", "dining_table", "f240-dining", "餐椅6", 10.2, 4.0, 0, 270, {"np3d_type": "chair", "w": 0.46, "d": 0.46, "h": 0.86}),
        _furn_row("f240-furn-sb-din", "sofa_3seat", "f240-dining", "餐厅酒柜餐边柜", 9.5, 0.52, 0, 0, {"np3d_type": "sideboard", "w": 2.2, "d": 0.44, "h": 0.95}),
        _furn_row("f240-furn-plt-din", "sofa_3seat", "f240-dining", "餐厅绿植", 8.1, 6.2, 0, 0, {"np3d_type": "plant", "w": 0.55, "d": 0.55, "h": 1.35}),
        _furn_row("f240-furn-l-din", "light_ceiling", "f240-dining", "餐厅吊灯", 9.5, 3.3, 2.8, 0, {"np3d_type": "lamp_pendant", "w": 0.7, "d": 0.7, "h": 0.4}),
        # 3. 中西双厨 [11.5,0]..[16.5,4.8]：门在西(11.5,2.4)、东(16.5,2.4)、南偏东(15.7,4.8)
        _furn_row("f240-furn-kit-c1", "dining_table", "f240-kitchen", "西厨橱柜", 12.25, 0.55, 0, 0, {"np3d_type": "kitchen", "w": 1.1, "d": 0.6, "h": 0.9}),
        _furn_row("f240-furn-kit-sink", "dining_table", "f240-kitchen", "厨房双槽水槽", 14.1, 0.55, 0, 0, {"np3d_type": "sink", "w": 0.95, "d": 0.6, "h": 0.9}),
        _furn_row("f240-furn-kit-frg", "sofa_3seat", "f240-kitchen", "厨房嵌入式高柜", 15.9, 0.65, 0, 0, {"np3d_type": "kitchen_tall", "w": 0.88, "d": 0.62, "h": 2.1}),
        _furn_row("f240-furn-kit-isl", "dining_table", "f240-kitchen", "西厨大理石中岛台", 13.7, 2.65, 0, 0, {"np3d_type": "island", "w": 2.1, "d": 0.85, "h": 0.92}),
        _furn_row("f240-furn-bst1", "dining_table", "f240-kitchen", "吧台凳1", 13.25, 3.35, 0, 180, {"np3d_type": "bar_stool", "w": 0.4, "d": 0.4, "h": 0.72}),
        _furn_row("f240-furn-bst2", "dining_table", "f240-kitchen", "吧台凳2", 14.15, 3.35, 0, 180, {"np3d_type": "bar_stool", "w": 0.4, "d": 0.4, "h": 0.72}),
        _furn_row("f240-furn-cooker", "induction_cooker", "f240-kitchen", "中厨电磁炉", 13.2, 0.55, 0.9, 0),
        _furn_row("f240-furn-oven", "electric_oven", "f240-kitchen", "西厨嵌入式烤箱", 15.0, 0.55, 0.85, 0),
        _furn_row("f240-furn-l-kit", "light_ceiling", "f240-kitchen", "厨房吸顶灯", 14.0, 2.4, 2.8, 0),
        # 4. 景观阳台 [16.5,0]..[20,4.8]：避开西推拉门(16.5,2.4)与南门(18.3,4.8)
        _furn_row("f240-furn-bal-tbl", "dining_table", "f240-balcony", "阳台休闲圆桌", 18.6, 2.2, 0, 0, {"np3d_type": "table_round", "w": 0.85, "d": 0.85, "h": 0.72}),
        _furn_row("f240-furn-bal-c1", "sofa_3seat", "f240-balcony", "阳台休闲椅1", 18.6, 1.25, 0, 0, {"np3d_type": "armchair", "w": 0.74, "d": 0.74, "h": 0.82}),
        _furn_row("f240-furn-bal-c2", "sofa_3seat", "f240-balcony", "阳台休闲椅2", 18.6, 3.15, 0, 180, {"np3d_type": "armchair", "w": 0.74, "d": 0.74, "h": 0.82}),
        _furn_row("f240-furn-bal-p1", "sofa_3seat", "f240-balcony", "阳台散尾葵", 19.4, 0.65, 0, 0, {"np3d_type": "plant", "w": 0.55, "d": 0.55, "h": 1.5}),
        _furn_row("f240-furn-bal-p2", "sofa_3seat", "f240-balcony", "阳台橄榄树", 17.1, 0.65, 0, 0, {"np3d_type": "plant", "w": 0.52, "d": 0.52, "h": 1.35}),
        _furn_row("f240-furn-bal-p3", "sofa_3seat", "f240-balcony", "阳台绿植盆栽", 19.4, 4.15, 0, 0, {"np3d_type": "plant", "w": 0.52, "d": 0.52, "h": 1.2}),
        # 5. 客卫 [11.5,4.8]..[14.5,7]：仅西墙一扇门(11.5,5.9)，北/东/南三面实墙
        _furn_row("f240-furn-pb-shw", "sofa_3seat", "f240-pubbath", "客卫淋浴房", 13.9, 6.4, 0, 0, {"np3d_type": "shower", "w": 0.95, "d": 0.95, "h": 2.1}),
        _furn_row("f240-furn-pb-sink", "dining_table", "f240-pubbath", "客卫洗手台", 12.85, 5.18, 0, 0, {"np3d_type": "washbasin", "w": 0.85, "d": 0.45, "h": 0.85}),
        _furn_row("f240-furn-pb-wc", "sofa_3seat", "f240-pubbath", "客卫智能马桶", 13.65, 5.22, 0, 0, {"np3d_type": "wc", "w": 0.44, "d": 0.62, "h": 0.78}),
        _furn_row("f240-furn-heater-p", "water_heater", "f240-pubbath", "客卫电热水器", 14.1, 5.09, 2.1, 0, {"np3d_type": "water_heater", "w": 0.56, "d": 0.42, "h": 0.9}),
        # 6. 家政过厅 [14.5,4.8]..[20,7]：门在(15.7,4.8)/(18.3,4.8)/(16.4,7.0)，纯储物柜体不触发假智能高亮
        _furn_row("f240-furn-lau-w", "sofa_3seat", "f240-laundry", "家政整理边柜", 19.5, 5.75, 0, 270, {"np3d_type": "sideboard", "w": 1.35, "d": 0.48, "h": 0.9}),
        _furn_row("f240-furn-lau-cab", "sofa_3seat", "f240-laundry", "家政储物高柜", 18.2, 6.6, 0, 180, {"np3d_type": "tall_cabinet", "w": 1.1, "d": 0.48, "h": 2.1}),
        _furn_row("f240-furn-lau-rob", "sofa_3seat", "f240-laundry", "过厅绿植", 14.95, 6.55, 0, 0, {"np3d_type": "plant", "w": 0.45, "d": 0.45, "h": 1.15}),
        # 7. 主卧套房 [0,7]..[6.5,12]：北门(5.0,7.0)，东门通主卫(6.5,8.2)，大衣柜靠东墙南段(5.95,10.5)完全不挡门！
        _furn_row("f240-furn-bed-m", "bed_queen", "f240-master", "主卧大床", 2.8, 10.4, 0, 180, {"np3d_type": "bed", "w": 2.0, "d": 2.1, "h": 0.65}),
        _furn_row("f240-furn-rug-m", "sofa_3seat", "f240-master", "主卧大地毯", 2.8, 9.4, 0, 0, {"np3d_type": "rug", "w": 2.9, "d": 2.0, "h": 0.02}),
        _furn_row("f240-furn-ns1-m", "dining_table", "f240-master", "主卧左床头柜", 1.45, 11.15, 0, 180, {"np3d_type": "nightstand", "w": 0.5, "d": 0.44, "h": 0.52}),
        _furn_row("f240-furn-ns2-m", "dining_table", "f240-master", "主卧右床头柜", 4.15, 11.15, 0, 180, {"np3d_type": "nightstand", "w": 0.5, "d": 0.44, "h": 0.52}),
        _furn_row("f240-furn-ward-m", "sofa_3seat", "f240-master", "主卧步入式衣柜", 5.95, 10.5, 0, 270, {"np3d_type": "wardrobe", "w": 2.3, "d": 0.6, "h": 2.25}),
        _furn_row("f240-furn-drs-m", "dining_table", "f240-master", "主卧梳妆台", 1.35, 7.45, 0, 0, {"np3d_type": "dresser", "w": 1.25, "d": 0.46, "h": 0.78}),
        _furn_row("f240-furn-stl-m", "dining_table", "f240-master", "梳妆圆凳", 1.35, 8.1, 0, 0, {"np3d_type": "stool", "w": 0.4, "d": 0.4, "h": 0.46}),
        _furn_row("f240-furn-ac-m", "ac_wall", "f240-master", "主卧空调", 0.23, 9.5, 2.2, 90),
        _furn_row("f240-furn-l-m", "light_ceiling", "f240-master", "主卧主灯", 3.0, 9.5, 2.8, 0),
        # 8. 奢华主卫 [6.5,7]..[10,12]：仅西墙北段一扇门(6.5,8.2)，私密套房主卫！
        _furn_row("f240-furn-mb-tub", "sofa_3seat", "f240-mbath", "独立景观浴缸", 8.25, 11.2, 0, 0, {"np3d_type": "bathtub", "w": 1.75, "d": 0.85, "h": 0.6}),
        _furn_row("f240-furn-mb-shw", "sofa_3seat", "f240-mbath", "主卫淋浴房", 9.3, 7.8, 0, 0, {"np3d_type": "shower", "w": 1.1, "d": 1.1, "h": 2.1}),
        _furn_row("f240-furn-mb-sink", "dining_table", "f240-mbath", "双人岩板洗手台", 8.05, 7.45, 0, 0, {"np3d_type": "washbasin", "w": 1.18, "d": 0.48, "h": 0.85}),
        _furn_row("f240-furn-mb-wc", "sofa_3seat", "f240-mbath", "主卫智能马桶", 7.1, 9.8, 0, 90, {"np3d_type": "wc", "w": 0.45, "d": 0.68, "h": 0.78}),
        _furn_row("f240-furn-heater-m", "water_heater", "f240-mbath", "主卫电热水器", 9.71, 9.5, 2.1, 270, {"np3d_type": "water_heater", "w": 0.62, "d": 0.46, "h": 0.95}),
        # 9. 南向次卧 [10,7]..[15,12]：仅北墙西段一扇门(10.85,7.0)，东墙/南墙/西墙三面实墙，大衣柜靠东墙零遮挡！
        _furn_row("f240-furn-bed-g", "bed_queen", "f240-guest", "次卧双人床", 12.2, 10.4, 0, 180, {"np3d_type": "bed", "w": 1.8, "d": 2.05, "h": 0.62}),
        _furn_row("f240-furn-ns1-g", "dining_table", "f240-guest", "次卧左床头柜", 10.95, 11.15, 0, 180, {"np3d_type": "nightstand", "w": 0.48, "d": 0.44, "h": 0.5}),
        _furn_row("f240-furn-ns2-g", "dining_table", "f240-guest", "次卧右床头柜", 13.45, 11.15, 0, 180, {"np3d_type": "nightstand", "w": 0.48, "d": 0.44, "h": 0.5}),
        _furn_row("f240-furn-ward-g", "sofa_3seat", "f240-guest", "次卧衣柜", 14.45, 9.6, 0, 270, {"np3d_type": "wardrobe", "w": 2.2, "d": 0.6, "h": 2.2}),
        _furn_row("f240-furn-desk-g", "dining_table", "f240-guest", "次卧学习桌", 13.0, 7.52, 0, 0, {"np3d_type": "desk", "w": 1.3, "d": 0.6, "h": 0.75}),
        _furn_row("f240-furn-ch-g", "dining_table", "f240-guest", "次卧书椅", 13.0, 8.2, 0, 180, {"np3d_type": "chair", "w": 0.48, "d": 0.48, "h": 0.85}),
        _furn_row("f240-furn-ac-g", "ac_wall", "f240-guest", "次卧空调", 10.18, 9.5, 2.2, 90),
        _furn_row("f240-furn-l-g", "light_ceiling", "f240-guest", "次卧主灯", 12.4, 9.5, 2.8, 0),
        # 10. 行政书房 [15,7]..[20,12]：仅北墙西段一扇门(16.4,7.0)，东/南/西三面实墙
        _furn_row("f240-furn-desk-st", "dining_table", "f240-study", "行政实木大书桌", 17.6, 8.8, 0, 0, {"np3d_type": "desk", "w": 1.85, "d": 0.82, "h": 0.76}),
        _furn_row("f240-furn-och-st", "dining_table", "f240-study", "书房真皮办公椅", 17.6, 9.7, 0, 180, {"np3d_type": "office_chair", "w": 0.64, "d": 0.64, "h": 1.0}),
        _furn_row("f240-furn-shf-st", "sofa_3seat", "f240-study", "书房满墙书柜", 19.55, 9.5, 0, 270, {"np3d_type": "shelf", "w": 3.0, "d": 0.4, "h": 2.2}),
        _furn_row("f240-furn-sf-st", "sofa_3seat", "f240-study", "书房会客双人沙发", 16.4, 11.2, 0, 180, {"np3d_type": "sofa", "w": 1.7, "d": 0.85, "h": 0.84}),
        _furn_row("f240-furn-ct-st", "dining_table", "f240-study", "书房茶几", 16.4, 10.1, 0, 0, {"np3d_type": "coffee_table", "w": 0.9, "d": 0.55, "h": 0.4}),
        _furn_row("f240-furn-plt-st", "sofa_3seat", "f240-study", "书房绿植", 19.2, 7.65, 0, 0, {"np3d_type": "plant", "w": 0.55, "d": 0.55, "h": 1.35}),
        _furn_row("f240-furn-l-st", "light_ceiling", "f240-study", "书房护眼灯", 17.5, 9.5, 2.8, 0),
        _furn_row("f240-furn-rad-st", "space_heater", "f240-study", "书房电暖器", 18.4, 11.81, 0.2, 180, {"np3d_type": "radiator", "w": 1.1, "d": 0.16, "h": 0.58}),
    ]
    conn.executemany(
        "INSERT INTO furniture (furniture_id, type_id, room_id, name, x, y, z, rotation, extra_json) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)",
        furniture,
    )

    devices = [
        ("f240-dev-l-liv", "f240-furn-l-liv", "f240-living", "light_ceiling", "客厅主灯", "general", 1, 28.8, {"power": True, "brightness": 80, "color_temp": 4200, "power_w": 28.8}),
        ("f240-dev-l-din", "f240-furn-l-din", "f240-dining", "light_ceiling", "餐厅吊灯", "general", 1, 25.2, {"power": True, "brightness": 70, "color_temp": 3600, "power_w": 25.2}),
        ("f240-dev-curt-liv", "f240-furn-curt-liv", "f240-living", "curtain_motor", "客厅落地窗帘", "general", 1, 0, {"position": 90, "power_w": 0}),
        ("f240-dev-ac-liv", "f240-furn-ac-liv", "f240-living", "ac_wall", "客厅中央空调", "ac", 1, 0, {"power": False, "mode": "cool", "target_temp": 26, "fan_speed": "auto", "power_w": 0}),
        ("f240-dev-sen-liv", "f240-furn-sen-liv", "f240-living", "env_sensor", "客厅环境传感器", "general", 1, 2, {"temp": 28.2, "humidity": 66, "illuminance": 280, "occupancy": True, "power_w": 2}),
        ("f240-dev-cooker", "f240-furn-cooker", "f240-kitchen", "induction_cooker", "中厨电磁炉", "kitchen", 1, 2200, {"power": True, "heat_level": 7, "power_w": 2200}),
        ("f240-dev-oven", "f240-furn-oven", "f240-kitchen", "electric_oven", "西厨嵌入式烤箱", "kitchen", 1, 0, {"power": False, "bake_temp": 180, "power_w": 0}),
        ("f240-dev-l-kit", "f240-furn-l-kit", "f240-kitchen", "light_ceiling", "厨房吸顶灯", "general", 1, 0, {"power": False, "brightness": 85, "color_temp": 5000, "power_w": 0}),
        ("f240-dev-heater-m", "f240-furn-heater-m", "f240-mbath", "water_heater", "主卫电热水器", "general", 1, 0, {"power": False, "water_temp": 52, "power_w": 0}),
        ("f240-dev-heater-p", "f240-furn-heater-p", "f240-pubbath", "water_heater", "客卫电热水器", "general", 1, 0, {"power": False, "water_temp": 48, "power_w": 0}),
        ("f240-dev-ac-m", "f240-furn-ac-m", "f240-master", "ac_wall", "主卧空调", "ac", 1, 0, {"power": False, "mode": "cool", "target_temp": 26, "fan_speed": "low", "power_w": 0}),
        ("f240-dev-l-m", "f240-furn-l-m", "f240-master", "light_ceiling", "主卧主灯", "general", 1, 0, {"power": False, "brightness": 60, "color_temp": 3200, "power_w": 0}),
        ("f240-dev-ac-g", "f240-furn-ac-g", "f240-guest", "ac_wall", "次卧空调", "ac", 1, 0, {"power": False, "mode": "cool", "target_temp": 26, "fan_speed": "auto", "power_w": 0}),
        ("f240-dev-l-g", "f240-furn-l-g", "f240-guest", "light_ceiling", "次卧主灯", "general", 1, 0, {"power": False, "brightness": 65, "color_temp": 4000, "power_w": 0}),
        ("f240-dev-l-st", "f240-furn-l-st", "f240-study", "light_ceiling", "书房护眼灯", "general", 1, 0, {"power": False, "brightness": 90, "color_temp": 5000, "power_w": 0}),
        ("f240-dev-rad-st", "f240-furn-rad-st", "f240-study", "space_heater", "书房电暖器", "general", 1, 0, {"power": False, "level": "low", "power_w": 0}),
    ]
    conn.executemany(
        """
        INSERT INTO devices (
            device_id, furniture_id, room_id, type_id, name, circuit,
            online, current_power_w, state_json, last_seen_at, updated_at
        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """,
        [(d[0], d[1], d[2], d[3], d[4], d[5], d[6], d[7], json.dumps(d[8], ensure_ascii=False), now, now) for d in devices],
    )
    conn.execute(
        "INSERT INTO device_state_logs (device_id, power_w, state_json, source, created_at) VALUES (?, ?, ?, 'init', ?)",
        ("f240-dev-cooker", 2200, json.dumps({"power": True, "heat_level": 7, "power_w": 2200}), now),
    )
    conn.execute(
        "INSERT INTO env_logs (room_id, season, outdoor_temp, temp, humidity, illuminance, occupancy, sensor_online, created_at) VALUES (?, 'summer', 34.0, 28.2, 66.0, 280.0, 1, 1, ?)",
        ("f240-living", now),
    )

    scenes = [
        (
            "scene-home",
            "回家模式",
            {
                "use_dynamic_thermal": True,
                "auto_stagger_high_power": True,
                "actions": [
                    {"deviceId": "f240-dev-l-liv", "capability": "power", "value": True, "delay_ms": 0},
                    {"deviceId": "f240-dev-l-din", "capability": "power", "value": True, "delay_ms": 0},
                    {"deviceId": "f240-dev-curt-liv", "capability": "position", "value": 100, "delay_ms": 0},
                    {"deviceId": "f240-dev-ac-liv", "capability": "power", "value": True, "delay_ms": 0},
                    {"deviceId": "f240-dev-heater-m", "capability": "power", "value": True, "delay_ms": 0},
                ],
            },
        ),
        (
            "scene-away",
            "离家模式",
            {
                "use_dynamic_thermal": False,
                "auto_stagger_high_power": False,
                "actions": [
                    {"deviceId": d[0], "capability": "power", "value": False, "delay_ms": 0}
                    for d in devices
                    if d[3] not in {"curtain_motor", "env_sensor"}
                ],
            },
        ),
        (
            "scene-sleep",
            "睡眠模式",
            {
                "use_dynamic_thermal": True,
                "is_sleep_mode": True,
                "auto_stagger_high_power": True,
                "actions": [
                    {"deviceId": "f240-dev-l-liv", "capability": "power", "value": False, "delay_ms": 0},
                    {"deviceId": "f240-dev-l-din", "capability": "power", "value": False, "delay_ms": 0},
                    {"deviceId": "f240-dev-curt-liv", "capability": "position", "value": 0, "delay_ms": 0},
                    {"deviceId": "f240-dev-ac-m", "capability": "power", "value": True, "delay_ms": 0},
                ],
            },
        ),
    ]
    conn.executemany(
        "INSERT INTO scenes (scene_id, name, config_json, updated_at) VALUES (?, ?, ?, ?)",
        [(s[0], s[1], json.dumps(s[2], ensure_ascii=False), now) for s in scenes],
    )
    conn.execute(
        """
        INSERT INTO power_safety_configs (
            config_id, max_total_power_w, warn_ratio, high_power_threshold_w,
            max_concurrent_high_power, stagger_interval_ms, unattended_cutoff_minutes,
            circuit_limits_json, updated_at
        ) VALUES ('default', 12000, 0.8, 1000, 3, 3000, 15, '{"kitchen": 4500, "ac": 6500, "general": 4000}', ?)
        """,
        (now,),
    )


def _seed_villa_320(conn: sqlite3.Connection, now: str) -> None:
    """320㎡ 复杂大双层独栋别墅（一层 160㎡ + 二层 160㎡，带上下贯通双跑楼梯与楼梯井、全独立动线门窗、零遮挡精装软装）。"""
    openings = [
        # 一层合理动线门
        _door("v320-d-f1-ld", "v320-f1-living", 1, 4.2, 1.4),      # 一层客厅 <-> 一层餐厅楼梯厅 (8.0, 4.2)
        _door("v320-d-f1-dk", "v320-f1-dining", 1, 4.2, 1.1),      # 一层餐厅 <-> 一层岛台厨房 (12.0, 4.2)
        _door("v320-d-f1-lm", "v320-f1-media", 0, 1.5, 1.0),       # 一层客厅 <-> 一层影音室 (1.5, 6.0)
        _door("v320-d-f1-db", "v320-f1-bath", 0, 1.0, 0.9),        # 一层餐厅 <-> 一层客卫家政 (11.0, 6.0)
        # 一层外墙采光窗
        _win("v320-w-f1-liv", "v320-f1-living", 3, 3.0, 2.4),
        _win("v320-w-f1-kit", "v320-f1-kitchen", 0, 2.0, 1.8, 1.05, 1.2),
        _win("v320-w-f1-med", "v320-f1-media", 2, 5.0, 2.4),
        _win("v320-w-f1-bth", "v320-f1-bath", 1, 2.0, 1.3, 1.25, 1.0),
        # 二层合理动线门（全部从二层楼梯起居厅独立进门，主卫私密嵌套在主卧套房内）
        _door("v320-d-f2-ml", "v320-f2-master", 1, 4.6, 0.95),     # 二层起居厅 <-> 二层主卧套房 (8.5, 4.6)
        _door("v320-d-f2-mmb", "v320-f2-mbath", 1, 4.6, 0.9),      # 二层主卧套房 <-> 二层奢华主卫 (3.0, 4.6)
        _door("v320-d-f2-lg", "v320-f2-guest", 0, 9.15, 0.95),     # 二层起居厅 <-> 二层次卧 (9.15, 6.0)
        _door("v320-d-f2-ls", "v320-f2-study", 0, 1.4, 0.95),      # 二层起居厅 <-> 二层独立书房 (11.2, 6.0)
        # 二层外墙采光窗
        _win("v320-w-f2-mb", "v320-f2-mbath", 3, 3.0, 1.4, 1.25, 1.0),
        _win("v320-w-f2-mas", "v320-f2-master", 0, 2.75, 2.2),
        _win("v320-w-f2-lou", "v320-f2-lounge", 1, 3.0, 2.4),
        _win("v320-w-f2-gst", "v320-f2-guest", 2, 4.9, 2.4),
        _win("v320-w-f2-std", "v320-f2-study", 2, 3.1, 2.2),
    ]
    structure = {
        "unit": "m",
        "width": 16.0,
        "depth": 10.0,
        "walls": [],
        "doors": [],
        "windows": [],
        "np3d_openings": openings,
    }
    conn.execute(
        "INSERT INTO floorplans (floorplan_id, name, data_json, updated_at) VALUES (?, ?, ?, ?)",
        ("fp-villa-320", "320㎡ 双层独栋别墅", json.dumps(structure, ensure_ascii=False), now),
    )

    rooms = [
        # 一层（floor-1）：挑高客厅、餐厅与楼梯厅、岛台厨房、家庭影音室、客卫家政间
        ("v320-f1-living", "fp-villa-320", "floor-1", "一层挑高客厅", 48.0, [[0, 0], [8, 0], [8, 6], [0, 6]]),
        ("v320-f1-dining", "fp-villa-320", "floor-1", "一层餐厅楼梯厅", 24.0, [[8, 0], [12, 0], [12, 6], [8, 6]]),
        ("v320-f1-kitchen", "fp-villa-320", "floor-1", "一层岛台厨房", 24.0, [[12, 0], [16, 0], [16, 6], [12, 6]]),
        ("v320-f1-media", "fp-villa-320", "floor-1", "一层影音室", 40.0, [[0, 6], [10, 6], [10, 10], [0, 10]]),
        ("v320-f1-bath", "fp-villa-320", "floor-1", "一层客卫家政", 24.0, [[10, 6], [16, 6], [16, 10], [10, 10]]),
        # 二层（floor-2）：西侧私密主卫 + 中间主卧套房 + 东侧楼梯起居厅（全独立动线进次卧与书房）
        ("v320-f2-mbath", "fp-villa-320", "floor-2", "二层奢华主卫", 18.0, [[0, 0], [3.0, 0], [3.0, 6], [0, 6]]),
        ("v320-f2-master", "fp-villa-320", "floor-2", "二层主卧套房", 33.0, [[3.0, 0], [8.5, 0], [8.5, 6], [3.0, 6]]),
        ("v320-f2-lounge", "fp-villa-320", "floor-2", "二层楼梯起居厅", 45.0, [[8.5, 0], [16, 0], [16, 6], [8.5, 6]]),
        ("v320-f2-guest", "fp-villa-320", "floor-2", "二层次卧", 39.2, [[0, 6], [9.8, 6], [9.8, 10], [0, 10]]),
        ("v320-f2-study", "fp-villa-320", "floor-2", "二层独立书房", 24.8, [[9.8, 6], [16, 6], [16, 10], [9.8, 10]]),
    ]
    conn.executemany(
        "INSERT INTO rooms (room_id, floorplan_id, floor_id, name, area, polygon_json) VALUES (?, ?, ?, ?, ?, ?)",
        [(r[0], r[1], r[2], r[3], r[4], json.dumps(r[5])) for r in rooms],
    )

    furniture = [
        # ---------------- 一层（floor-1） ----------------
        # 1. 一层挑高客厅 [0,0]..[8,6]：门在东偏南(8.0,4.2)和南偏西(1.5,6.0)
        _furn_row("v320-furn-sofa1", "sofa_3seat", "v320-f1-living", "一层U型真皮沙发", 4.1, 4.1, 0, 180, {"np3d_type": "sofa_u", "w": 3.3, "d": 1.95, "h": 0.86}),
        _furn_row("v320-furn-rug-f1", "sofa_3seat", "v320-f1-living", "一层客厅大地毯", 4.1, 2.7, 0, 0, {"np3d_type": "rug", "w": 3.6, "d": 2.5, "h": 0.02}),
        _furn_row("v320-furn-ct-f1", "dining_table", "v320-f1-living", "一层大理石茶几", 4.1, 2.7, 0, 0, {"np3d_type": "coffee_table", "w": 1.35, "d": 0.78, "h": 0.4}),
        _furn_row("v320-furn-tvb-f1", "sofa_3seat", "v320-f1-living", "一层客厅电视柜", 4.1, 0.52, 0, 0, {"np3d_type": "tv_board", "w": 2.8, "d": 0.46, "h": 0.46}),
        _furn_row("v320-furn-arm-f1", "sofa_3seat", "v320-f1-living", "一层客厅休闲单椅", 1.25, 2.6, 0, 80, {"np3d_type": "armchair", "w": 0.88, "d": 0.88, "h": 0.85}),
        _furn_row("v320-furn-bch-f1", "sofa_3seat", "v320-f1-living", "入户换鞋凳", 0.55, 4.1, 0, 90, {"np3d_type": "bench", "w": 1.0, "d": 0.4, "h": 0.46}),
        _furn_row("v320-furn-cr-f1", "sofa_3seat", "v320-f1-living", "入户衣帽架", 0.55, 5.2, 0, 0, {"np3d_type": "coat_rack", "w": 0.45, "d": 0.45, "h": 1.75}),
        _furn_row("v320-furn-plt-f1a", "sofa_3seat", "v320-f1-living", "客厅天堂鸟", 7.3, 0.7, 0, 0, {"np3d_type": "plant", "w": 0.58, "d": 0.58, "h": 1.55}),
        _furn_row("v320-furn-plt-f1b", "sofa_3seat", "v320-f1-living", "客厅龟背竹", 0.8, 0.7, 0, 0, {"np3d_type": "plant", "w": 0.56, "d": 0.56, "h": 1.4}),
        _furn_row("v320-furn-l-f1liv", "light_ceiling", "v320-f1-living", "一层客厅主灯", 4.0, 3.0, 2.8, 0),
        _furn_row("v320-furn-curt-f1", "curtain_motor", "v320-f1-living", "一层客厅落地帘", 0.2, 3.0, 1.5, 90),
        _furn_row("v320-furn-ac-f1", "ac_wall", "v320-f1-living", "一层客厅空调", 0.23, 1.4, 2.3, 90),
        _furn_row("v320-furn-sen-f1", "env_sensor", "v320-f1-living", "一层环境传感器", 7.91, 2.0, 1.14, 270),
        # 2. 一层餐厅楼梯厅 [8,0]..[12,6]：北侧 U 型双跑楼梯(10.0,1.35)，南侧餐桌(10.0,4.1)全面避让三扇门
        _furn_row("v320-furn-stairs", "sofa_3seat", "v320-f1-dining", "别墅双跑楼梯", 10.0, 1.35, 0, 0, {"np3d_type": "stairs_u", "w": 2.4, "d": 2.2, "h": 2.85}),
        _furn_row("v320-furn-tbl-f1", "dining_table", "v320-f1-dining", "一层六人实木餐桌", 10.0, 4.15, 0, 0, {"np3d_type": "table", "w": 1.85, "d": 0.9, "h": 0.76}),
        _furn_row("v320-furn-ch1-f1", "dining_table", "v320-f1-dining", "餐椅1", 9.35, 3.5, 0, 0, {"np3d_type": "chair", "w": 0.44, "d": 0.44, "h": 0.85}),
        _furn_row("v320-furn-ch2-f1", "dining_table", "v320-f1-dining", "餐椅2", 10.0, 3.5, 0, 0, {"np3d_type": "chair", "w": 0.44, "d": 0.44, "h": 0.85}),
        _furn_row("v320-furn-ch3-f1", "dining_table", "v320-f1-dining", "餐椅3", 10.65, 3.5, 0, 0, {"np3d_type": "chair", "w": 0.44, "d": 0.44, "h": 0.85}),
        _furn_row("v320-furn-ch4-f1", "dining_table", "v320-f1-dining", "餐椅4", 9.35, 4.8, 0, 180, {"np3d_type": "chair", "w": 0.44, "d": 0.44, "h": 0.85}),
        _furn_row("v320-furn-ch5-f1", "dining_table", "v320-f1-dining", "餐椅5", 10.0, 4.8, 0, 180, {"np3d_type": "chair", "w": 0.44, "d": 0.44, "h": 0.85}),
        _furn_row("v320-furn-ch6-f1", "dining_table", "v320-f1-dining", "餐椅6", 10.65, 4.8, 0, 180, {"np3d_type": "chair", "w": 0.44, "d": 0.44, "h": 0.85}),
        _furn_row("v320-furn-l-f1din", "light_ceiling", "v320-f1-dining", "一层餐厅吊灯", 10.0, 4.15, 2.8, 0, {"np3d_type": "lamp_pendant", "w": 0.7, "d": 0.7, "h": 0.4}),
        # 3. 一层岛台厨房 [12,0]..[16,6]：门在西偏南(12.0,4.2)，中岛与吧台凳居中偏东留足入口通道
        _furn_row("v320-furn-kit-c1", "dining_table", "v320-f1-kitchen", "厨房地柜", 12.6, 0.55, 0, 0, {"np3d_type": "kitchen", "w": 1.0, "d": 0.6, "h": 0.9}),
        _furn_row("v320-furn-kit-snk", "dining_table", "v320-f1-kitchen", "厨房水槽", 15.5, 2.1, 0, 270, {"np3d_type": "sink", "w": 1.0, "d": 0.6, "h": 0.9}),
        _furn_row("v320-furn-kit-frg", "sofa_3seat", "v320-f1-kitchen", "厨房嵌入式高柜", 15.4, 4.8, 0, 270, {"np3d_type": "kitchen_tall", "w": 0.9, "d": 0.62, "h": 2.1}),
        _furn_row("v320-furn-kit-isl", "dining_table", "v320-f1-kitchen", "厨房中岛吧台", 14.0, 2.6, 0, 0, {"np3d_type": "island", "w": 1.9, "d": 0.82, "h": 0.92}),
        _furn_row("v320-furn-bst1", "dining_table", "v320-f1-kitchen", "岛台吧凳1", 13.6, 3.3, 0, 180, {"np3d_type": "bar_stool", "w": 0.4, "d": 0.4, "h": 0.72}),
        _furn_row("v320-furn-bst2", "dining_table", "v320-f1-kitchen", "岛台吧凳2", 14.4, 3.3, 0, 180, {"np3d_type": "bar_stool", "w": 0.4, "d": 0.4, "h": 0.72}),
        _furn_row("v320-furn-cooker", "induction_cooker", "v320-f1-kitchen", "一层厨房电磁炉", 13.5, 0.55, 0.9, 0),
        _furn_row("v320-furn-oven", "electric_oven", "v320-f1-kitchen", "一层蒸烤箱", 14.8, 0.55, 0.85, 0),
        # 4. 一层家庭影音室 [0,6]..[10,10]：门在北偏西(1.5,6.0)，100寸巨幕稳挂北墙居中(5.2,6.18)零遮挡！
        _furn_row("v320-furn-sofa2", "sofa_3seat", "v320-f1-media", "影音室L型影院沙发", 5.2, 8.7, 0, 180, {"np3d_type": "sofa_l", "w": 3.0, "d": 1.75, "h": 0.85}),
        _furn_row("v320-furn-rug-med", "sofa_3seat", "v320-f1-media", "影音室吸音地毯", 5.2, 7.6, 0, 0, {"np3d_type": "rug", "w": 3.4, "d": 2.1, "h": 0.02}),
        _furn_row("v320-furn-ct-med", "dining_table", "v320-f1-media", "影音室茶几", 5.2, 7.5, 0, 0, {"np3d_type": "coffee_table", "w": 1.25, "d": 0.65, "h": 0.38}),
        _furn_row("v320-furn-tvb-med", "sofa_3seat", "v320-f1-media", "影音功放电视柜", 5.2, 6.45, 0, 0, {"np3d_type": "tv_board", "w": 2.6, "d": 0.44, "h": 0.45}),
        _furn_row("v320-furn-arm-med", "sofa_3seat", "v320-f1-media", "影音室懒人单椅", 8.6, 8.4, 0, 225, {"np3d_type": "armchair", "w": 0.88, "d": 0.88, "h": 0.85}),
        _furn_row("v320-furn-plt-med", "sofa_3seat", "v320-f1-media", "影音室绿植", 9.2, 6.75, 0, 0, {"np3d_type": "plant", "w": 0.55, "d": 0.55, "h": 1.35}),
        _furn_row("v320-furn-l-media", "light_ceiling", "v320-f1-media", "影音室氛围灯", 5.2, 8.0, 2.8, 0),
        # 5. 一层客卫家政 [10,6]..[16,10]：仅北偏西一扇门(11.0,6.0)
        _furn_row("v320-furn-b1-shw", "sofa_3seat", "v320-f1-bath", "一层淋浴房", 15.2, 6.75, 0, 0, {"np3d_type": "shower", "w": 1.15, "d": 1.15, "h": 2.1}),
        _furn_row("v320-furn-b1-snk", "dining_table", "v320-f1-bath", "一层客卫洗手台", 12.6, 6.45, 0, 0, {"np3d_type": "washbasin", "w": 1.1, "d": 0.52, "h": 0.85}),
        _furn_row("v320-furn-b1-wc", "sofa_3seat", "v320-f1-bath", "一层智能马桶", 13.7, 6.5, 0, 0, {"np3d_type": "wc", "w": 0.45, "d": 0.68, "h": 0.78}),
        _furn_row("v320-furn-b1-wsh", "sofa_3seat", "v320-f1-bath", "家政整理边柜", 11.4, 9.45, 0, 180, {"np3d_type": "sideboard", "w": 1.3, "d": 0.48, "h": 0.9}),
        _furn_row("v320-furn-b1-cab", "sofa_3seat", "v320-f1-bath", "家政储物高柜", 15.4, 8.8, 0, 270, {"np3d_type": "tall_cabinet", "w": 1.4, "d": 0.52, "h": 2.1}),
        _furn_row("v320-furn-heater1", "water_heater", "v320-f1-bath", "一层客卫热水器", 14.3, 6.29, 2.1, 0, {"np3d_type": "water_heater", "w": 0.6, "d": 0.45, "h": 0.95}),
        # ---------------- 二层（floor-2） ----------------
        # 6. 二层奢华主卫 [0,0]..[3.0,6]：仅东偏南一扇门(3.0,4.6)，私密套房主卫！
        _furn_row("v320-furn-b2-tub", "sofa_3seat", "v320-f2-mbath", "二层景观浴缸", 1.5, 0.8, 0, 0, {"np3d_type": "bathtub", "w": 1.85, "d": 0.85, "h": 0.6}),
        _furn_row("v320-furn-b2-shw", "sofa_3seat", "v320-f2-mbath", "二层主卫淋浴房", 0.75, 5.2, 0, 0, {"np3d_type": "shower", "w": 1.1, "d": 1.1, "h": 2.1}),
        _furn_row("v320-furn-b2-snk", "dining_table", "v320-f2-mbath", "二层双台盆洗手台", 2.52, 2.5, 0, 270, {"np3d_type": "washbasin", "w": 1.4, "d": 0.52, "h": 0.85}),
        _furn_row("v320-furn-b2-wc", "sofa_3seat", "v320-f2-mbath", "二层智能马桶", 0.55, 2.6, 0, 90, {"np3d_type": "wc", "w": 0.45, "d": 0.68, "h": 0.78}),
        _furn_row("v320-furn-heater2", "water_heater", "v320-f2-mbath", "二层主卫热水器", 0.34, 3.8, 2.1, 90, {"np3d_type": "water_heater", "w": 0.62, "d": 0.46, "h": 0.95}),
        # 7. 二层主卧套房 [3.0,0]..[8.5,6]：东门(8.5,4.6)，西门通主卫(3.0,4.6)，大衣柜靠东墙北段(7.95,2.0)零遮挡！
        _furn_row("v320-furn-bed-m", "bed_queen", "v320-f2-master", "二层主卧大床", 5.2, 1.45, 0, 0, {"np3d_type": "bed", "w": 2.0, "d": 2.1, "h": 0.65}),
        _furn_row("v320-furn-rug-f2m", "sofa_3seat", "v320-f2-master", "二层主卧地毯", 5.2, 2.45, 0, 0, {"np3d_type": "rug", "w": 2.9, "d": 2.1, "h": 0.02}),
        _furn_row("v320-furn-ns1-f2m", "dining_table", "v320-f2-master", "主卧左床头柜", 3.85, 0.72, 0, 0, {"np3d_type": "nightstand", "w": 0.5, "d": 0.45, "h": 0.52}),
        _furn_row("v320-furn-ns2-f2m", "dining_table", "v320-f2-master", "主卧右床头柜", 6.55, 0.72, 0, 0, {"np3d_type": "nightstand", "w": 0.5, "d": 0.45, "h": 0.52}),
        _furn_row("v320-furn-ward-f2m", "sofa_3seat", "v320-f2-master", "二层主卧步入式衣柜", 7.95, 2.1, 0, 270, {"np3d_type": "wardrobe", "w": 2.6, "d": 0.6, "h": 2.25}),
        _furn_row("v320-furn-drs-f2m", "dining_table", "v320-f2-master", "主卧梳妆台", 5.6, 5.45, 0, 180, {"np3d_type": "dresser", "w": 1.4, "d": 0.48, "h": 0.78}),
        _furn_row("v320-furn-stl-f2m", "dining_table", "v320-f2-master", "主卧梳妆凳", 5.6, 4.8, 0, 0, {"np3d_type": "stool", "w": 0.4, "d": 0.4, "h": 0.46}),
        _furn_row("v320-furn-plt-f2m", "sofa_3seat", "v320-f2-master", "主卧绿植", 3.6, 2.8, 0, 0, {"np3d_type": "plant", "w": 0.55, "d": 0.55, "h": 1.35}),
        _furn_row("v320-furn-l-f2m", "light_ceiling", "v320-f2-master", "二层主卧主灯", 5.6, 3.0, 2.8, 0),
        _furn_row("v320-furn-ac-f2m", "ac_wall", "v320-f2-master", "二层主卧空调", 3.18, 2.0, 2.2, 90),
        # 8. 二层楼梯起居厅 [8.5,0]..[16,6]：正对一层楼梯开口(10.0,1.35)，东半区会客起居
        _furn_row("v320-furn-stairwell", "sofa_3seat", "v320-f2-lounge", "二层楼梯井开口", 10.0, 1.35, 0, 0, {"np3d_type": "stairwell", "w": 2.4, "d": 2.2, "h": 0.2}),
        _furn_row("v320-furn-sf-lou", "sofa_3seat", "v320-f2-lounge", "二层起居L型沙发", 13.8, 4.1, 0, 180, {"np3d_type": "sofa_l", "w": 2.7, "d": 1.7, "h": 0.85}),
        _furn_row("v320-furn-rug-lou", "sofa_3seat", "v320-f2-lounge", "二层起居地毯", 13.7, 2.7, 0, 0, {"np3d_type": "rug", "w": 2.8, "d": 2.0, "h": 0.02}),
        _furn_row("v320-furn-ct-lou", "dining_table", "v320-f2-lounge", "二层起居茶几", 13.7, 2.6, 0, 0, {"np3d_type": "coffee_table", "w": 1.2, "d": 0.65, "h": 0.4}),
        _furn_row("v320-furn-sb-lou", "sofa_3seat", "v320-f2-lounge", "二层起居展示边柜", 13.8, 0.52, 0, 0, {"np3d_type": "sideboard", "w": 2.2, "d": 0.44, "h": 0.88}),
        _furn_row("v320-furn-plt-lou1", "sofa_3seat", "v320-f2-lounge", "起居厅琴叶榕", 15.3, 0.75, 0, 0, {"np3d_type": "plant", "w": 0.58, "d": 0.58, "h": 1.45}),
        _furn_row("v320-furn-plt-lou2", "sofa_3seat", "v320-f2-lounge", "起居厅散尾葵", 15.3, 5.2, 0, 0, {"np3d_type": "plant", "w": 0.55, "d": 0.55, "h": 1.35}),
        _furn_row("v320-furn-l-f2lou", "light_ceiling", "v320-f2-lounge", "二层起居厅主灯", 13.2, 3.0, 2.8, 0),
        # 9. 二层次卧 [0,6]..[9.8,10]：仅北偏东一扇门(9.15,6.0)，东/南/西三面实墙
        _furn_row("v320-furn-bed-g", "bed_queen", "v320-f2-guest", "二层次卧双人床", 3.4, 8.6, 0, 180, {"np3d_type": "bed", "w": 1.85, "d": 2.05, "h": 0.62}),
        _furn_row("v320-furn-ns1-f2g", "dining_table", "v320-f2-guest", "次卧左床头柜", 2.1, 9.3, 0, 180, {"np3d_type": "nightstand", "w": 0.48, "d": 0.44, "h": 0.5}),
        _furn_row("v320-furn-ns2-f2g", "dining_table", "v320-f2-guest", "次卧右床头柜", 4.7, 9.3, 0, 180, {"np3d_type": "nightstand", "w": 0.48, "d": 0.44, "h": 0.5}),
        _furn_row("v320-furn-ward-f2g", "sofa_3seat", "v320-f2-guest", "次卧大衣柜", 9.25, 8.35, 0, 270, {"np3d_type": "wardrobe", "w": 2.3, "d": 0.6, "h": 2.2}),
        _furn_row("v320-furn-dsk-f2g", "dining_table", "v320-f2-guest", "次卧书桌", 6.4, 6.52, 0, 0, {"np3d_type": "desk", "w": 1.35, "d": 0.6, "h": 0.75}),
        _furn_row("v320-furn-ch-f2g", "dining_table", "v320-f2-guest", "次卧书椅", 6.4, 7.2, 0, 180, {"np3d_type": "chair", "w": 0.48, "d": 0.48, "h": 0.85}),
        _furn_row("v320-furn-ac-f2g", "ac_wall", "v320-f2-guest", "二层次卧空调", 0.23, 8.0, 2.2, 90),
        # 10. 二层独立书房 [9.8,6]..[16,10]：仅北偏西一扇门(11.2,6.0)，东/南/西三面实墙
        _furn_row("v320-furn-dsk-st", "dining_table", "v320-f2-study", "二层行政大书桌", 13.0, 7.45, 0, 0, {"np3d_type": "desk", "w": 1.8, "d": 0.8, "h": 0.76}),
        _furn_row("v320-furn-och-st", "dining_table", "v320-f2-study", "二层书房办公椅", 13.0, 8.35, 0, 180, {"np3d_type": "office_chair", "w": 0.64, "d": 0.64, "h": 1.0}),
        _furn_row("v320-furn-shf-st", "sofa_3seat", "v320-f2-study", "二层满墙书柜", 15.55, 8.0, 0, 270, {"np3d_type": "shelf", "w": 2.8, "d": 0.4, "h": 2.2}),
        _furn_row("v320-furn-sf-st", "sofa_3seat", "v320-f2-study", "二层书房休闲沙发", 11.1, 9.0, 0, 180, {"np3d_type": "sofa", "w": 1.7, "d": 0.82, "h": 0.84}),
        _furn_row("v320-furn-ct-st", "dining_table", "v320-f2-study", "书房小茶几", 11.1, 7.95, 0, 0, {"np3d_type": "coffee_table", "w": 0.85, "d": 0.52, "h": 0.4}),
        _furn_row("v320-furn-plt-st", "sofa_3seat", "v320-f2-study", "书房散尾葵", 15.1, 6.65, 0, 0, {"np3d_type": "plant", "w": 0.52, "d": 0.52, "h": 1.35}),
        _furn_row("v320-furn-l-f2st", "light_ceiling", "v320-f2-study", "二层书房护眼灯", 13.0, 8.0, 2.8, 0),
        _furn_row("v320-furn-rad-f2st", "space_heater", "v320-f2-study", "二层书房电暖器", 13.8, 9.81, 0.2, 180, {"np3d_type": "radiator", "w": 1.1, "d": 0.16, "h": 0.58}),
    ]
    conn.executemany(
        "INSERT INTO furniture (furniture_id, type_id, room_id, name, x, y, z, rotation, extra_json) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)",
        furniture,
    )

    devices = [
        ("v320-dev-l-f1liv", "v320-furn-l-f1liv", "v320-f1-living", "light_ceiling", "一层客厅主灯", "general", 1, 28.8, {"power": True, "brightness": 80, "color_temp": 4200, "power_w": 28.8}),
        ("v320-dev-l-f1din", "v320-furn-l-f1din", "v320-f1-dining", "light_ceiling", "一层餐厅吊灯", "general", 1, 25.2, {"power": True, "brightness": 70, "color_temp": 3600, "power_w": 25.2}),
        ("v320-dev-curt-f1", "v320-furn-curt-f1", "v320-f1-living", "curtain_motor", "一层客厅落地帘", "general", 1, 0, {"position": 90, "power_w": 0}),
        ("v320-dev-ac-f1", "v320-furn-ac-f1", "v320-f1-living", "ac_wall", "一层客厅空调", "ac", 1, 0, {"power": False, "mode": "cool", "target_temp": 26, "fan_speed": "auto", "power_w": 0}),
        ("v320-dev-sen-f1", "v320-furn-sen-f1", "v320-f1-living", "env_sensor", "一层环境传感器", "general", 1, 2, {"temp": 28.0, "humidity": 64, "illuminance": 260, "occupancy": True, "power_w": 2}),
        ("v320-dev-cooker", "v320-furn-cooker", "v320-f1-kitchen", "induction_cooker", "一层厨房电磁炉", "kitchen", 1, 2200, {"power": True, "heat_level": 7, "power_w": 2200}),
        ("v320-dev-oven", "v320-furn-oven", "v320-f1-kitchen", "electric_oven", "一层蒸烤箱", "kitchen", 1, 0, {"power": False, "bake_temp": 180, "power_w": 0}),
        ("v320-dev-heater1", "v320-furn-heater1", "v320-f1-bath", "water_heater", "一层客卫热水器", "general", 1, 0, {"power": False, "water_temp": 50, "power_w": 0}),
        ("v320-dev-l-media", "v320-furn-l-media", "v320-f1-media", "light_ceiling", "影音室氛围灯", "general", 1, 0, {"power": False, "brightness": 40, "color_temp": 3000, "power_w": 0}),
        ("v320-dev-l-f2m", "v320-furn-l-f2m", "v320-f2-master", "light_ceiling", "二层主卧主灯", "general", 1, 0, {"power": False, "brightness": 65, "color_temp": 3400, "power_w": 0}),
        ("v320-dev-ac-f2m", "v320-furn-ac-f2m", "v320-f2-master", "ac_wall", "二层主卧空调", "ac", 1, 0, {"power": False, "mode": "cool", "target_temp": 26, "fan_speed": "low", "power_w": 0}),
        ("v320-dev-heater2", "v320-furn-heater2", "v320-f2-mbath", "water_heater", "二层主卫热水器", "general", 1, 0, {"power": False, "water_temp": 55, "power_w": 0}),
        ("v320-dev-l-f2lou", "v320-furn-l-f2lou", "v320-f2-lounge", "light_ceiling", "二层起居厅主灯", "general", 1, 0, {"power": False, "brightness": 75, "color_temp": 4000, "power_w": 0}),
        ("v320-dev-ac-f2g", "v320-furn-ac-f2g", "v320-f2-guest", "ac_wall", "二层次卧空调", "ac", 1, 0, {"power": False, "mode": "cool", "target_temp": 26, "fan_speed": "auto", "power_w": 0}),
        ("v320-dev-l-f2st", "v320-furn-l-f2st", "v320-f2-study", "light_ceiling", "二层书房护眼灯", "general", 1, 0, {"power": False, "brightness": 90, "color_temp": 5000, "power_w": 0}),
        ("v320-dev-rad-f2st", "v320-furn-rad-f2st", "v320-f2-study", "space_heater", "二层书房电暖器", "general", 1, 0, {"power": False, "level": "low", "power_w": 0}),
    ]
    conn.executemany(
        """
        INSERT INTO devices (
            device_id, furniture_id, room_id, type_id, name, circuit,
            online, current_power_w, state_json, last_seen_at, updated_at
        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """,
        [(d[0], d[1], d[2], d[3], d[4], d[5], d[6], d[7], json.dumps(d[8], ensure_ascii=False), now, now) for d in devices],
    )
    conn.execute(
        "INSERT INTO device_state_logs (device_id, power_w, state_json, source, created_at) VALUES (?, ?, ?, 'init', ?)",
        ("v320-dev-cooker", 2200, json.dumps({"power": True, "heat_level": 7, "power_w": 2200}), now),
    )
    conn.execute(
        "INSERT INTO env_logs (room_id, season, outdoor_temp, temp, humidity, illuminance, occupancy, sensor_online, created_at) VALUES (?, 'summer', 33.5, 28.0, 64.0, 260.0, 1, 1, ?)",
        ("v320-f1-living", now),
    )

    scenes = [
        (
            "scene-home",
            "回家模式",
            {
                "use_dynamic_thermal": True,
                "auto_stagger_high_power": True,
                "actions": [
                    {"deviceId": "v320-dev-l-f1liv", "capability": "power", "value": True, "delay_ms": 0},
                    {"deviceId": "v320-dev-l-f2lou", "capability": "power", "value": True, "delay_ms": 0},
                    {"deviceId": "v320-dev-curt-f1", "capability": "position", "value": 100, "delay_ms": 0},
                    {"deviceId": "v320-dev-ac-f1", "capability": "power", "value": True, "delay_ms": 0},
                    {"deviceId": "v320-dev-heater2", "capability": "power", "value": True, "delay_ms": 0},
                ],
            },
        ),
        (
            "scene-away",
            "离家模式",
            {
                "use_dynamic_thermal": False,
                "auto_stagger_high_power": False,
                "actions": [
                    {"deviceId": d[0], "capability": "power", "value": False, "delay_ms": 0}
                    for d in devices
                    if d[3] not in {"curtain_motor", "env_sensor"}
                ],
            },
        ),
        (
            "scene-sleep",
            "睡眠模式",
            {
                "use_dynamic_thermal": True,
                "is_sleep_mode": True,
                "auto_stagger_high_power": True,
                "actions": [
                    {"deviceId": "v320-dev-l-f1liv", "capability": "power", "value": False, "delay_ms": 0},
                    {"deviceId": "v320-dev-l-f1din", "capability": "power", "value": False, "delay_ms": 0},
                    {"deviceId": "v320-dev-curt-f1", "capability": "position", "value": 0, "delay_ms": 0},
                    {"deviceId": "v320-dev-ac-f2m", "capability": "power", "value": True, "delay_ms": 0},
                ],
            },
        ),
    ]
    conn.executemany(
        "INSERT INTO scenes (scene_id, name, config_json, updated_at) VALUES (?, ?, ?, ?)",
        [(s[0], s[1], json.dumps(s[2], ensure_ascii=False), now) for s in scenes],
    )
    conn.execute(
        """
        INSERT INTO power_safety_configs (
            config_id, max_total_power_w, warn_ratio, high_power_threshold_w,
            max_concurrent_high_power, stagger_interval_ms, unattended_cutoff_minutes,
            circuit_limits_json, updated_at
        ) VALUES ('default', 14000, 0.8, 1000, 3, 3000, 15, '{"kitchen": 5000, "ac": 7500, "general": 4500}', ?)
        """,
        (now,),
    )


def list_house_presets(conn: sqlite3.Connection) -> list[dict[str, Any]]:
    row = conn.execute("SELECT floorplan_id FROM floorplans ORDER BY updated_at DESC LIMIT 1").fetchone()
    active_fp_id = str(row["floorplan_id"]) if row else "fp-demo"
    return [{**item, "active": item["floorplan_id"] == active_fp_id} for item in HOUSE_PRESETS]


def activate_house_preset(conn: sqlite3.Connection, preset_id: str) -> dict[str, Any]:
    """在单次事务中切换当前数据库的活跃示例房屋（保留用户账号与家具类型库）。"""
    meta = next((p for p in HOUSE_PRESETS if p["preset_id"] == preset_id), None)
    if meta is None:
        raise ValueError(f"未知的示例房屋预设: {preset_id}")

    now = datetime.now(timezone.utc).isoformat()
    with conn:
        for table in ("device_state_logs", "env_logs", "devices", "furniture", "rooms", "floorplans", "scenes", "power_safety_configs"):
            conn.execute(f"DELETE FROM {table}")
        if preset_id == "demo-240":
            _seed_flat_240(conn, now)
        elif preset_id == "demo-320":
            _seed_villa_320(conn, now)

    if preset_id == "demo-120":
        demo_sql = (SQL_DIR / "seed_demo.sql").read_text(encoding="utf-8")
        conn.executescript(demo_sql)
        conn.commit()

    return meta
