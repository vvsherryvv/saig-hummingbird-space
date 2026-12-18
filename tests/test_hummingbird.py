"""End-to-end automated tests for T05 Hummingbird Creative Space Studio (#26-#29)."""
from __future__ import annotations

import io
import sys
import zipfile
from pathlib import Path

from fastapi.testclient import TestClient
from openpyxl import load_workbook
from pypdf import PdfReader

ROOT = Path(__file__).resolve().parents[1]
TEMPLATE_ROOT = ROOT / "templates" / "E_fde_workbench"
for p in (ROOT, TEMPLATE_ROOT):
    if str(p) not in sys.path:
        sys.path.insert(0, str(p))

from backend.app.hb_engine import amount_to_rmb_upper
from backend.app.main import create_app


def _client(tmp_path: Path) -> TestClient:
    app = create_app(db_path=tmp_path / "test_hb.db")
    return TestClient(app)


def test_order_26_two_venues_and_custom_generation(tmp_path: Path) -> None:
    client = _client(tmp_path)
    res = client.get("/api/hb/bootstrap")
    assert res.status_code == 200
    data = res.json()
    assert len(data["projects"]) == 2
    assert len(data["points"]) == 10
    assert data["quote"]["grand_total"] > 0
    assert data["quote"]["rmb_upper"].startswith("人民币")

    # Venue B also runs cleanly
    b2 = client.get("/api/hb/bootstrap", params={"project_id": "PRJ-JIANGTAN-2026"}).json()
    assert b2["project"]["id"] == "PRJ-JIANGTAN-2026"
    assert len(b2["points"]) == 10
    assert b2["quote"]["grand_total"] > 0

    # Effect image exists and serves
    img_res = client.get(f"/api/hb/media/{data['project']['effect_image_path']}")
    assert img_res.status_code == 200
    assert img_res.content[:8] == b"\x89PNG\r\n\x1a\n"

    # Exports: Word proposal & Excel quotation
    docx_res = client.get("/api/hb/projects/PRJ-SAIG-2026/export/plan.docx")
    assert docx_res.status_code == 200
    assert len(docx_res.content) > 5000

    # Pricebook editable & used in new venue generation
    pb_res = client.post(
        "/api/hb/pricebook",
        json={
            "sku_code": "SKU-TEST-LED",
            "name": "P2.5高清LED大屏租赁",
            "category": "视听设备",
            "material": "P2.5室内全彩LED箱体",
            "unit": "㎡",
            "unit_price": 450.0,
            "pricing_mode": "area",
            "default_bleed_mm": 0,
            "min_dpi": 72,
        },
    )
    assert pb_res.status_code == 200

    gen_res = client.post(
        "/api/hb/projects/generate",
        data={
            "name": "江岸科技新品发布会",
            "client_name": "江岸创新园",
            "venue_name": "江岸国际报告厅",
            "width_m": "22",
            "depth_m": "15",
            "brief": "200人发布会，蓝金科技风，要主舞台和签到墙",
        },
    )
    assert gen_res.status_code == 200
    gen_data = gen_res.json()
    assert len(gen_data["points"]) == 10
    assert len(gen_data["print_jobs"]) == 10
    assert gen_data["quote"]["grand_total"] > 0


def test_order_27_rmb_upper_5_errors_and_xlsx_audit(tmp_path: Path) -> None:
    assert amount_to_rmb_upper("0") == "人民币零元整"
    assert amount_to_rmb_upper("10050.05") == "人民币壹万零伍拾元零伍分"
    assert amount_to_rmb_upper("38420.50") == "人民币叁万捌仟肆佰贰拾元伍角整"

    client = _client(tmp_path)
    # 1. Inject 5 realistic errors and ensure all >= 5 are detected!
    inj = client.post("/api/hb/projects/PRJ-SAIG-2026/quote/inject-5-errors")
    assert inj.status_code == 200
    audit = inj.json()["audit"]
    assert audit["passed"] is False
    issue_types = {i["type"] for i in audit["issues"]}
    assert "MISSING_POINT" in issue_types
    assert "AREA_ERROR" in issue_types
    assert "PRICEBOOK_DRIFT" in issue_types
    assert "LINE_TOTAL_ERROR" in issue_types
    assert "UPPERCASE_MISMATCH" in issue_types
    assert audit["issue_count"] >= 5

    # 2. Export real Excel quote, corrupt 2 values, upload and verify detection
    xlsx_bytes = client.get("/api/hb/projects/PRJ-SAIG-2026/export/quote.xlsx").content
    wb = load_workbook(io.BytesIO(xlsx_bytes))
    ws = wb.active
    # Corrupt row 4 unit price & overwrite formula cells with wrong numeric values (as a manual editor would)
    ws["L4"] = 999.0
    ws["H4"] = 88.0
    ws["M4"] = 1234.0
    # Replace uppercase cell with wrong text
    for r in range(1, ws.max_row + 1):
        if ws.cell(r, 1).value == "人民币大写金额":
            ws.cell(r, 4).value = "人民币壹元整"
    buf = io.BytesIO()
    wb.save(buf)

    up = client.post(
        "/api/hb/projects/PRJ-SAIG-2026/quote/audit-xlsx",
        files={"file": ("edited_quote.xlsx", buf.getvalue(), "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")},
    )
    assert up.status_code == 200
    up_types = {i["type"] for i in up.json()["audit"]["issues"]}
    assert "PRICEBOOK_DRIFT" in up_types
    assert "AREA_ERROR" in up_types
    assert "UPPERCASE_MISMATCH" in up_types


def test_order_28_checkin_3_steps_and_visual_mismatch(tmp_path: Path) -> None:
    client = _client(tmp_path)
    # 1. Passing check-in
    r_ok = client.post(
        "/api/hb/projects/PRJ-SAIG-2026/checkins",
        data={"point_code": "HB-P09", "worker_name": "测试师傅", "demo_mode": "ok"},
    )
    assert r_ok.status_code == 200
    assert r_ok.json()["checkin"]["verdict"] == "passed"

    # 2. Obvious visual mismatch check-in
    r_bad = client.post(
        "/api/hb/projects/PRJ-SAIG-2026/checkins",
        data={"point_code": "HB-P10", "worker_name": "测试师傅", "demo_mode": "mismatch"},
    )
    assert r_bad.status_code == 200
    assert r_bad.json()["checkin"]["verdict"] == "mismatch"

    # 3. Empty wall -> missing
    r_emp = client.post(
        "/api/hb/projects/PRJ-SAIG-2026/checkins",
        data={"point_code": "HB-P10", "worker_name": "测试师傅", "demo_mode": "empty"},
    )
    assert r_emp.status_code == 200
    assert r_emp.json()["checkin"]["verdict"] == "missing"

    # 4. Progress Excel export
    prog = client.get("/api/hb/projects/PRJ-SAIG-2026/export/progress.xlsx")
    assert prog.status_code == 200
    assert len(prog.content) > 3000


def test_order_29_ten_print_pdfs_boxes_dpi_and_zip(tmp_path: Path) -> None:
    client = _client(tmp_path)
    boot = client.get("/api/hb/bootstrap").json()
    jobs = boot["print_jobs"]
    assert len(jobs) == 10
    assert all(j["dpi_ok"] for j in jobs)

    # Verify every single PDF has valid structure + MediaBox > BleedBox > TrimBox matching physical mm!
    for j in jobs:
        assert j["output_filename"].startswith(j["material_code"])
        assert f"出血{j['bleed_mm']}mm.pdf" in j["output_filename"]
        pdf_res = client.get(f"/api/hb/print-jobs/{j['id']}/pdf")
        assert pdf_res.status_code == 200
        reader = PdfReader(io.BytesIO(pdf_res.content))
        assert len(reader.pages) == 1
        page = reader.pages[0]
        user_unit = float(page.get("/UserUnit", 1.0))
        trim = page.trimbox
        bleed = page.bleedbox
        media = page.mediabox
        trim_w_mm = (float(trim.right) - float(trim.left)) * user_unit * 25.4 / 72.0
        trim_h_mm = (float(trim.top) - float(trim.bottom)) * user_unit * 25.4 / 72.0
        bleed_w_mm = (float(bleed.right) - float(bleed.left)) * user_unit * 25.4 / 72.0
        bleed_h_mm = (float(bleed.top) - float(bleed.bottom)) * user_unit * 25.4 / 72.0
        assert abs(trim_w_mm - j["width_mm"]) < 1.5
        assert abs(trim_h_mm - j["height_mm"]) < 1.5
        assert abs(bleed_w_mm - (j["width_mm"] + 2 * j["bleed_mm"])) < 1.5
        assert abs(bleed_h_mm - (j["height_mm"] + 2 * j["bleed_mm"])) < 1.5
        assert float(media.right) > float(bleed.right)

    # Verify ZIP pack contains all 10 PDFs + manifest xlsx
    zres = client.get("/api/hb/projects/PRJ-SAIG-2026/export/print-pack.zip")
    assert zres.status_code == 200
    with zipfile.ZipFile(io.BytesIO(zres.content)) as zf:
        names = zf.namelist()
        pdf_names = [n for n in names if n.endswith(".pdf")]
        assert len(pdf_names) == 10
        assert any(n.endswith(".xlsx") for n in names)
