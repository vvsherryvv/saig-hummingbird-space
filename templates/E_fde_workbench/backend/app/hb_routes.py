"""FastAPI routes for T05 Hummingbird Creative Space Studio (#26-#29)."""
from __future__ import annotations

import json
import re
import sqlite3
import uuid
from pathlib import Path
from typing import Any
from urllib.parse import quote

from fastapi import APIRouter, File, Form, HTTPException, UploadFile
from fastapi.responses import FileResponse, Response
from pydantic import BaseModel, Field

from backend.app.hb_db import init_hb_db
from backend.app.hb_engine import (
    audit_quote,
    bj_now_str,
    build_print_pdf,
    compare_checkin_photo,
    compute_quote,
    export_plan_docx,
    export_print_pack_zip,
    export_progress_xlsx,
    export_quote_xlsx,
    generate_artwork_png,
    inject_five_errors,
    make_print_filename,
    make_simulated_checkin_photo,
    parse_quote_xlsx_bytes,
    recommended_min_dpi,
    render_effect_image,
    stamp_internal_watermark,
)


class PricebookItemIn(BaseModel):
    sku_code: str
    name: str
    category: str = "常规物料"
    material: str
    unit: str = "㎡"
    unit_price: float = Field(gt=0)
    pricing_mode: str = "area"
    default_bleed_mm: int = 10
    min_dpi: int = 72
    notes: str = ""


class PointUpdateItem(BaseModel):
    point_code: str
    name: str
    zone: str
    sku_code: str
    material: str
    width_m: float = Field(gt=0)
    height_m: float = Field(gt=0)
    qty: float = Field(gt=0)
    unit: str
    pricing_mode: str
    unit_price: float = Field(gt=0)
    x_m: float
    y_m: float
    bleed_mm: int = 10
    min_dpi: int = 72


class PointsBatchUpdate(BaseModel):
    tax_rate: float | None = None
    points: list[PointUpdateItem]


class QuoteAuditRequest(BaseModel):
    rows: list[dict[str, Any]]
    tax_rate: float = 0.06
    declared_subtotal: float | None = None
    declared_tax: float | None = None
    declared_total: float | None = None
    declared_upper: str | None = None


def _conn(db_path: Path) -> sqlite3.Connection:
    conn = sqlite3.connect(db_path)
    conn.row_factory = sqlite3.Row
    return conn


def _get_project_bundle(db_path: Path, project_id: str) -> dict[str, Any]:
    with _conn(db_path) as conn:
        proj = conn.execute("SELECT * FROM hb_projects WHERE id=?", (project_id,)).fetchone()
        if not proj:
            raise HTTPException(status_code=404, detail=f"项目不存在: {project_id}")
        points = [
            dict(r)
            for r in conn.execute(
                "SELECT * FROM hb_points WHERE project_id=? ORDER BY sort_order ASC, id ASC", (project_id,)
            ).fetchall()
        ]
        pricebook = [dict(r) for r in conn.execute("SELECT * FROM hb_pricebook ORDER BY sku_code ASC").fetchall()]
        checkins = [
            dict(r)
            for r in conn.execute(
                "SELECT * FROM hb_checkins WHERE project_id=? ORDER BY id DESC", (project_id,)
            ).fetchall()
        ]
        print_jobs = [
            dict(r)
            for r in conn.execute(
                "SELECT * FROM hb_print_jobs WHERE project_id=? ORDER BY id ASC", (project_id,)
            ).fetchall()
        ]
    proj_dict = dict(proj)
    quote_data = compute_quote(points, tax_rate=float(proj_dict["tax_rate"]))

    # Latest check-in per point for progress summary
    latest_by_point: dict[str, dict[str, Any]] = {}
    for c in checkins:
        if c["point_code"] not in latest_by_point:
            latest_by_point[c["point_code"]] = c

    progress_items: list[dict[str, Any]] = []
    passed_cnt = 0
    mismatch_cnt = 0
    missing_cnt = 0
    for p in points:
        latest = latest_by_point.get(p["point_code"])
        if latest:
            verdict = latest["verdict"]
        else:
            verdict = "missing"
        if verdict == "passed":
            passed_cnt += 1
        elif verdict == "mismatch":
            mismatch_cnt += 1
        else:
            missing_cnt += 1
        progress_items.append(
            {
                "point_code": p["point_code"],
                "name": p["name"],
                "zone": p["zone"],
                "width_m": p["width_m"],
                "height_m": p["height_m"],
                "material": p["material"],
                "x_m": p["x_m"],
                "y_m": p["y_m"],
                "verdict": verdict,
                "worker_name": latest["worker_name"] if latest else None,
                "photo_path": latest["photo_path"] if latest else None,
                "note": latest["note"] if latest else "",
                "similarity_score": latest["similarity_score"] if latest else None,
                "color_match": latest["color_match"] if latest else None,
                "edge_match": latest["edge_match"] if latest else None,
                "diff_summary": latest["diff_summary"] if latest else "尚未拍照打卡（缺项待安装）",
                "suggestion": latest["suggestion"] if latest else "请现场师傅就位安装后拍照打卡",
                "checked_at": latest["created_at"] if latest else None,
            }
        )

    total_pts = max(1, len(points))
    completion_pct = round(passed_cnt * 100.0 / total_pts, 1)
    mismatch_codes = [x["point_code"] for x in progress_items if x["verdict"] == "mismatch"]
    missing_codes = [x["point_code"] for x in progress_items if x["verdict"] == "missing"]
    manager_brief = (
        f"【蜂鸟现场搭建进度播报 · {proj_dict['name']}】截至 {bj_now_str()}，"
        f"共 {len(points)} 个点位：已完成 {passed_cnt} 个（完工率 {completion_pct}%），"
        f"与效果图不符待整改 {mismatch_cnt} 个（{', '.join(mismatch_codes) or '无'}），"
        f"缺项/未打卡 {missing_cnt} 个（{', '.join(missing_codes) or '无'}）。"
    )

    for j in print_jobs:
        j["dpi_ok"] = bool(j["dpi_ok"])
        _, std_label = recommended_min_dpi(int(j["width_mm"]), int(j["height_mm"]))
        j["dpi_standard_label"] = std_label

    return {
        "project": proj_dict,
        "points": points,
        "pricebook": pricebook,
        "quote": quote_data,
        "progress": {
            "total": len(points),
            "passed": passed_cnt,
            "mismatch": mismatch_cnt,
            "missing": missing_cnt,
            "completion_pct": completion_pct,
            "manager_brief": manager_brief,
            "items": progress_items,
            "recent_checkins": checkins[:12],
        },
        "print_jobs": print_jobs,
    }


def create_hb_router(db_path: Path, media_root: Path, llm: Any = None) -> APIRouter:
    init_hb_db(db_path, media_root)
    router = APIRouter(prefix="/api/hb", tags=["hummingbird"])

    @router.get("/bootstrap")
    def bootstrap(project_id: str | None = None) -> dict[str, Any]:
        with _conn(db_path) as conn:
            projects = [
                dict(r)
                for r in conn.execute(
                    "SELECT id, name, client_name, venue_name, event_type, style, width_m, depth_m, tax_rate, effect_image_path, updated_at FROM hb_projects ORDER BY CASE WHEN id='PRJ-SAIG-2026' THEN 0 ELSE 1 END, id ASC"
                ).fetchall()
            ]
        if not projects:
            raise HTTPException(status_code=500, detail="未初始化项目")
        active_id = project_id if project_id and any(p["id"] == project_id for p in projects) else projects[0]["id"]
        bundle = _get_project_bundle(db_path, active_id)
        return {"projects": projects, **bundle}

    # ---------- #26: Generate new venue plan ----------
    @router.post("/projects/generate")
    async def generate_project(
        name: str = Form("新活动空间布置方案"),
        client_name: str = Form("江岸区重点企业客户"),
        venue_name: str = Form("武汉会议厅（20m×14m）"),
        event_type: str = Form("品牌发布会与论坛"),
        style: str = Form("现代商务蓝金"),
        brief: str = Form("下周办一场200人发布会，需要主舞台、签到墙、迎宾门头、易拉宝与防滑地贴"),
        width_m: float = Form(20.0),
        depth_m: float = Form(14.0),
        tax_rate: float = Form(0.06),
        venue_photo: UploadFile | None = File(default=None),
        floorplan_photo: UploadFile | None = File(default=None),
    ) -> dict[str, Any]:
        pid = f"PRJ-{uuid.uuid4().hex[:6].upper()}"
        now = bj_now_str()
        venue_rel = ""
        floor_rel = ""
        venue_abs: Path | None = None

        if venue_photo and venue_photo.filename:
            raw = await venue_photo.read()
            if raw:
                venue_rel = f"uploads/{pid}_venue.jpg"
                venue_abs = media_root / venue_rel
                venue_abs.parent.mkdir(parents=True, exist_ok=True)
                venue_abs.write_bytes(raw)
        if floorplan_photo and floorplan_photo.filename:
            raw = await floorplan_photo.read()
            if raw:
                floor_rel = f"uploads/{pid}_floorplan.jpg"
                fp_abs = media_root / floor_rel
                fp_abs.parent.mkdir(parents=True, exist_ok=True)
                fp_abs.write_bytes(raw)

        # Pull current pricebook prices dynamically so user edits to pricebook immediately affect new plans!
        with _conn(db_path) as conn:
            pb = {r["sku_code"]: dict(r) for r in conn.execute("SELECT * FROM hb_pricebook").fetchall()}

        def sku_p(code: str, fallback: float) -> tuple[str, str, str, float, int, int]:
            row = pb.get(code)
            if row:
                return row["material"], row["unit"], row["pricing_mode"], float(row["unit_price"]), int(row["default_bleed_mm"]), int(row["min_dpi"])
            return "标准环保喷绘", "㎡", "area", fallback, 10, 72

        w_clamped = max(8.0, min(60.0, float(width_m)))
        d_clamped = max(6.0, min(40.0, float(depth_m)))
        stage_w = round(min(10.0, max(5.0, w_clamped * 0.42)), 1)
        stage_h = round(min(4.5, max(3.0, d_clamped * 0.25)), 1)
        sign_w = round(min(6.0, max(3.5, w_clamped * 0.24)), 1)

        template_points = [
            ("HB-P01", "主舞台主视觉背景墙", "主舞台区", "SKU-TRUSS-BG", stage_w, stage_h, 1, round(w_clamped * 0.5, 1), round(d_clamped * 0.14, 1)),
            ("HB-P02", "嘉宾签到立体打卡墙", "入口签到区", "SKU-WOOD-SIGN", sign_w, 3.0, 1, round(w_clamped * 0.2, 1), round(d_clamped * 0.84, 1)),
            ("HB-P03", "活动主题迎宾主门头", "主入口", "SKU-ARCH-GATE", round(min(5.0, w_clamped * 0.22), 1), 3.2, 1, round(w_clamped * 0.5, 1), round(d_clamped * 0.92, 1)),
            ("HB-P04", "会场功能分区导视牌", "西侧通道", "SKU-KT-BOARD", 1.2, 2.2, 2, round(w_clamped * 0.12, 1), round(d_clamped * 0.56, 1)),
            ("HB-P05", "活动议程时间表立牌", "东侧通道", "SKU-KT-BOARD", 1.2, 2.2, 2, round(w_clamped * 0.88, 1), round(d_clamped * 0.56, 1)),
            ("HB-P06", "品牌介绍易拉宝矩阵", "西侧展示廊", "SKU-ROLLUP", 0.8, 2.0, 4, round(w_clamped * 0.12, 1), round(d_clamped * 0.34, 1)),
            ("HB-P07", "嘉宾与合作方易拉宝", "东侧展示廊", "SKU-ROLLUP", 0.8, 2.0, 4, round(w_clamped * 0.88, 1), round(d_clamped * 0.34, 1)),
            ("HB-P08", "媒体采访与合影背板", "东北互动区", "SKU-MEDIA-WALL", 4.0, 2.6, 1, round(w_clamped * 0.8, 1), round(d_clamped * 0.82, 1)),
            ("HB-P09", "主通道防滑导视地贴", "中轴动线区", "SKU-FLOOR-DECAL", 4.0, 2.0, 1, round(w_clamped * 0.5, 1), round(d_clamped * 0.66, 1)),
            ("HB-P10", "席位/指引亚克力台牌", "前排与茶歇区", "SKU-ACRYLIC-SIGN", 0.4, 0.6, 10, round(w_clamped * 0.5, 1), round(d_clamped * 0.40, 1)),
        ]

        plan_summary = (
            f"针对「{venue_name}」（{w_clamped}m × {d_clamped}m）与活动需求「{brief[:60]}」，"
            f"蜂鸟方案智能体按 {style} 视觉基调规划 10 个核心空间点位：北侧核心区配置 {stage_w}×{stage_h}m 主背景墙（HB-P01），"
            f"入口区联动迎宾门头（HB-P03）与 {sign_w}×3.0m 签到打卡墙（HB-P02），中轴与两侧动线由导视展板、易拉宝矩阵及防滑地贴无缝串联。"
            f"所有点位尺寸均已自动对齐系统价格表并预生成 10 份可印刷设计原稿。"
        )
        # Optional live LLM polish when configured
        if llm and getattr(llm, "is_configured", False):
            try:
                res = llm.chat(
                    [
                        {"role": "system", "content": "你是江岸区蜂鸟创意的活动空间总策划，请用150字内精炼中文写出空间布置策略亮点，禁止编造价格数字。"},
                        {"role": "user", "content": f"项目：{name}；场地：{venue_name}（{w_clamped}x{d_clamped}m）；风格：{style}；需求：{brief}"},
                    ],
                    temperature=0.4,
                    max_tokens=260,
                )
                if res.get("text"):
                    plan_summary = res["text"].strip()
            except Exception:
                pass

        proj_dict = {
            "id": pid,
            "name": name.strip() or "新活动空间布置方案",
            "client_name": client_name.strip(),
            "venue_name": venue_name.strip(),
            "event_type": event_type.strip(),
            "brief": brief.strip(),
            "style": style.strip(),
            "width_m": w_clamped,
            "depth_m": d_clamped,
            "ceiling_m": 5.5,
            "budget": 35000.0,
            "tax_rate": float(tax_rate),
            "plan_summary": plan_summary,
        }

        pts_dicts: list[dict[str, Any]] = []
        with _conn(db_path) as conn:
            for idx, (code, pname, zone, sku, pw, ph, pqty, px, py) in enumerate(template_points, 1):
                mat, unit, mode, price, bleed, _ = sku_p(sku, 135.0)
                w_mm = max(200, int(round(pw * 1000)))
                h_mm = max(200, int(round(ph * 1000)))
                std_dpi, _ = recommended_min_dpi(w_mm, h_mm)
                conn.execute(
                    """
                    INSERT INTO hb_points
                    (project_id, point_code, name, zone, sku_code, material, width_m, height_m, qty, unit, pricing_mode, unit_price, x_m, y_m, bleed_mm, min_dpi, sort_order)
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                    """,
                    (pid, code, pname, zone, sku, mat, pw, ph, pqty, unit, mode, price, px, py, bleed, std_dpi, idx),
                )
                pts_dicts.append(
                    {
                        "point_code": code,
                        "name": pname,
                        "zone": zone,
                        "sku_code": sku,
                        "material": mat,
                        "width_m": pw,
                        "height_m": ph,
                        "qty": pqty,
                        "unit": unit,
                        "pricing_mode": mode,
                        "unit_price": price,
                        "x_m": px,
                        "y_m": py,
                        "bleed_mm": bleed,
                        "min_dpi": std_dpi,
                    }
                )
                art_rel = f"artworks/{pid}/{code}_artwork.png"
                px_w, px_h, eff_dpi = generate_artwork_png(code, pname, w_mm, h_mm, mat, idx, media_root / art_rel, std_dpi)
                out_fname = make_print_filename(code, pname, w_mm, h_mm, mat, max(3, bleed))
                pdf_rel = f"print_pdfs/{pid}/{out_fname}"
                pdf_meta = build_print_pdf(
                    media_root / art_rel, media_root / pdf_rel, code, pname, w_mm, h_mm, max(3, bleed), mat, min_dpi=std_dpi
                )
                conn.execute(
                    """
                    INSERT INTO hb_print_jobs
                    (project_id, point_code, material_code, title, width_mm, height_mm, bleed_mm, material,
                     source_image_path, source_px_w, source_px_h, effective_dpi, min_dpi, dpi_ok,
                     output_pdf_path, output_filename, status, created_at)
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 'generated', ?)
                    """,
                    (
                        pid, code, code, pname, w_mm, h_mm, max(3, bleed), mat,
                        art_rel, px_w, px_h, pdf_meta["effective_dpi"], std_dpi, 1 if pdf_meta["dpi_ok"] else 0,
                        pdf_rel, out_fname, now,
                    ),
                )

            effect_rel = f"effects/{pid}_effect.png"
            render_effect_image(proj_dict, pts_dicts, media_root / effect_rel, base_photo_path=venue_abs)
            conn.execute(
                """
                INSERT INTO hb_projects
                (id, name, client_name, venue_name, event_type, brief, style, width_m, depth_m, ceiling_m, budget, tax_rate, status,
                 venue_photo_path, floorplan_photo_path, effect_image_path, plan_summary, created_at, updated_at)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 'ready', ?, ?, ?, ?, ?, ?)
                """,
                (
                    pid, proj_dict["name"], proj_dict["client_name"], proj_dict["venue_name"],
                    proj_dict["event_type"], proj_dict["brief"], proj_dict["style"],
                    w_clamped, d_clamped, 5.5, 35000.0, float(tax_rate),
                    venue_rel, floor_rel, effect_rel, plan_summary, now, now,
                ),
            )
            conn.commit()

        return _get_project_bundle(db_path, pid)

    @router.put("/projects/{project_id}/points")
    def update_points(project_id: str, payload: PointsBatchUpdate) -> dict[str, Any]:
        now = bj_now_str()
        with _conn(db_path) as conn:
            proj = conn.execute("SELECT * FROM hb_projects WHERE id=?", (project_id,)).fetchone()
            if not proj:
                raise HTTPException(status_code=404, detail="项目不存在")
            if payload.tax_rate is not None:
                conn.execute("UPDATE hb_projects SET tax_rate=?, updated_at=? WHERE id=?", (payload.tax_rate, now, project_id))
            conn.execute("DELETE FROM hb_points WHERE project_id=?", (project_id,))
            pts_dicts: list[dict[str, Any]] = []
            for idx, pt in enumerate(payload.points, 1):
                conn.execute(
                    """
                    INSERT INTO hb_points
                    (project_id, point_code, name, zone, sku_code, material, width_m, height_m, qty, unit, pricing_mode, unit_price, x_m, y_m, bleed_mm, min_dpi, sort_order)
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                    """,
                    (
                        project_id, pt.point_code, pt.name, pt.zone, pt.sku_code, pt.material,
                        pt.width_m, pt.height_m, pt.qty, pt.unit, pt.pricing_mode, pt.unit_price,
                        pt.x_m, pt.y_m, pt.bleed_mm, pt.min_dpi, idx,
                    ),
                )
                pts_dicts.append(pt.model_dump())
            # Refresh effect image callouts
            effect_rel = proj["effect_image_path"] or f"effects/{project_id}_effect.png"
            base_abs = media_root / proj["venue_photo_path"] if proj["venue_photo_path"] else None
            render_effect_image(dict(proj), pts_dicts, media_root / effect_rel, base_photo_path=base_abs)
            conn.commit()
        return _get_project_bundle(db_path, project_id)

    # ---------- Editable Pricebook (#26 & #27 shared) ----------
    @router.get("/pricebook")
    def list_pricebook() -> list[dict[str, Any]]:
        with _conn(db_path) as conn:
            return [dict(r) for r in conn.execute("SELECT * FROM hb_pricebook ORDER BY sku_code ASC").fetchall()]

    @router.post("/pricebook")
    def upsert_pricebook(item: PricebookItemIn) -> dict[str, Any]:
        now = bj_now_str()
        with _conn(db_path) as conn:
            conn.execute(
                """
                INSERT INTO hb_pricebook (sku_code, name, category, material, unit, unit_price, pricing_mode, default_bleed_mm, min_dpi, notes, updated_at)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                ON CONFLICT(sku_code) DO UPDATE SET
                    name=excluded.name, category=excluded.category, material=excluded.material,
                    unit=excluded.unit, unit_price=excluded.unit_price, pricing_mode=excluded.pricing_mode,
                    default_bleed_mm=excluded.default_bleed_mm, min_dpi=excluded.min_dpi,
                    notes=excluded.notes, updated_at=excluded.updated_at
                """,
                (
                    item.sku_code.strip(), item.name.strip(), item.category.strip(), item.material.strip(),
                    item.unit.strip(), item.unit_price, item.pricing_mode, item.default_bleed_mm,
                    item.min_dpi, item.notes.strip(), now,
                ),
            )
            conn.commit()
        return {"ok": True, "item": item.model_dump()}

    @router.delete("/pricebook/{sku_code}")
    def delete_pricebook(sku_code: str) -> dict[str, Any]:
        with _conn(db_path) as conn:
            conn.execute("DELETE FROM hb_pricebook WHERE sku_code=?", (sku_code,))
            conn.commit()
        return {"ok": True, "sku_code": sku_code}

    # ---------- #27: Quote Audit, 5-Error Challenge, Excel Upload Audit & Auto-Fix ----------
    @router.post("/projects/{project_id}/quote/audit")
    def run_quote_audit(project_id: str, payload: QuoteAuditRequest) -> dict[str, Any]:
        bundle = _get_project_bundle(db_path, project_id)
        return audit_quote(
            rows=payload.rows,
            points=bundle["points"],
            pricebook=bundle["pricebook"],
            tax_rate=payload.tax_rate,
            declared_subtotal=payload.declared_subtotal,
            declared_tax=payload.declared_tax,
            declared_total=payload.declared_total,
            declared_upper=payload.declared_upper,
        )

    @router.post("/projects/{project_id}/quote/inject-5-errors")
    def run_inject_5_errors(project_id: str) -> dict[str, Any]:
        bundle = _get_project_bundle(db_path, project_id)
        corrupted = inject_five_errors(bundle["points"], tax_rate=float(bundle["project"]["tax_rate"]))
        report = audit_quote(
            rows=corrupted["rows"],
            points=bundle["points"],
            pricebook=bundle["pricebook"],
            tax_rate=corrupted["tax_rate"],
            declared_subtotal=corrupted["declared_subtotal"],
            declared_tax=corrupted["declared_tax"],
            declared_total=corrupted["declared_total"],
            declared_upper=corrupted["declared_upper"],
        )
        return {"corrupted": corrupted, "audit": report}

    @router.post("/projects/{project_id}/quote/audit-xlsx")
    async def run_quote_audit_xlsx(project_id: str, file: UploadFile = File(...)) -> dict[str, Any]:
        raw = await file.read()
        if not raw:
            raise HTTPException(status_code=400, detail="上传文件为空")
        try:
            parsed = parse_quote_xlsx_bytes(raw)
        except Exception as exc:
            raise HTTPException(status_code=400, detail=f"解析 Excel 失败：{exc}") from exc
        bundle = _get_project_bundle(db_path, project_id)
        report = audit_quote(
            rows=parsed["rows"],
            points=bundle["points"],
            pricebook=bundle["pricebook"],
            tax_rate=parsed["tax_rate"],
            declared_subtotal=parsed["declared_subtotal"],
            declared_tax=parsed["declared_tax"],
            declared_total=parsed["declared_total"],
            declared_upper=parsed["declared_upper"],
        )
        return {"parsed": parsed, "audit": report}

    # ---------- #28: Field Construction Check-in (<= 3 steps) ----------
    @router.post("/projects/{project_id}/checkins")
    async def submit_checkin(
        project_id: str,
        point_code: str = Form(...),
        worker_name: str = Form("陈建国师傅"),
        note: str = Form(""),
        demo_mode: str = Form(""),
        photo: UploadFile | None = File(default=None),
    ) -> dict[str, Any]:
        bundle = _get_project_bundle(db_path, project_id)
        pt = next((p for p in bundle["points"] if p["point_code"] == point_code), None)
        if not pt:
            raise HTTPException(status_code=404, detail=f"未找到点位 {point_code}")

        ref_path = media_root / f"artworks/{project_id}/{point_code}_artwork.png"
        if not ref_path.is_file():
            ref_path = media_root / bundle["project"]["effect_image_path"]

        token = uuid.uuid4().hex[:8]
        chk_rel = f"checkins/{project_id}/{point_code}_{token}.jpg"
        chk_abs = media_root / chk_rel

        if photo and photo.filename:
            raw = await photo.read()
            if not raw:
                raise HTTPException(status_code=400, detail="照片为空")
            stamp_internal_watermark(raw, chk_abs)
        elif demo_mode in ("ok", "mismatch", "empty"):
            make_simulated_checkin_photo(ref_path, demo_mode, chk_abs, f"{point_code} {pt['name']}")
        else:
            raise HTTPException(status_code=400, detail="请拍照上传现场图片，或选择现场模拟样例")

        comp = compare_checkin_photo(chk_abs, ref_path)
        now = bj_now_str()
        with _conn(db_path) as conn:
            conn.execute(
                """
                INSERT INTO hb_checkins
                (project_id, point_code, worker_name, photo_path, note, verdict, similarity_score, color_match, edge_match, diff_summary, suggestion, created_at)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    project_id, point_code, worker_name.strip() or "现场师傅", chk_rel, note.strip(),
                    comp["verdict"], comp["similarity_score"], comp["color_match"], comp["edge_match"],
                    comp["diff_summary"], comp["suggestion"], now,
                ),
            )
            conn.commit()
        updated = _get_project_bundle(db_path, project_id)
        return {"checkin": {**comp, "point_code": point_code, "photo_path": chk_rel, "created_at": now}, "progress": updated["progress"]}

    # ---------- #29: Print Prepress PDF Generation ----------
    @router.post("/projects/{project_id}/print-jobs/generate-all")
    def generate_all_print_pdfs(project_id: str, bleed_override_mm: int | None = None) -> dict[str, Any]:
        now = bj_now_str()
        with _conn(db_path) as conn:
            jobs = [dict(r) for r in conn.execute("SELECT * FROM hb_print_jobs WHERE project_id=? ORDER BY id ASC", (project_id,)).fetchall()]
            if not jobs:
                raise HTTPException(status_code=404, detail="该项目暂无印刷任务")
            for job in jobs:
                bleed = max(3, int(bleed_override_mm)) if bleed_override_mm is not None else int(job["bleed_mm"])
                out_fname = make_print_filename(
                    job["material_code"], job["title"], int(job["width_mm"]), int(job["height_mm"]), job["material"], bleed
                )
                pdf_rel = f"print_pdfs/{project_id}/{out_fname}"
                src_abs = media_root / job["source_image_path"]
                meta = build_print_pdf(
                    src_abs, media_root / pdf_rel,
                    job["material_code"], job["title"],
                    int(job["width_mm"]), int(job["height_mm"]),
                    bleed, job["material"], min_dpi=int(job["min_dpi"]),
                )
                conn.execute(
                    """
                    UPDATE hb_print_jobs
                    SET bleed_mm=?, effective_dpi=?, dpi_ok=?, output_pdf_path=?, output_filename=?, status='generated', created_at=?
                    WHERE id=?
                    """,
                    (bleed, meta["effective_dpi"], 1 if meta["dpi_ok"] else 0, pdf_rel, out_fname, now, job["id"]),
                )
            conn.commit()
        return _get_project_bundle(db_path, project_id)

    @router.post("/projects/{project_id}/print-jobs/upload")
    async def upload_custom_artwork(
        project_id: str,
        material_code: str = Form("HB-P11"),
        title: str = Form("自定义新增物料"),
        width_mm: int = Form(800),
        height_mm: int = Form(2000),
        bleed_mm: int = Form(5),
        material: str = Form("高清PP背胶过哑膜"),
        artwork: UploadFile = File(...),
    ) -> dict[str, Any]:
        raw = await artwork.read()
        if not raw:
            raise HTTPException(status_code=400, detail="设计稿图片为空")
        now = bj_now_str()
        code = re.sub(r"[^\w-]+", "", material_code.strip()) or "HB-CUSTOM"
        art_rel = f"artworks/{project_id}/{code}_custom.png"
        art_abs = media_root / art_rel
        art_abs.parent.mkdir(parents=True, exist_ok=True)
        art_abs.write_bytes(raw)

        min_dpi, _ = recommended_min_dpi(width_mm, height_mm)
        bleed = max(3, int(bleed_mm))
        out_fname = make_print_filename(code, title, width_mm, height_mm, material, bleed)
        pdf_rel = f"print_pdfs/{project_id}/{out_fname}"
        meta = build_print_pdf(art_abs, media_root / pdf_rel, code, title, width_mm, height_mm, bleed, material, min_dpi=min_dpi)

        with _conn(db_path) as conn:
            conn.execute(
                """
                INSERT INTO hb_print_jobs
                (project_id, point_code, material_code, title, width_mm, height_mm, bleed_mm, material,
                 source_image_path, source_px_w, source_px_h, effective_dpi, min_dpi, dpi_ok,
                 output_pdf_path, output_filename, status, created_at)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 'generated', ?)
                ON CONFLICT(project_id, material_code) DO UPDATE SET
                    title=excluded.title, width_mm=excluded.width_mm, height_mm=excluded.height_mm,
                    bleed_mm=excluded.bleed_mm, material=excluded.material,
                    source_image_path=excluded.source_image_path, source_px_w=excluded.source_px_w,
                    source_px_h=excluded.source_px_h, effective_dpi=excluded.effective_dpi,
                    min_dpi=excluded.min_dpi, dpi_ok=excluded.dpi_ok,
                    output_pdf_path=excluded.output_pdf_path, output_filename=excluded.output_filename,
                    status='generated', created_at=excluded.created_at
                """,
                (
                    project_id, code, code, title.strip(), width_mm, height_mm, bleed, material.strip(),
                    art_rel, meta["source_px_w"], meta["source_px_h"], meta["effective_dpi"], min_dpi,
                    1 if meta["dpi_ok"] else 0, pdf_rel, out_fname, now,
                ),
            )
            conn.commit()
        return _get_project_bundle(db_path, project_id)

    @router.get("/print-jobs/{job_id}/pdf")
    def download_print_pdf(job_id: int) -> Response:
        with _conn(db_path) as conn:
            job = conn.execute("SELECT * FROM hb_print_jobs WHERE id=?", (job_id,)).fetchone()
        if not job or not job["output_pdf_path"]:
            raise HTTPException(status_code=404, detail="印刷 PDF 不存在")
        p = media_root / job["output_pdf_path"]
        if not p.is_file():
            raise HTTPException(status_code=404, detail="PDF 文件未生成")
        fname = job["output_filename"]
        return Response(
            content=p.read_bytes(),
            media_type="application/pdf",
            headers={"Content-Disposition": f"attachment; filename*=UTF-8''{quote(fname)}"},
        )

    # ---------- Exports ----------
    @router.get("/projects/{project_id}/export/plan.docx")
    def download_plan_docx(project_id: str) -> Response:
        b = _get_project_bundle(db_path, project_id)
        eff = media_root / b["project"]["effect_image_path"] if b["project"]["effect_image_path"] else None
        data = export_plan_docx(b["project"], b["points"], b["quote"], eff)
        fname = f"{project_id}_活动空间布置与报价方案.docx"
        return Response(
            content=data,
            media_type="application/vnd.openxmlformats-officedocument.wordprocessingml.document",
            headers={"Content-Disposition": f"attachment; filename*=UTF-8''{quote(fname)}"},
        )

    @router.get("/projects/{project_id}/export/quote.xlsx")
    def download_quote_xlsx(project_id: str) -> Response:
        b = _get_project_bundle(db_path, project_id)
        data = export_quote_xlsx(b["project"], b["points"], tax_rate=float(b["project"]["tax_rate"]))
        fname = f"{project_id}_物料清单与报价单.xlsx"
        return Response(
            content=data,
            media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
            headers={"Content-Disposition": f"attachment; filename*=UTF-8''{quote(fname)}"},
        )

    @router.get("/projects/{project_id}/export/progress.xlsx")
    def download_progress_xlsx(project_id: str) -> Response:
        b = _get_project_bundle(db_path, project_id)
        data = export_progress_xlsx(b["project"], b["progress"]["items"])
        fname = f"{project_id}_施工验收进度表.xlsx"
        return Response(
            content=data,
            media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
            headers={"Content-Disposition": f"attachment; filename*=UTF-8''{quote(fname)}"},
        )

    @router.get("/projects/{project_id}/export/print-pack.zip")
    def download_print_zip(project_id: str) -> Response:
        b = _get_project_bundle(db_path, project_id)
        data = export_print_pack_zip(b["project"], b["print_jobs"], media_root)
        fname = f"{project_id}_10份印刷成品PDF打包.zip"
        return Response(
            content=data,
            media_type="application/zip",
            headers={"Content-Disposition": f"attachment; filename*=UTF-8''{quote(fname)}"},
        )

    @router.get("/media/{rel_path:path}")
    def serve_media(rel_path: str) -> Response:
        target = (media_root / rel_path).resolve()
        if not str(target).startswith(str(media_root.resolve())) or not target.is_file():
            raise HTTPException(status_code=404, detail="素材文件不存在")
        return FileResponse(target)

    return router
