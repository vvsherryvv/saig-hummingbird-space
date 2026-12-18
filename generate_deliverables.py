#!/usr/bin/env python3
"""Export all T05 competition deliverables: 2 venues, 10 print PDFs, and 20 Playwright screenshots (5/order)."""
from __future__ import annotations

import json
import time
import urllib.request
import zipfile
import io
from pathlib import Path
from playwright.sync_api import sync_playwright

BASE = "http://127.0.0.1:8812"
ROOT = Path(__file__).resolve().parent
DELIV = ROOT / "deliverables"


def wait_ready(timeout_s: int = 30) -> None:
    deadline = time.time() + timeout_s
    while time.time() < deadline:
        try:
            with urllib.request.urlopen(f"{BASE}/api/health", timeout=2) as resp:
                if resp.status == 200:
                    return
        except Exception:
            time.sleep(0.5)
    raise RuntimeError("8812 server did not start in time")


def fetch_bytes(url: str) -> bytes:
    with urllib.request.urlopen(url, timeout=30) as resp:
        return resp.read()


def export_static_deliverables() -> dict:
    # 1. Two complete venues (#26 deliverable)
    venue_dir = DELIV / "venue_outputs"
    venue_dir.mkdir(parents=True, exist_ok=True)
    summary = {}
    for pid, label in [
        ("PRJ-SAIG-2026", "场地A_SAIG2026主会场"),
        ("PRJ-JIANGTAN-2026", "场地B_汉口江滩品牌快闪"),
    ]:
        out = venue_dir / label
        out.mkdir(parents=True, exist_ok=True)
        boot = json.loads(fetch_bytes(f"{BASE}/api/hb/bootstrap?project_id={pid}"))
        (out / f"{label}_活动空间布置提案.docx").write_bytes(
            fetch_bytes(f"{BASE}/api/hb/projects/{pid}/export/plan.docx")
        )
        (out / f"{label}_物料清单与报价单.xlsx").write_bytes(
            fetch_bytes(f"{BASE}/api/hb/projects/{pid}/export/quote.xlsx")
        )
        (out / f"{label}_效果示意.png").write_bytes(
            fetch_bytes(f"{BASE}/api/hb/media/{boot['project']['effect_image_path']}")
        )
        summary[pid] = {
            "name": boot["project"]["name"],
            "points": len(boot["points"]),
            "subtotal": boot["quote"]["subtotal"],
            "tax_amount": boot["quote"]["tax_amount"],
            "grand_total": boot["quote"]["grand_total"],
            "rmb_upper": boot["quote"]["rmb_upper"],
        }

    # 2. 10 print PDFs (#29 deliverable)
    pdf_dir = DELIV / "print_pdfs"
    pdf_dir.mkdir(parents=True, exist_ok=True)
    zip_bytes = fetch_bytes(f"{BASE}/api/hb/projects/PRJ-SAIG-2026/export/print-pack.zip")
    with zipfile.ZipFile(io.BytesIO(zip_bytes)) as zf:
        for name in zf.namelist():
            (pdf_dir / name).write_bytes(zf.read(name))
        summary["print_pdfs"] = [n for n in zf.namelist() if n.endswith(".pdf")]

    # 3. Construction progress sheet (#28 deliverable)
    (DELIV / "SAIG主会场_施工验收进度表.xlsx").write_bytes(
        fetch_bytes(f"{BASE}/api/hb/projects/PRJ-SAIG-2026/export/progress.xlsx")
    )
    return summary


def capture_20_screenshots() -> dict:
    shots = DELIV / "screenshots"
    console_errors: list[str] = []
    page_errors: list[str] = []
    captured: dict[str, list[str]] = {}

    def snap(page, folder: str, name: str, full: bool = True) -> None:
        d = shots / folder
        d.mkdir(parents=True, exist_ok=True)
        p = d / name
        page.screenshot(path=str(p), full_page=full)
        captured.setdefault(folder, []).append(name)

    with sync_playwright() as p:
        browser = p.chromium.launch(headless=True)
        ctx = browser.new_context(viewport={"width": 1440, "height": 900})
        page = ctx.new_page()
        page.on("console", lambda m: console_errors.append(m.text) if m.type == "error" else None)
        page.on("pageerror", lambda e: page_errors.append(str(e)))

        page.goto(BASE, wait_until="networkidle")
        page.wait_for_timeout(600)

        # ---- Order #26 (5 shots) ----
        snap(page, "order_26", "01_venue_a_plan_floorplan_effect.png", full=False)
        snap(page, "order_26", "02_venue_a_bom_and_quote_full.png", full=True)
        # Switch to Venue B (汉口江滩)
        page.locator("select[aria-label='切换场地项目']").select_option("PRJ-JIANGTAN-2026")
        page.wait_for_timeout(600)
        snap(page, "order_26", "03_venue_b_jiangtan_plan_effect.png", full=False)
        # Switch back to Venue A & open Pricebook modal + Create Venue form
        page.locator("select[aria-label='切换场地项目']").select_option("PRJ-SAIG-2026")
        page.wait_for_timeout(400)
        page.get_by_role("button", name="新建场地一键出方案").click()
        page.wait_for_timeout(300)
        snap(page, "order_26", "04_new_venue_generator_form.png", full=False)
        page.get_by_role("button", name="价格表").click()
        page.wait_for_timeout(300)
        snap(page, "order_26", "05_editable_pricebook_modal.png", full=False)
        page.keyboard.press("Escape")
        page.locator("div.fixed button").first.click()
        page.wait_for_timeout(200)

        # ---- Order #27 (5 shots) ----
        page.get_by_role("button", name="报价核算").click()
        page.wait_for_timeout(400)
        snap(page, "order_27", "01_quote_audit_clean_sheet.png", full=False)
        page.get_by_role("button", name="立即全面核验").click()
        page.wait_for_timeout(400)
        snap(page, "order_27", "02_quote_audit_passed.png", full=False)
        page.get_by_role("button", name="一键注入 5 处错漏测试").click()
        page.wait_for_timeout(500)
        snap(page, "order_27", "03_five_errors_detected_banner.png", full=False)
        snap(page, "order_27", "04_five_errors_full_table.png", full=True)
        page.get_by_role("button", name="一键自动修复").click()
        page.wait_for_timeout(500)
        snap(page, "order_27", "05_autofix_restored_clean.png", full=False)

        # ---- Order #28 (5 shots: desktop + mobile 390px!) ----
        page.get_by_role("button", name="现场验收").click()
        page.wait_for_timeout(500)
        snap(page, "order_28", "01_progress_board_overview.png", full=False)
        # Submit a mismatch check-in on HB-P09
        page.locator("form select").select_option("HB-P09")
        page.get_by_role("button", name="模拟·错版不符").click()
        page.locator("form button[type='submit']").click()
        page.wait_for_timeout(600)
        snap(page, "order_28", "02_visual_mismatch_detected.png", full=False)
        # Submit a passing check-in on HB-P09
        page.get_by_role("button", name="模拟·合规实拍").click()
        page.locator("form button[type='submit']").click()
        page.wait_for_timeout(600)
        snap(page, "order_28", "03_checkin_passed_updated.png", full=False)
        snap(page, "order_28", "04_full_site_checklist.png", full=True)
        # Mobile 390px 3-step worker check-in view
        m_ctx = browser.new_context(viewport={"width": 390, "height": 844})
        m_page = m_ctx.new_page()
        m_page.goto(BASE, wait_until="networkidle")
        m_page.get_by_role("button", name="现场验收").click()
        m_page.wait_for_timeout(500)
        snap(m_page, "order_28", "05_mobile_3step_worker_checkin.png", full=True)
        m_ctx.close()

        # ---- Order #29 (5 shots) ----
        page.get_by_role("button", name="印刷出图").click()
        page.wait_for_timeout(500)
        snap(page, "order_29", "01_ten_print_pdfs_preflight_top.png", full=False)
        snap(page, "order_29", "02_ten_print_pdfs_full_list.png", full=True)
        page.get_by_role("button", name="上传新设计稿转印刷 PDF").click()
        page.wait_for_timeout(300)
        snap(page, "order_29", "03_custom_artwork_upload_panel.png", full=False)
        page.get_by_role("button", name="批量重生成全部 PDF").click()
        page.wait_for_timeout(1200)
        snap(page, "order_29", "04_batch_regenerated_status.png", full=False)
        # Render Venue B print jobs too
        page.locator("select[aria-label='切换场地项目']").select_option("PRJ-JIANGTAN-2026")
        page.wait_for_timeout(500)
        snap(page, "order_29", "05_venue_b_ten_print_pdfs.png", full=False)

        browser.close()

    report = {
        "console_errors": console_errors,
        "page_errors": page_errors,
        "captured": captured,
    }
    (shots / "qa_report.json").write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    return report


if __name__ == "__main__":
    wait_ready()
    s = export_static_deliverables()
    r = capture_20_screenshots()
    print(json.dumps({"summary": s, "qa": r}, ensure_ascii=False, indent=2))
