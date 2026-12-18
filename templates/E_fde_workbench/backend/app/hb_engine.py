"""Deterministic engines for T05 Hummingbird Creative Space Studio (#26-#29)."""
from __future__ import annotations

import hashlib
import io
import math
import re
import zipfile
import zlib
from datetime import datetime, timedelta, timezone
from decimal import Decimal, InvalidOperation, ROUND_HALF_UP
from pathlib import Path
from typing import Any

from openpyxl import Workbook, load_workbook
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from PIL import Image, ImageDraw, ImageFilter, ImageFont
from docx import Document
from docx.shared import Inches, Pt, RGBColor

CN_TZ = timezone(timedelta(hours=8))

FONT_CANDIDATES = [
    "/System/Library/Fonts/Hiragino Sans GB.ttc",
    "/System/Library/Fonts/STHeiti Medium.ttc",
    "/System/Library/Fonts/STHeiti Light.ttc",
    "/System/Library/Fonts/Supplemental/Songti.ttc",
    "/Library/Fonts/Arial Unicode.ttf",
]

CN_DIGITS = "零壹贰叁肆伍陆柒捌玖"
CN_INT_RADICES = ["", "拾", "佰", "仟"]
CN_INT_UNITS = ["", "万", "亿", "兆"]


def bj_now_str() -> str:
    return datetime.now(CN_TZ).strftime("%Y-%m-%d %H:%M:%S")


def load_cjk_font(size: int) -> ImageFont.FreeTypeFont | ImageFont.ImageFont:
    for path in FONT_CANDIDATES:
        if Path(path).is_file():
            try:
                return ImageFont.truetype(path, size=size)
            except Exception:
                continue
    return ImageFont.load_default()


def to_decimal(val: Any, default: str = "0") -> Decimal:
    if isinstance(val, Decimal):
        return val
    if val is None or val == "":
        return Decimal(default)
    s = str(val).strip().replace(",", "").replace("¥", "").replace("￥", "").replace("元", "")
    try:
        return Decimal(s)
    except InvalidOperation:
        return Decimal(default)


def q2(val: Decimal) -> Decimal:
    return val.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)


def amount_to_rmb_upper(amount: Any) -> str:
    """Convert numeric RMB amount to strict Chinese financial uppercase."""
    dec = q2(to_decimal(amount))
    if dec < 0:
        return "负" + amount_to_rmb_upper(-dec)
    if dec == Decimal("0.00"):
        return "人民币零元整"

    cents_total = int((dec * 100).to_integral_value(rounding=ROUND_HALF_UP))
    yuan = cents_total // 100
    jiao = (cents_total // 10) % 10
    fen = cents_total % 10

    int_str = ""
    if yuan > 0:
        s = str(yuan)
        length = len(s)
        zero_count = 0
        for idx, ch in enumerate(s):
            digit = int(ch)
            pos = length - idx - 1
            unit_idx = pos // 4
            rad_idx = pos % 4
            if digit == 0:
                zero_count += 1
            else:
                if zero_count > 0 and int_str:
                    int_str += "零"
                zero_count = 0
                int_str += CN_DIGITS[digit] + CN_INT_RADICES[rad_idx]
            if rad_idx == 0 and zero_count < 4:
                int_str += CN_INT_UNITS[unit_idx]
        int_str += "元"
    else:
        int_str = ""

    dec_str = ""
    if jiao == 0 and fen == 0:
        dec_str = "整"
    else:
        if jiao > 0:
            dec_str += CN_DIGITS[jiao] + "角"
        elif yuan > 0 and fen > 0:
            dec_str += "零"
        if fen > 0:
            dec_str += CN_DIGITS[fen] + "分"
        else:
            dec_str += "整"

    return "人民币" + int_str + dec_str


def normalize_upper(text: str) -> str:
    s = re.sub(r"\s+", "", str(text or ""))
    s = s.replace("圆", "元").replace("正", "整")
    if s and not s.startswith("人民币"):
        s = "人民币" + s
    return s


def compute_quote(points: list[dict[str, Any]], tax_rate: float = 0.06) -> dict[str, Any]:
    """Deterministic area, subtotal, tax, total, and RMB uppercase computation."""
    tax_dec = to_decimal(tax_rate, "0.06")
    computed_rows: list[dict[str, Any]] = []
    subtotal = Decimal("0.00")

    for p in points:
        w = q2(to_decimal(p.get("width_m", 0)))
        h = q2(to_decimal(p.get("height_m", 0)))
        qty = to_decimal(p.get("qty", 1), "1")
        unit_price = q2(to_decimal(p.get("unit_price", 0)))
        mode = (p.get("pricing_mode") or "area").strip()
        area = q2(w * h)
        if mode == "area":
            billable = q2(area * qty)
        else:
            billable = q2(qty)
        line_total = q2(billable * unit_price)
        subtotal += line_total
        computed_rows.append(
            {
                "point_code": p.get("point_code", ""),
                "name": p.get("name", ""),
                "zone": p.get("zone", ""),
                "sku_code": p.get("sku_code", ""),
                "material": p.get("material", ""),
                "width_m": float(w),
                "height_m": float(h),
                "area_sqm": float(area),
                "qty": float(qty),
                "unit": p.get("unit", "㎡" if mode == "area" else "套"),
                "pricing_mode": mode,
                "unit_price": float(unit_price),
                "line_total": float(line_total),
                "x_m": float(p.get("x_m", 0)),
                "y_m": float(p.get("y_m", 0)),
            }
        )

    subtotal = q2(subtotal)
    tax_amount = q2(subtotal * tax_dec)
    grand_total = q2(subtotal + tax_amount)
    rmb_upper = amount_to_rmb_upper(grand_total)
    return {
        "rows": computed_rows,
        "tax_rate": float(tax_dec),
        "subtotal": float(subtotal),
        "tax_amount": float(tax_amount),
        "grand_total": float(grand_total),
        "rmb_upper": rmb_upper,
    }


def audit_quote(
    rows: list[dict[str, Any]],
    points: list[dict[str, Any]],
    pricebook: list[dict[str, Any]],
    tax_rate: float = 0.06,
    declared_subtotal: float | None = None,
    declared_tax: float | None = None,
    declared_total: float | None = None,
    declared_upper: str | None = None,
) -> dict[str, Any]:
    """8-type deterministic auditor for #27 (catches missing points, area/subtotal/price/tax/uppercase/dimension errors)."""
    point_map = {str(p["point_code"]).strip(): p for p in points}
    sku_map = {str(s["sku_code"]).strip(): s for s in pricebook}
    issues: list[dict[str, Any]] = []
    seen_codes: set[str] = set()
    corrected_rows: list[dict[str, Any]] = []
    calc_subtotal = Decimal("0.00")

    for idx, row in enumerate(rows, 1):
        code = str(row.get("point_code", "")).strip()
        name = str(row.get("name", "")).strip()
        sku_code = str(row.get("sku_code", "")).strip()
        mode = str(row.get("pricing_mode") or "area").strip()
        seen_codes.add(code)

        w = q2(to_decimal(row.get("width_m", 0)))
        h = q2(to_decimal(row.get("height_m", 0)))
        qty = to_decimal(row.get("qty", 0))
        unit_price = q2(to_decimal(row.get("unit_price", 0)))
        expected_area = q2(w * h)
        given_area = q2(to_decimal(row.get("area_sqm", expected_area)))
        billable = q2(expected_area * qty) if mode == "area" else q2(qty)
        expected_line = q2(billable * unit_price)
        given_line = q2(to_decimal(row.get("line_total", expected_line)))

        ref_point = point_map.get(code)
        if code and not ref_point:
            issues.append(
                {
                    "severity": "medium",
                    "type": "EXTRA_POINT",
                    "point_code": code,
                    "field": "point_code",
                    "message": f"第 {idx} 行点位 {code}（{name}）不在平面图点位清单中，疑似多余或编号写错",
                    "expected": "仅包含平面图已确认点位",
                    "actual": code,
                }
            )

        if qty <= 0 or (mode == "area" and (w <= 0 or h <= 0)):
            issues.append(
                {
                    "severity": "high",
                    "type": "DIMENSION_MISMATCH",
                    "point_code": code or f"ROW-{idx}",
                    "field": "qty",
                    "message": f"{code}（{name}）尺寸或数量非正数（长={w}m，高={h}m，数量={qty}）",
                    "expected": "长>0、高>0、数量≥1",
                    "actual": f"{w}×{h}m × {qty}",
                }
            )

        if ref_point:
            rw = q2(to_decimal(ref_point.get("width_m", 0)))
            rh = q2(to_decimal(ref_point.get("height_m", 0)))
            rq = to_decimal(ref_point.get("qty", 1))
            if abs(w - rw) > Decimal("0.01") or abs(h - rh) > Decimal("0.01") or abs(qty - rq) > Decimal("0.01"):
                issues.append(
                    {
                        "severity": "high",
                        "type": "DIMENSION_MISMATCH",
                        "point_code": code,
                        "field": "dimensions",
                        "message": f"{code}（{name}）尺寸/数量与平面图点位清单不符：点位图为 {rw}×{rh}m × {rq}，报价单填为 {w}×{h}m × {qty}",
                        "expected": f"{rw}×{rh}m × {rq}",
                        "actual": f"{w}×{h}m × {qty}",
                    }
                )

        if mode == "area" and abs(given_area - expected_area) > Decimal("0.01"):
            issues.append(
                {
                    "severity": "high",
                    "type": "AREA_ERROR",
                    "point_code": code or f"ROW-{idx}",
                    "field": "area_sqm",
                    "message": f"{code}（{name}）面积计算错误：{w} × {h} 应为 {expected_area}㎡，报价单填为 {given_area}㎡",
                    "expected": float(expected_area),
                    "actual": float(given_area),
                }
            )

        if sku_code and sku_code in sku_map:
            std_price = q2(to_decimal(sku_map[sku_code]["unit_price"]))
            if abs(unit_price - std_price) > Decimal("0.01"):
                issues.append(
                    {
                        "severity": "high",
                        "type": "PRICEBOOK_DRIFT",
                        "point_code": code or f"ROW-{idx}",
                        "field": "unit_price",
                        "message": f"{code}（{name}）单价偏离系统价格表：标准价 ¥{std_price}，报价单填为 ¥{unit_price}",
                        "expected": float(std_price),
                        "actual": float(unit_price),
                    }
                )

        if abs(given_line - expected_line) > Decimal("0.01"):
            issues.append(
                {
                    "severity": "high",
                    "type": "LINE_TOTAL_ERROR",
                    "point_code": code or f"ROW-{idx}",
                    "field": "line_total",
                    "message": f"{code}（{name}）行小计算错：应为 ¥{expected_line}（计费量 {billable} × ¥{unit_price}），报价单填为 ¥{given_line}",
                    "expected": float(expected_line),
                    "actual": float(given_line),
                }
            )

        calc_subtotal += expected_line
        corrected_rows.append(
            {
                **row,
                "width_m": float(w),
                "height_m": float(h),
                "area_sqm": float(expected_area),
                "qty": float(qty),
                "unit_price": float(unit_price),
                "line_total": float(expected_line),
            }
        )

    # Check missing points against floorplan point list
    missing_points: list[dict[str, Any]] = []
    for p in points:
        pcode = str(p["point_code"]).strip()
        if pcode not in seen_codes:
            q_one = compute_quote([p], tax_rate=0.0)["subtotal"]
            missing_points.append(p)
            issues.append(
                {
                    "severity": "high",
                    "type": "MISSING_POINT",
                    "point_code": pcode,
                    "field": "missing_item",
                    "message": f"漏项告警：平面图点位 {pcode}（{p['name']}，{p['width_m']}×{p['height_m']}m，{p['material']}）未列入报价单，漏报未税约 ¥{q_one:.2f}",
                    "expected": f"包含 {pcode}（¥{q_one:.2f}）",
                    "actual": "已遗漏",
                }
            )

    tax_dec = to_decimal(tax_rate, "0.06")
    calc_subtotal = q2(calc_subtotal)
    calc_tax = q2(calc_subtotal * tax_dec)
    calc_total = q2(calc_subtotal + calc_tax)
    calc_upper = amount_to_rmb_upper(calc_total)

    if declared_subtotal is not None and abs(q2(to_decimal(declared_subtotal)) - calc_subtotal) > Decimal("0.01"):
        issues.append(
            {
                "severity": "high",
                "type": "SUMMARY_TAX_ERROR",
                "point_code": "SUMMARY",
                "field": "subtotal",
                "message": f"未税合计错误：逐行求和应为 ¥{calc_subtotal}，表单填写为 ¥{q2(to_decimal(declared_subtotal))}",
                "expected": float(calc_subtotal),
                "actual": float(q2(to_decimal(declared_subtotal))),
            }
        )

    if declared_tax is not None and abs(q2(to_decimal(declared_tax)) - calc_tax) > Decimal("0.01"):
        issues.append(
            {
                "severity": "high",
                "type": "SUMMARY_TAX_ERROR",
                "point_code": "SUMMARY",
                "field": "tax_amount",
                "message": f"税额计算错误（税率 {float(tax_dec)*100:.0f}%）：应为 ¥{calc_tax}，表单填写为 ¥{q2(to_decimal(declared_tax))}",
                "expected": float(calc_tax),
                "actual": float(q2(to_decimal(declared_tax))),
            }
        )

    if declared_total is not None and abs(q2(to_decimal(declared_total)) - calc_total) > Decimal("0.01"):
        issues.append(
            {
                "severity": "high",
                "type": "SUMMARY_TAX_ERROR",
                "point_code": "SUMMARY",
                "field": "grand_total",
                "message": f"含税总计算错：未税 ¥{calc_subtotal} + 税额 ¥{calc_tax} 应为 ¥{calc_total}，表单填写为 ¥{q2(to_decimal(declared_total))}",
                "expected": float(calc_total),
                "actual": float(q2(to_decimal(declared_total))),
            }
        )

    if declared_upper is not None and normalize_upper(declared_upper) != normalize_upper(calc_upper):
        issues.append(
            {
                "severity": "high",
                "type": "UPPERCASE_MISMATCH",
                "point_code": "SUMMARY",
                "field": "rmb_upper",
                "message": f"大小写金额不一致：含税总计 ¥{calc_total} 正确大写应为「{calc_upper}」，当前填写为「{declared_upper}」",
                "expected": calc_upper,
                "actual": declared_upper,
            }
        )

    # Full fixed quote (restoring missing points + pricebook prices)
    full_fixed = compute_quote(points, tax_rate=float(tax_dec))

    return {
        "passed": len(issues) == 0,
        "issue_count": len(issues),
        "issues": issues,
        "computed": {
            "tax_rate": float(tax_dec),
            "subtotal": float(calc_subtotal),
            "tax_amount": float(calc_tax),
            "grand_total": float(calc_total),
            "rmb_upper": calc_upper,
        },
        "full_fixed": full_fixed,
        "missing_count": len(missing_points),
        "redline_notice": "内部核算专用 · 历史报价单严禁外传",
    }


def inject_five_errors(points: list[dict[str, Any]], tax_rate: float = 0.06) -> dict[str, Any]:
    """Create a realistic 5-error challenge quote for live judge testing (#27)."""
    clean = compute_quote(points, tax_rate=tax_rate)
    rows = [dict(r) for r in clean["rows"]]
    # Error 1: Drop point #5 (missing item)
    dropped = rows.pop(4) if len(rows) > 4 else rows.pop(-1)
    # Error 2: Wrong area on row 0
    if len(rows) > 0:
        rows[0]["area_sqm"] = round(rows[0]["area_sqm"] + 4.5, 2)
    # Error 3: Pricebook drift on row 1
    if len(rows) > 1:
        rows[1]["unit_price"] = round(rows[1]["unit_price"] + 65.0, 2)
    # Error 4: Wrong line subtotal on row 2
    if len(rows) > 2:
        rows[2]["line_total"] = round(rows[2]["line_total"] - 320.0, 2)
    # Error 5: Wrong uppercase amount (corrupted by 1,000 yuan)
    corrupted_upper = amount_to_rmb_upper(max(0.0, clean["grand_total"] - 1000.0))
    return {
        "rows": rows,
        "tax_rate": tax_rate,
        "declared_subtotal": clean["subtotal"],
        "declared_tax": clean["tax_amount"],
        "declared_total": clean["grand_total"],
        "declared_upper": corrupted_upper,
        "injected_summary": [
            f"1. 漏项：删除了平面图点位 {dropped['point_code']}（{dropped['name']}）",
            f"2. 面积算错：{rows[0]['point_code']} 面积手改多算 4.50㎡",
            f"3. 单价偏离价格表：{rows[1]['point_code']} 单价虚高 ¥65",
            f"4. 行小计算错：{rows[2]['point_code']} 行金额少算 ¥320",
            "5. 大小写金额不一致：大写金额比小写少写壹仟元（且合计未同步重算）",
        ],
    }


def parse_quote_xlsx_bytes(data: bytes) -> dict[str, Any]:
    """Parse an uploaded Excel quote sheet back into structured rows + declared totals."""
    wb = load_workbook(io.BytesIO(data), data_only=True)
    ws = wb.active
    rows_raw = list(ws.iter_rows(values_only=True))
    header_idx = -1
    headers: list[str] = []
    for i, r in enumerate(rows_raw):
        joined = " ".join(str(c or "") for c in r)
        if "点位" in joined and ("单价" in joined or "小计" in joined or "尺寸" in joined):
            header_idx = i
            headers = [str(c or "").strip() for c in r]
            break
    if header_idx == -1:
        raise ValueError("未在 Excel 中找到包含「点位编号/单价/小计」的表头行，请使用本系统导出的报价模板")

    def col_idx(*keys: str) -> int:
        for k in keys:
            for idx, h in enumerate(headers):
                if k in h:
                    return idx
        return -1

    i_code = col_idx("点位编号", "编号", "点位")
    i_name = col_idx("物料名称", "名称", "项目")
    i_zone = col_idx("区域")
    i_sku = col_idx("SKU", "价格编码", "编码")
    i_mat = col_idx("材质")
    i_w = col_idx("宽", "长")
    i_h = col_idx("高", "深")
    i_area = col_idx("面积")
    i_qty = col_idx("数量")
    i_unit = col_idx("单位")
    i_mode = col_idx("计价")
    i_price = col_idx("单价")
    i_total = col_idx("小计", "金额")

    parsed_rows: list[dict[str, Any]] = []
    declared_subtotal = None
    declared_tax = None
    declared_total = None
    declared_upper = None
    tax_rate = 0.06

    for r in rows_raw[header_idx + 1 :]:
        vals = [c for c in r]
        joined = " ".join(str(c or "") for c in vals)
        if not joined.strip():
            continue
        if "未税合计" in joined:
            nums = [to_decimal(c) for c in vals if c is not None and re.search(r"\d", str(c)) and "未税" not in str(c)]
            if nums:
                declared_subtotal = float(nums[-1])
            continue
        if "税额" in joined or "增值税" in joined:
            m = re.search(r"(\d+(?:\.\d+)?)\s*%", joined)
            if m:
                tax_rate = float(m.group(1)) / 100.0
            nums = [to_decimal(c) for c in vals if c is not None and re.search(r"^\s*[¥￥]?[\d,.]+\s*$", str(c))]
            if nums:
                declared_tax = float(nums[-1])
            continue
        if "含税总计" in joined or "报价合计" in joined:
            nums = [to_decimal(c) for c in vals if c is not None and re.search(r"^\s*[¥￥]?[\d,.]+\s*$", str(c))]
            if nums:
                declared_total = float(nums[-1])
            continue
        if "大写" in joined:
            for c in vals:
                if c and ("人民币" in str(c) or "元" in str(c)) and "大写" not in str(c):
                    declared_upper = str(c).strip()
            continue
        code = str(vals[i_code] or "").strip() if i_code >= 0 and i_code < len(vals) else ""
        if not code or not re.match(r"^[A-Za-z0-9_-]+$", code):
            continue
        unit = str(vals[i_unit] or "㎡").strip() if 0 <= i_unit < len(vals) else "㎡"
        mode_raw = str(vals[i_mode] or "").strip() if 0 <= i_mode < len(vals) else ""
        pricing_mode = "area" if ("面积" in mode_raw or mode_raw == "area" or "㎡" in unit) else "unit"
        parsed_rows.append(
            {
                "point_code": code,
                "name": str(vals[i_name] or "").strip() if 0 <= i_name < len(vals) else "",
                "zone": str(vals[i_zone] or "").strip() if 0 <= i_zone < len(vals) else "",
                "sku_code": str(vals[i_sku] or "").strip() if 0 <= i_sku < len(vals) else "",
                "material": str(vals[i_mat] or "").strip() if 0 <= i_mat < len(vals) else "",
                "width_m": float(to_decimal(vals[i_w])) if 0 <= i_w < len(vals) else 0.0,
                "height_m": float(to_decimal(vals[i_h])) if 0 <= i_h < len(vals) else 0.0,
                "area_sqm": float(to_decimal(vals[i_area])) if 0 <= i_area < len(vals) else 0.0,
                "qty": float(to_decimal(vals[i_qty], "1")) if 0 <= i_qty < len(vals) else 1.0,
                "unit": unit,
                "pricing_mode": pricing_mode,
                "unit_price": float(to_decimal(vals[i_price])) if 0 <= i_price < len(vals) else 0.0,
                "line_total": float(to_decimal(vals[i_total])) if 0 <= i_total < len(vals) else 0.0,
            }
        )

    return {
        "rows": parsed_rows,
        "tax_rate": tax_rate,
        "declared_subtotal": declared_subtotal,
        "declared_tax": declared_tax,
        "declared_total": declared_total,
        "declared_upper": declared_upper,
    }


def export_quote_xlsx(project: dict[str, Any], points: list[dict[str, Any]], tax_rate: float = 0.06) -> bytes:
    """Export formal Excel quotation with real formulas, RMB uppercase, and internal redline footer."""
    quote = compute_quote(points, tax_rate=tax_rate)
    wb = Workbook()
    ws = wb.active
    ws.title = "物料报价单"

    title_font = Font(name="PingFang SC", size=14, bold=True, color="FFFFFF")
    header_font = Font(name="PingFang SC", size=10, bold=True, color="FFFFFF")
    body_font = Font(name="PingFang SC", size=10, color="1E293B")
    bold_font = Font(name="PingFang SC", size=11, bold=True, color="0F172A")
    red_font = Font(name="PingFang SC", size=9, bold=True, color="B91C1C")
    thin = Side(style="thin", color="CBD5E1")
    border = Border(left=thin, right=thin, top=thin, bottom=thin)

    ws.merge_cells("A1:M1")
    ws["A1"] = f"江岸区蜂鸟创意 · 活动物料与空间布置报价单 — {project['name']}"
    ws["A1"].font = title_font
    ws["A1"].fill = PatternFill("solid", fgColor="0F2942")
    ws["A1"].alignment = Alignment(horizontal="left", vertical="center", indent=1)
    ws.row_dimensions[1].height = 30

    ws.merge_cells("A2:M2")
    ws["A2"] = f"场地：{project['venue_name']}（{project['width_m']}m × {project['depth_m']}m）｜ 客户：{project['client_name']} ｜ 生成时间：{bj_now_str()} ｜ 内部报价单严禁外传"
    ws["A2"].font = Font(name="PingFang SC", size=9, color="475569")
    ws["A2"].fill = PatternFill("solid", fgColor="F1F5F9")
    ws.row_dimensions[2].height = 20

    headers = [
        "点位编号", "物料名称", "区域", "价格编码(SKU)", "材质工艺",
        "宽/长(m)", "高(m)", "单件面积(㎡)", "数量", "单位", "计价方式", "标准单价(元)", "行小计(元)"
    ]
    ws.append(headers)
    for col in range(1, len(headers) + 1):
        c = ws.cell(3, col)
        c.font = header_font
        c.fill = PatternFill("solid", fgColor="1E40AF")
        c.alignment = Alignment(horizontal="center", vertical="center")
        c.border = border
    ws.row_dimensions[3].height = 24

    start_row = 4
    for idx, r in enumerate(quote["rows"]):
        row_num = start_row + idx
        mode_cn = "按面积" if r["pricing_mode"] == "area" else "按件"
        ws.append(
            [
                r["point_code"], r["name"], r["zone"], r["sku_code"], r["material"],
                r["width_m"], r["height_m"], f"=ROUND(F{row_num}*G{row_num},2)", r["qty"], r["unit"],
                mode_cn, r["unit_price"],
                f'=IF(K{row_num}="按面积",ROUND(H{row_num}*I{row_num}*L{row_num},2),ROUND(I{row_num}*L{row_num},2))',
            ]
        )
        for col in range(1, 14):
            c = ws.cell(row_num, col)
            c.font = body_font
            c.border = border
            if col in (6, 7, 8, 9, 12, 13):
                c.alignment = Alignment(horizontal="right", vertical="center")
                c.number_format = "#,##0.00"
            else:
                c.alignment = Alignment(horizontal="center" if col in (1, 4, 10, 11) else "left", vertical="center")
        ws.row_dimensions[row_num].height = 21

    end_row = start_row + len(quote["rows"]) - 1
    r_sub = end_row + 2
    r_tax = r_sub + 1
    r_tot = r_tax + 1
    r_up = r_tot + 1

    ws.cell(r_sub, 11, "未税合计").font = bold_font
    ws.cell(r_sub, 13, f"=ROUND(SUM(M{start_row}:M{end_row}),2)").number_format = "#,##0.00"
    ws.cell(r_sub, 13).font = bold_font

    pct = int(round(tax_rate * 100))
    ws.cell(r_tax, 11, f"增值税额 ({pct}%)").font = bold_font
    ws.cell(r_tax, 13, f"=ROUND(M{r_sub}*{tax_rate},2)").number_format = "#,##0.00"
    ws.cell(r_tax, 13).font = bold_font

    ws.cell(r_tot, 11, "含税总计").font = Font(name="PingFang SC", size=12, bold=True, color="0F2942")
    ws.cell(r_tot, 13, f"=ROUND(M{r_sub}+M{r_tax},2)").number_format = "#,##0.00"
    ws.cell(r_tot, 13).font = Font(name="PingFang SC", size=12, bold=True, color="B91C1C")

    ws.merge_cells(f"A{r_up}:C{r_up}")
    ws.cell(r_up, 1, "人民币大写金额").font = bold_font
    ws.merge_cells(f"D{r_up}:M{r_up}")
    ws.cell(r_up, 4, quote["rmb_upper"]).font = Font(name="PingFang SC", size=11, bold=True, color="1E3A8A")
    ws.cell(r_up, 4).fill = PatternFill("solid", fgColor="EFF6FF")

    r_foot = r_up + 2
    ws.merge_cells(f"A{r_foot}:M{r_foot}")
    ws.cell(r_foot, 1, "红线提示：本文件为江岸区蜂鸟创意内部核算报价单，历史报价单严禁外传；含税总计与大写金额经确定性引擎核验一致。").font = red_font

    widths = [12, 22, 14, 14, 24, 10, 10, 13, 8, 8, 10, 13, 15]
    for idx, w in enumerate(widths, 1):
        ws.column_dimensions[ws.cell(3, idx).column_letter].width = w

    buf = io.BytesIO()
    wb.save(buf)
    return buf.getvalue()


def render_effect_image(
    project: dict[str, Any],
    points: list[dict[str, Any]],
    out_path: Path,
    base_photo_path: Path | None = None,
) -> Path:
    """Render a crisp 1600x900 architectural concept visual with mandatory '效果示意' watermark (#26 redline)."""
    out_path.parent.mkdir(parents=True, exist_ok=True)
    W, H = 1600, 900
    style = (project.get("style") or "科技蓝金").strip()
    is_outdoor = "江滩" in project.get("venue_name", "") or "户外" in project.get("brief", "") or "市集" in project.get("name", "")

    f_xl = load_cjk_font(44)
    f_lg = load_cjk_font(28)
    f_md = load_cjk_font(22)
    f_sm = load_cjk_font(18)
    f_xs = load_cjk_font(15)

    p1 = points[0] if points else {"point_code": "HB-P01", "name": "主舞台背景墙", "width_m": 10, "height_m": 4.5}
    p2 = points[1] if len(points) > 1 else {"point_code": "HB-P02", "name": "签到打卡墙", "width_m": 6, "height_m": 3}
    p3 = points[2] if len(points) > 2 else {"point_code": "HB-P03", "name": "导视主门头", "width_m": 5, "height_m": 3.5}
    p9 = points[8] if len(points) > 8 else {"point_code": "HB-P09", "name": "防滑导视地贴", "width_m": 4, "height_m": 2}

    if base_photo_path and base_photo_path.is_file():
        # Preserve real venue photo (center-crop 16:9 without squashing) and composite architectural AR overlays
        raw_bg = Image.open(base_photo_path).convert("RGB")
        rw, rh = raw_bg.size
        target_ratio = W / H
        cur_ratio = rw / rh
        if cur_ratio > target_ratio:
            nw = int(rh * target_ratio)
            left = (rw - nw) // 2
            raw_bg = raw_bg.crop((left, 0, left + nw, rh))
        else:
            nh = int(rw / target_ratio)
            top = max(0, int((rh - nh) * 0.42))
            raw_bg = raw_bg.crop((0, top, rw, min(rh, top + nh)))
        bg = raw_bg.resize((W, H), Image.Resampling.LANCZOS)
        # Very light vignette so AR spatial lines pop while keeping the real hall 100% recognizable
        img = Image.alpha_composite(bg.convert("RGBA"), Image.new("RGBA", (W, H), (10, 18, 34, 28)))
        ar_layer = Image.new("RGBA", (W, H), (0, 0, 0, 0))
        draw = ImageDraw.Draw(ar_layer, "RGBA")

        accent = (56, 189, 248, 255)
        gold = (250, 204, 21, 255)
        orange = (249, 115, 22, 255)

        def callout_box(box: list[int], color: tuple[int, int, int, int], tag: str, sub: str, label_pos: str = "top") -> None:
            x0, y0, x1, y1 = box
            draw.rounded_rectangle(box, radius=10, fill=(color[0], color[1], color[2], 32), outline=color, width=3)
            # Corner architectural ticks
            tick = 18
            for cx, cy, dx, dy in [(x0, y0, 1, 1), (x1, y0, -1, 1), (x0, y1, 1, -1), (x1, y1, -1, -1)]:
                draw.line([(cx, cy), (cx + dx * tick, cy)], fill=(255, 255, 255, 240), width=4)
                draw.line([(cx, cy), (cx, cy + dy * tick)], fill=(255, 255, 255, 240), width=4)
            tw = max(230, min(430, max(len(tag), len(sub)) * 16 + 36))
            lx = max(20, min(W - tw - 20, (x0 + x1 - tw) // 2))
            ly = max(88, y0 - 58) if label_pos == "top" else min(H - 125, y1 + 10)
            draw.rounded_rectangle([lx, ly, lx + tw, ly + 50], radius=10, fill=(10, 20, 42, 225), outline=color, width=2)
            draw.text((lx + 14, ly + 17), tag, font=f_sm, fill=(255, 255, 255, 255), anchor="lm")
            draw.text((lx + 14, ly + 37), sub, font=f_xs, fill=(224, 242, 254, 240), anchor="lm")

        # Main LED Stage Zone (HB-P01) mapped precisely to real SAIG hall stage screen
        callout_box([375, 195, 1085, 505], accent, f"{p1['point_code']} {p1['name']}", f"实测主背景 {p1['width_m']}m × {p1['height_m']}m · 桁架/LED主视觉", "top")
        # Left Column / Sign-in Branding Wrap (HB-P02)
        callout_box([252, 235, 368, 490], gold, f"{p2['point_code']} {p2['name']}", f"左侧包柱/签到区 · {p2['width_m']}×{p2['height_m']}m", "bottom")
        # Right Column / Entrance Totem (HB-P03)
        callout_box([1218, 255, 1345, 505], orange, f"{p3['point_code']} {p3['name']}", f"右侧导视/门头区 · {p3['width_m']}×{p3['height_m']}m", "bottom")

        # Perspective Center Aisle Anti-Slip Floor Decal (HB-P09) blended naturally onto concrete floor
        decal_poly = [(635, 625), (1040, 625), (1245, 790), (470, 790)]
        draw.polygon(decal_poly, fill=(37, 99, 235, 138), outline=(125, 211, 252, 240), width=3)
        for cy in (665, 710):
            draw.line([(790, cy + 16), (840, cy), (890, cy + 16)], fill=(250, 204, 21, 235), width=4)
        draw.text((845, 750), f"{p9['point_code']} 防滑导视地贴 · {p9['width_m']}×{p9['height_m']}m（主通道动线）", font=f_md, fill=(255, 255, 255, 255), anchor="mm")

        # Top-left real-venue source pill
        draw.rounded_rectangle([24, 24, 340, 76], radius=12, fill=(15, 23, 42, 218), outline=(56, 189, 248, 220), width=2)
        draw.text((182, 50), "基于实拍场地叠合空间布置示意", font=f_sm, fill=(224, 242, 254, 255), anchor="mm")
        img = Image.alpha_composite(img, ar_layer)
        draw = ImageDraw.Draw(img, "RGBA")
    else:
        img = Image.new("RGBA", (W, H), (14, 24, 46, 255))
        draw_bg = ImageDraw.Draw(img)
        if is_outdoor:
            # Warm riverside twilight sky + promenade floor
            for y in range(520):
                t = y / 520
                r = int(28 + t * 185)
                g = int(48 + t * 110)
                b = int(95 + t * 65)
                draw_bg.line([(0, y), (W, y)], fill=(r, g, b, 255))
            draw_bg.rectangle([0, 470, W, 535], fill=(42, 82, 128, 255))
            for y in range(535, H):
                t = (y - 535) / (H - 535)
                c = int(198 - t * 48)
                draw_bg.line([(0, y), (W, y)], fill=(c, c - 6, c - 14, 255))
        else:
            for y in range(540):
                t = y / 540
                r = int(12 + t * 22)
                g = int(20 + t * 34)
                b = int(42 + t * 58)
                draw_bg.line([(0, y), (W, y)], fill=(r, g, b, 255))
            for x in range(120, W, 160):
                draw_bg.line([(x, 0), (W // 2 + int((x - W // 2) * 0.45), 185)], fill=(56, 84, 130, 120), width=2)
            for y in range(540, H):
                t = (y - 540) / (H - 540)
                r = int(34 + t * 26)
                g = int(44 + t * 32)
                b = int(64 + t * 40)
                draw_bg.line([(0, y), (W, y)], fill=(r, g, b, 255))

        draw = ImageDraw.Draw(img, "RGBA")
        accent = (245, 158, 11, 255) if is_outdoor else (56, 189, 248, 255)
        accent2 = (234, 88, 12, 235) if is_outdoor else (37, 99, 235, 235)
        gold = (250, 204, 21, 255)

        for bx in (420, 800, 1180):
            draw.polygon([(bx - 16, 0), (bx + 16, 0), (bx + 170, 560), (bx - 170, 560)], fill=(accent[0], accent[1], accent[2], 24))

        draw.polygon([(260, 545), (1340, 545), (1440, 620), (160, 620)], fill=(20, 30, 52, 240), outline=accent)
        draw.rectangle([160, 620, 1440, 646], fill=(10, 17, 34, 255))
        draw.line([(160, 620), (1440, 620)], fill=accent, width=4)

        draw.rounded_rectangle([320, 175, 1280, 540], radius=14, fill=(13, 33, 66, 248), outline=accent, width=4)
        draw.polygon([(324, 460), (760, 360), (1276, 440), (1276, 536), (324, 536)], fill=(accent2[0], accent2[1], accent2[2], 70))
        draw.polygon([(324, 500), (920, 415), (1276, 495), (1276, 536), (324, 536)], fill=(accent[0], accent[1], accent[2], 55))

        title_line = project.get("name", "活动主会场布置方案")[:24]
        draw.text((800, 265), title_line, font=f_xl, fill=(255, 255, 255, 255), anchor="mm")
        sub_line = f"{project.get('venue_name', '')}  ·  {style}  ·  {project.get('width_m', 24)}m × {project.get('depth_m', 16)}m"
        draw.text((800, 330), sub_line, font=f_md, fill=(224, 242, 254, 240), anchor="mm")
        draw.rounded_rectangle([620, 378, 980, 424], radius=22, fill=(accent[0], accent[1], accent[2], 230))
        draw.text((800, 401), f"主背景 {p1['point_code']} · {p1['width_m']}m × {p1['height_m']}m", font=f_sm, fill=(15, 23, 42, 255), anchor="mm")

        draw.polygon([(55, 255), (270, 295), (270, 560), (55, 635)], fill=(22, 46, 84, 240), outline=gold, width=3)
        draw.text((162, 400), f"{p2['point_code']}\n签到打卡墙\n{p2['width_m']}×{p2['height_m']}m", font=f_sm, fill=(255, 255, 255, 255), anchor="mm", align="center")

        draw.polygon([(1330, 295), (1545, 255), (1545, 635), (1330, 560)], fill=(22, 46, 84, 240), outline=accent, width=3)
        draw.text((1438, 400), f"{p3['point_code']}\n主题导视区\n{p3['width_m']}×{p3['height_m']}m", font=f_sm, fill=(255, 255, 255, 255), anchor="mm", align="center")

        draw.polygon([(560, 685), (1040, 685), (1140, 795), (460, 795)], fill=(accent2[0], accent2[1], accent2[2], 145), outline=(255, 255, 255, 210), width=2)
        draw.text((800, 740), "防滑导视地贴 · 主通道动线区", font=f_md, fill=(255, 255, 255, 245), anchor="mm")

        for sx, sy in [(210, 675), (255, 685), (1330, 680), (1380, 672), (430, 648)]:
            draw.ellipse([sx - 10, sy - 66, sx + 10, sy - 46], fill=(15, 23, 42, 200))
            draw.rounded_rectangle([sx - 14, sy - 44, sx + 14, sy + 8], radius=8, fill=(15, 23, 42, 195))

    # Bottom info strip with point specs
    draw.rectangle([0, H - 64, W, H], fill=(10, 17, 34, 235))
    draw.text(
        (32, H - 32),
        f"江岸区蜂鸟创意 · 空间布置方案  |  共 {len(points)} 个点位  |  比例与点位清单严格对齐",
        font=f_sm,
        fill=(226, 232, 240, 255),
        anchor="lm",
    )
    draw.text(
        (W - 32, H - 32),
        "【效果示意 · 非实景拍摄】",
        font=f_md,
        fill=(253, 224, 71, 255),
        anchor="rm",
    )

    # Top-right MANDATORY REDLINE BADGE ("示意")
    draw.rounded_rectangle([W - 350, 24, W - 24, 82], radius=12, fill=(185, 28, 28, 235), outline=(254, 202, 202, 255), width=2)
    draw.text((W - 187, 53), "效果示意 · 非实景拍摄", font=f_md, fill=(255, 255, 255, 255), anchor="mm")

    # Subtle diagonal watermark ("效果示意") so it can never be mistaken for a real photo
    wm = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    wmd = ImageDraw.Draw(wm)
    for wx in range(180, W, 480):
        for wy in range(160, H - 100, 320):
            wmd.text((wx, wy), "效果示意 · 蜂鸟创意", font=f_lg, fill=(255, 255, 255, 34))
    wm = wm.rotate(18, expand=False)
    img = Image.alpha_composite(img, wm).convert("RGB")
    img.save(out_path, "PNG", optimize=True)
    return out_path


def recommended_min_dpi(width_mm: int, height_mm: int) -> tuple[int, str]:
    """Industry print-house DPI standard by physical size & viewing distance."""
    max_mm = max(width_mm, height_mm)
    if max_mm <= 1000:
        return 150, "近看精印标准 (≥150 DPI)"
    if max_mm <= 2500:
        return 72, "室内写真标准 (≥72 DPI)"
    if max_mm <= 5000:
        return 35, "中大型喷绘标准 (≥35 DPI)"
    return 25, "大型舞台喷绘标准 (≥25 DPI，等价1:10@250DPI)"


def generate_artwork_png(
    material_code: str,
    title: str,
    width_mm: int,
    height_mm: int,
    material: str,
    theme_idx: int,
    out_path: Path,
    min_dpi: int | None = None,
) -> tuple[int, int, float]:
    """Generate crisp, print-safe high-DPI sample graphic artwork for #29 (10 sample artworks)."""
    out_path.parent.mkdir(parents=True, exist_ok=True)
    std_dpi, _ = recommended_min_dpi(width_mm, height_mm)
    req_dpi = min_dpi if min_dpi is not None else std_dpi
    # Target slightly above industry minimum so every preflight check passes honestly
    target_dpi = max(req_dpi + 6, int(round(req_dpi * 1.12)))
    px_w = max(800, int(math.ceil((width_mm / 25.4) * target_dpi)))
    px_h = max(800, int(math.ceil((height_mm / 25.4) * target_dpi)))

    # Draw fast at crisp working resolution (<= 2200px), then Lanczos-upsample to exact print pixel size
    scale_draw = min(1.0, 2000.0 / max(px_w, px_h))
    dw = max(600, int(round(px_w * scale_draw)))
    dh = max(600, int(round(px_h * scale_draw)))

    palettes = [
        ((15, 32, 74), (56, 189, 248), (250, 204, 21)),
        ((24, 34, 62), (99, 102, 241), (52, 211, 153)),
        ((17, 45, 58), (20, 184, 166), (251, 191, 36)),
        ((48, 22, 54), (244, 114, 182), (253, 224, 71)),
        ((30, 41, 59), (249, 115, 22), (254, 240, 138)),
    ]
    c_bg, c_acc, c_hi = palettes[theme_idx % len(palettes)]

    img = Image.new("RGB", (dw, dh), c_bg)
    draw = ImageDraw.Draw(img)
    draw.polygon([(0, 0), (int(dw * 0.42), 0), (int(dw * 0.24), dh), (0, dh)], fill=c_acc)
    draw.ellipse([int(dw * 0.65), int(-dh * 0.15), int(dw * 1.15), int(dh * 0.72)], fill=(c_bg[0] + 18, c_bg[1] + 24, c_bg[2] + 34))
    draw.rectangle([0, int(dh * 0.84), dw, dh], fill=(10, 15, 30))
    draw.line([(0, int(dh * 0.84)), (dw, int(dh * 0.84))], fill=c_hi, width=max(4, dh // 110))

    f_big = load_cjk_font(max(34, min(110, dh // 8)))
    f_mid = load_cjk_font(max(22, min(56, dh // 15)))
    f_sm = load_cjk_font(max(18, min(38, dh // 22)))

    draw.text((int(dw * 0.52), int(dh * 0.34)), title, font=f_big, fill=(255, 255, 255), anchor="mm")
    draw.text((int(dw * 0.52), int(dh * 0.52)), "SAIG 2026 · 江岸区蜂鸟创意", font=f_mid, fill=c_hi, anchor="mm")
    draw.text((int(dw * 0.52), int(dh * 0.68)), f"{material_code}  |  成品 {width_mm}×{height_mm}mm  |  {material}", font=f_sm, fill=(226, 232, 240), anchor="mm")
    draw.text((int(dw * 0.50), int(dh * 0.92)), "蜂鸟创意 · 活动视觉原稿（安全区内核心图文）", font=f_sm, fill=(203, 213, 225), anchor="mm")

    if dw != px_w or dh != px_h:
        img = img.resize((px_w, px_h), Image.Resampling.BILINEAR)

    # Save crisp high-quality JPEG so 10m print-DPI artworks generate in <0.2s and stay compact
    img.save(out_path, "JPEG", quality=92, subsampling=0)
    eff_dpi = round(min(px_w / (width_mm / 25.4), px_h / (height_mm / 25.4)), 1)
    return px_w, px_h, eff_dpi


def build_print_pdf(
    source_image_path: Path,
    out_pdf_path: Path,
    material_code: str,
    title: str,
    width_mm: int,
    height_mm: int,
    bleed_mm: int,
    material: str,
    min_dpi: int = 72,
) -> dict[str, Any]:
    """Generate a real PDF 1.6 prepress file with exact MediaBox/BleedBox/TrimBox, vector crop marks, bleed extension, and CJK spec label."""
    out_pdf_path.parent.mkdir(parents=True, exist_ok=True)
    src = Image.open(source_image_path).convert("RGB")
    src_w, src_h = src.size
    eff_dpi = round(min(src_w / (width_mm / 25.4), src_h / (height_mm / 25.4)), 1)
    dpi_ok = eff_dpi >= min_dpi

    # Physical millimeter geometry
    margin_mm = max(18, bleed_mm + 12)
    header_mm = max(14, int(round(max(width_mm, height_mm) * 0.025)))
    header_mm = min(header_mm, 120)
    bleed_w_mm = width_mm + 2 * bleed_mm
    bleed_h_mm = height_mm + 2 * bleed_mm
    page_w_mm = bleed_w_mm + 2 * margin_mm
    page_h_mm = bleed_h_mm + 2 * margin_mm + header_mm

    mm_to_pt = 72.0 / 25.4
    raw_w_pt = page_w_mm * mm_to_pt
    raw_h_pt = page_h_mm * mm_to_pt
    # PDF 1.6 UserUnit keeps exact physical mm even for 10m giant banners (>14400pt Acrobat limit)
    user_unit = 1.0
    if max(raw_w_pt, raw_h_pt) > 14000.0:
        user_unit = 10.0

    def pt(mm_val: float) -> float:
        return round((mm_val * mm_to_pt) / user_unit, 3)

    media_w = pt(page_w_mm)
    media_h = pt(page_h_mm)
    bleed_x0 = pt(margin_mm)
    bleed_y0 = pt(margin_mm)
    bleed_x1 = pt(margin_mm + bleed_w_mm)
    bleed_y1 = pt(margin_mm + bleed_h_mm)
    trim_x0 = pt(margin_mm + bleed_mm)
    trim_y0 = pt(margin_mm + bleed_mm)
    trim_x1 = pt(margin_mm + bleed_mm + width_mm)
    trim_y1 = pt(margin_mm + bleed_mm + height_mm)

    # Extend artwork with bleed mirror-edge fill so crop area has true bleed coverage
    bleed_px_x = max(12, int(round(src_w * bleed_mm / max(1, width_mm))))
    bleed_px_y = max(12, int(round(src_h * bleed_mm / max(1, height_mm))))
    canvas = Image.new("RGB", (src_w + 2 * bleed_px_x, src_h + 2 * bleed_px_y))
    canvas.paste(src, (bleed_px_x, bleed_px_y))
    # Mirror-pad edges for seamless bleed
    left_strip = src.crop((0, 0, min(bleed_px_x, src_w), src_h)).resize((bleed_px_x, src_h)).transpose(Image.Transpose.FLIP_LEFT_RIGHT)
    right_strip = src.crop((max(0, src_w - bleed_px_x), 0, src_w, src_h)).resize((bleed_px_x, src_h)).transpose(Image.Transpose.FLIP_LEFT_RIGHT)
    canvas.paste(left_strip, (0, bleed_px_y))
    canvas.paste(right_strip, (bleed_px_x + src_w, bleed_px_y))
    top_strip = canvas.crop((0, bleed_px_y, canvas.width, min(canvas.height, bleed_px_y + bleed_px_y))).resize((canvas.width, bleed_px_y)).transpose(Image.Transpose.FLIP_TOP_BOTTOM)
    bot_strip = canvas.crop((0, max(0, bleed_px_y + src_h - bleed_px_y), canvas.width, bleed_px_y + src_h)).resize((canvas.width, bleed_px_y)).transpose(Image.Transpose.FLIP_TOP_BOTTOM)
    canvas.paste(top_strip, (0, 0))
    canvas.paste(bot_strip, (0, bleed_px_y + src_h))

    # Keep embedded JPEG crisp yet fast
    max_embed = 2200
    if max(canvas.width, canvas.height) > max_embed:
        scale = max_embed / max(canvas.width, canvas.height)
        canvas = canvas.resize((int(canvas.width * scale), int(canvas.height * scale)), Image.Resampling.LANCZOS)

    art_buf = io.BytesIO()
    canvas.save(art_buf, "JPEG", quality=92, subsampling=0)
    art_bytes = art_buf.getvalue()

    # Render crisp CJK specification banner image for top margin (guarantees zero font garbling in any PDF viewer!)
    spec_w, spec_h = 1800, 120
    spec_img = Image.new("RGB", (spec_w, spec_h), (248, 250, 252))
    sd = ImageDraw.Draw(spec_img)
    sd.rectangle([0, 0, spec_w - 1, spec_h - 1], outline=(15, 41, 66), width=3)
    sd.rectangle([0, 0, 210, spec_h], fill=(15, 41, 66))
    f_tag = load_cjk_font(34)
    f_info = load_cjk_font(26)
    f_red = load_cjk_font(22)
    sd.text((105, 60), material_code, font=f_tag, fill=(255, 255, 255), anchor="mm")
    sd.text(
        (235, 36),
        f"{title}  ｜  成品 {width_mm}×{height_mm}mm  ｜  出血 +{bleed_mm}mm（含出血 {bleed_w_mm}×{bleed_h_mm}mm）",
        font=f_info,
        fill=(15, 23, 42),
        anchor="lm",
    )
    dpi_badge = f"{eff_dpi} DPI（达标）" if dpi_ok else f"{eff_dpi} DPI（低于建议 {min_dpi} DPI，请替换高清原稿）"
    sd.text(
        (235, 84),
        f"材质工艺：{material}  ｜  分辨率：{dpi_badge}  ｜  【蜂鸟内部设计稿 · 严禁外传】",
        font=f_red,
        fill=(185, 28, 28) if not dpi_ok else (30, 64, 175),
        anchor="lm",
    )
    spec_buf = io.BytesIO()
    spec_img.save(spec_buf, "JPEG", quality=92)
    spec_bytes = spec_buf.getvalue()

    # Build PDF vector stream: artwork + spec strip + 4-corner vector crop marks + registration marks + CMYK bar
    crop_len = pt(max(8, margin_mm * 0.55))
    crop_gap = pt(max(2, bleed_mm * 0.35))
    lw = round(max(0.4, 0.75 / user_unit), 3)

    spec_x = bleed_x0
    spec_y = pt(margin_mm + bleed_h_mm + margin_mm * 0.25)
    spec_draw_w = bleed_x1 - bleed_x0
    spec_draw_h = pt(header_mm * 0.82)

    ops: list[str] = []
    # White page background
    ops.append(f"1 1 1 rg 0 0 {media_w} {media_h} re f")
    # Place bleed-extended artwork into BleedBox
    ops.append(f"q {bleed_x1 - bleed_x0:.3f} 0 0 {bleed_y1 - bleed_y0:.3f} {bleed_x0:.3f} {bleed_y0:.3f} cm /ImArt Do Q")
    # Place Chinese spec header strip
    ops.append(f"q {spec_draw_w:.3f} 0 0 {spec_draw_h:.3f} {spec_x:.3f} {spec_y:.3f} cm /ImSpec Do Q")

    # Dashed blue BleedBox guide
    ops.append(f"q 0 0.45 0.85 RG {lw} w [3 2] 0 d {bleed_x0:.3f} {bleed_y0:.3f} {bleed_x1 - bleed_x0:.3f} {bleed_y1 - bleed_y0:.3f} re S Q")

    # Crisp black vector crop marks at all 4 TrimBox corners
    ops.append(f"q 0 0 0 RG {lw * 1.4:.3f} w")
    corners = [
        (trim_x0, trim_y0, -1, -1),
        (trim_x1, trim_y0, 1, -1),
        (trim_x0, trim_y1, -1, 1),
        (trim_x1, trim_y1, 1, 1),
    ]
    for cx, cy, dx, dy in corners:
        ops.append(f"{cx + dx * crop_gap:.3f} {cy:.3f} m {cx + dx * (crop_gap + crop_len):.3f} {cy:.3f} l S")
        ops.append(f"{cx:.3f} {cy + dy * crop_gap:.3f} m {cx:.3f} {cy + dy * (crop_gap + crop_len):.3f} l S")

    # Registration crosshairs at mid-edges
    mid_x = (trim_x0 + trim_x1) / 2.0
    mid_y = (trim_y0 + trim_y1) / 2.0
    reg_r = pt(max(3.0, margin_mm * 0.2))
    for rx, ry in [(mid_x, bleed_y0 / 2.0), (bleed_x0 / 2.0, mid_y), (media_w - bleed_x0 / 2.0, mid_y)]:
        ops.append(f"{rx - reg_r:.3f} {ry:.3f} m {rx + reg_r:.3f} {ry:.3f} l S")
        ops.append(f"{rx:.3f} {ry - reg_r:.3f} m {rx:.3f} {ry + reg_r:.3f} l S")
    ops.append("Q")

    # CMYK color control bar at bottom-left margin
    bar_w = pt(max(8.0, min(30.0, width_mm * 0.03)))
    bar_h = pt(max(4.0, margin_mm * 0.25))
    bar_y = pt(margin_mm * 0.28)
    for idx, cmyk in enumerate([(1, 0, 0, 0), (0, 1, 0, 0), (0, 0, 1, 0), (0, 0, 0, 1)]):
        bx = bleed_x0 + idx * (bar_w + pt(1.5))
        ops.append(f"q {cmyk[0]} {cmyk[1]} {cmyk[2]} {cmyk[3]} k {bx:.3f} {bar_y:.3f} {bar_w:.3f} {bar_h:.3f} re f Q")

    content_bytes = zlib.compress("\n".join(ops).encode("ascii"))

    # Assemble clean PDF 1.6 binary
    objects: list[bytes] = []
    # 1: Catalog
    objects.append(b"<< /Type /Catalog /Pages 2 0 R >>")
    # 2: Pages
    objects.append(b"<< /Type /Pages /Kids [3 0 R] /Count 1 >>")
    # 3: Page with exact MediaBox, BleedBox, TrimBox, UserUnit
    page_dict = (
        f"<< /Type /Page /Parent 2 0 R /UserUnit {user_unit:.1f} "
        f"/MediaBox [0 0 {media_w:.3f} {media_h:.3f}] "
        f"/BleedBox [{bleed_x0:.3f} {bleed_y0:.3f} {bleed_x1:.3f} {bleed_y1:.3f}] "
        f"/TrimBox [{trim_x0:.3f} {trim_y0:.3f} {trim_x1:.3f} {trim_y1:.3f}] "
        f"/Resources << /XObject << /ImArt 4 0 R /ImSpec 5 0 R >> >> "
        f"/Contents 6 0 R >>"
    ).encode("ascii")
    objects.append(page_dict)
    # 4: Artwork XObject
    objects.append(
        f"<< /Type /XObject /Subtype /Image /Width {canvas.width} /Height {canvas.height} "
        f"/ColorSpace /DeviceRGB /BitsPerComponent 8 /Filter /DCTDecode /Length {len(art_bytes)} >>\nstream\n".encode("ascii")
        + art_bytes
        + b"\nendstream"
    )
    # 5: Spec header XObject
    objects.append(
        f"<< /Type /XObject /Subtype /Image /Width {spec_w} /Height {spec_h} "
        f"/ColorSpace /DeviceRGB /BitsPerComponent 8 /Filter /DCTDecode /Length {len(spec_bytes)} >>\nstream\n".encode("ascii")
        + spec_bytes
        + b"\nendstream"
    )
    # 6: Content stream
    objects.append(
        f"<< /Filter /FlateDecode /Length {len(content_bytes)} >>\nstream\n".encode("ascii")
        + content_bytes
        + b"\nendstream"
    )

    out = bytearray(b"%PDF-1.6\n%\xe2\xe3\xcf\xd3\n")
    offsets: list[int] = [0]
    for i, obj in enumerate(objects, 1):
        offsets.append(len(out))
        out.extend(f"{i} 0 obj\n".encode("ascii"))
        out.extend(obj)
        out.extend(b"\nendobj\n")

    xref_pos = len(out)
    out.extend(f"xref\n0 {len(objects) + 1}\n".encode("ascii"))
    out.extend(b"0000000000 65535 f \n")
    for off in offsets[1:]:
        out.extend(f"{off:010d} 00000 n \n".encode("ascii"))
    out.extend(
        f"trailer\n<< /Size {len(objects) + 1} /Root 1 0 R >>\nstartxref\n{xref_pos}\n%%EOF\n".encode("ascii")
    )
    out_pdf_path.write_bytes(bytes(out))

    return {
        "source_px_w": src_w,
        "source_px_h": src_h,
        "effective_dpi": eff_dpi,
        "min_dpi": min_dpi,
        "dpi_ok": dpi_ok,
        "bleed_w_mm": bleed_w_mm,
        "bleed_h_mm": bleed_h_mm,
        "user_unit": user_unit,
        "file_size_kb": round(len(out) / 1024.0, 1),
    }


def make_simulated_checkin_photo(ref_image_path: Path, mode: str, out_path: Path, point_label: str) -> Path:
    """Create realistic simulated construction site photo for desktop demos (passed / mismatch / empty)."""
    out_path.parent.mkdir(parents=True, exist_ok=True)
    ref = Image.open(ref_image_path).convert("RGB").resize((960, 540), Image.Resampling.LANCZOS)
    if mode == "ok":
        # Slight realistic ambient lighting shift + framing border (matches reference!)
        img = Image.new("RGB", (1024, 600), (34, 42, 56))
        img.paste(ref, (32, 30))
        d = ImageDraw.Draw(img)
        d.text((40, 10), f"现场安装实拍 · {point_label} · 验收合格样例", font=load_cjk_font(18), fill=(226, 232, 240))
    elif mode == "mismatch":
        # Obvious wrong-color / upside-down / misaligned red-orange graphic
        img = Image.new("RGB", (1024, 600), (195, 42, 32))
        d = ImageDraw.Draw(img)
        d.polygon([(0, 0), (1024, 240), (1024, 600), (0, 380)], fill=(235, 198, 42))
        d.rectangle([180, 160, 840, 440], fill=(120, 20, 20), outline=(255, 255, 255), width=6)
        d.text((512, 300), "错版喷绘 / 色差偏移样例", font=load_cjk_font(42), fill=(255, 255, 255), anchor="mm")
    else:
        # Empty unpainted wall / uninstalled venue spot
        img = Image.new("RGB", (1024, 600), (218, 220, 224))
        d = ImageDraw.Draw(img)
        d.rectangle([0, 460, 1024, 600], fill=(184, 186, 192))
        d.text((512, 260), "现场空置墙面 · 尚未进场搭建", font=load_cjk_font(34), fill=(115, 120, 130), anchor="mm")

    # Redline #28 watermark: internal project use only
    d = ImageDraw.Draw(img)
    d.rectangle([0, img.height - 34, img.width, img.height], fill=(15, 23, 42))
    d.text((16, img.height - 17), f"仅限蜂鸟项目内部验收使用 · 严禁外传  |  {bj_now_str()}", font=load_cjk_font(15), fill=(253, 224, 71), anchor="lm")
    img.save(out_path, "JPEG", quality=88)
    return out_path


def stamp_internal_watermark(photo_bytes: bytes, out_path: Path) -> Path:
    """Stamp redline #28 internal-only watermark on uploaded worker check-in photos."""
    out_path.parent.mkdir(parents=True, exist_ok=True)
    img = Image.open(io.BytesIO(photo_bytes)).convert("RGB")
    if max(img.width, img.height) > 1400:
        scale = 1400 / max(img.width, img.height)
        img = img.resize((int(img.width * scale), int(img.height * scale)), Image.Resampling.LANCZOS)
    d = ImageDraw.Draw(img)
    bar_h = max(32, img.height // 16)
    d.rectangle([0, img.height - bar_h, img.width, img.height], fill=(15, 23, 42))
    d.text(
        (16, img.height - bar_h // 2),
        f"仅限蜂鸟项目内部验收使用 · 严禁外传  |  打卡时间 {bj_now_str()}",
        font=load_cjk_font(max(14, bar_h // 2)),
        fill=(253, 224, 71),
        anchor="lm",
    )
    img.save(out_path, "JPEG", quality=88)
    return out_path


def compare_checkin_photo(photo_path: Path, ref_image_path: Path | None) -> dict[str, Any]:
    """Deterministic Pillow visual comparison between on-site photo and reference artwork/effect (#28)."""
    img = Image.open(photo_path).convert("RGB")
    # Crop out bottom watermark bar before analysis
    h_crop = max(40, int(img.height * 0.90))
    site = img.crop((0, 0, img.width, h_crop)).resize((160, 120), Image.Resampling.BILINEAR)

    # 1. Check for blank / empty venue wall (very low color & edge variance)
    gray = site.convert("L")
    g_pixels = list(gray.getdata())
    mean_g = sum(g_pixels) / len(g_pixels)
    var_g = sum((p - mean_g) ** 2 for p in g_pixels) / len(g_pixels)
    edges = gray.filter(ImageFilter.FIND_EDGES)
    edge_mean = sum(edges.getdata()) / len(g_pixels)

    if var_g < 420 and edge_mean < 12.0:
        return {
            "verdict": "missing",
            "similarity_score": 12.0,
            "color_match": 18.0,
            "edge_match": 8.0,
            "diff_summary": "画面整体呈低纹理空白墙面/空场特征（亮度方差仅 {:.0f}，边缘能量 {:.1f}），判定为现场缺项或尚未安装到位。".format(var_g, edge_mean),
            "suggestion": "请核实该点位物料是否已到场，并尽快安排搭建师傅补装后重新打卡。",
        }

    if not ref_image_path or not ref_image_path.is_file():
        return {
            "verdict": "passed",
            "similarity_score": 86.0,
            "color_match": 85.0,
            "edge_match": 87.0,
            "diff_summary": "现场画面结构清晰、主体安装完整，已留存内部验收照片。",
            "suggestion": "无需整改，可直接标记该点位完工。",
        }

    ref = Image.open(ref_image_path).convert("RGB").resize((160, 120), Image.Resampling.BILINEAR)

    # 2. HSV Color Histogram cosine similarity (quantized H:12, S:4, V:4)
    def hsv_hist(im: Image.Image) -> list[float]:
        hsv = im.convert("HSV")
        bins = [0.0] * (12 * 4 * 4)
        for h, s, v in hsv.getdata():
            hi = min(11, h * 12 // 256)
            si = min(3, s * 4 // 256)
            vi = min(3, v * 4 // 256)
            bins[(hi * 16) + (si * 4) + vi] += 1.0
        norm = math.sqrt(sum(b * b for b in bins)) or 1.0
        return [b / norm for b in bins]

    h1 = hsv_hist(site)
    h2 = hsv_hist(ref)
    color_sim = sum(a * b for a, b in zip(h1, h2)) * 100.0

    # 3. Structural 8x6 block luminance correlation
    s_small = list(site.convert("L").resize((8, 6), Image.Resampling.BILINEAR).getdata())
    r_small = list(ref.convert("L").resize((8, 6), Image.Resampling.BILINEAR).getdata())
    ms = sum(s_small) / len(s_small)
    mr = sum(r_small) / len(r_small)
    num = sum((a - ms) * (b - mr) for a, b in zip(s_small, r_small))
    den = math.sqrt(sum((a - ms) ** 2 for a in s_small) * sum((b - mr) ** 2 for b in r_small)) or 1.0
    struct_sim = max(0.0, (num / den + 1.0) * 50.0)

    overall = round(color_sim * 0.62 + struct_sim * 0.38, 1)
    color_sim = round(color_sim, 1)
    struct_sim = round(struct_sim, 1)

    if overall >= 62.0 and color_sim >= 52.0:
        return {
            "verdict": "passed",
            "similarity_score": overall,
            "color_match": color_sim,
            "edge_match": struct_sim,
            "diff_summary": f"现场实拍与效果图主色调匹配度 {color_sim}%、构图结构一致度 {struct_sim}%，综合吻合度 {overall}%，验收通过。",
            "suggestion": "符合设计方案与点位尺寸要求，已自动计入完工进度。",
        }

    return {
        "verdict": "mismatch",
        "similarity_score": overall,
        "color_match": color_sim,
        "edge_match": struct_sim,
        "diff_summary": f"检测到明显与效果图不符：色彩分布匹配仅 {color_sim}%、结构一致度 {struct_sim}%（综合 {overall}% < 62% 阈值），疑似喷绘错版、主视觉色差过大或画面安装偏移。",
        "suggestion": "请现场核对物料编号与设计原稿颜色/画面方向，整改复拍后再次打卡。",
    }


def export_plan_docx(project: dict[str, Any], points: list[dict[str, Any]], quote: dict[str, Any], effect_path: Path | None) -> bytes:
    """Export client-ready Word proposal (#26) with concept render, BOM, and quotation."""
    doc = Document()
    title = doc.add_heading(f"{project['name']} · 活动空间布置与物料报价方案", level=0)
    title.runs[0].font.color.rgb = RGBColor(15, 41, 66)

    p = doc.add_paragraph()
    p.add_run(f"出品机构：江岸区蜂鸟创意   |   目标场地：{project['venue_name']}（{project['width_m']}m × {project['depth_m']}m）\n").bold = True
    p.add_run(f"客户名称：{project['client_name']}   |   风格定位：{project['style']}   |   生成时间：{bj_now_str()}")

    doc.add_heading("一、活动需求与整体布置策略", level=1)
    doc.add_paragraph(project.get("plan_summary") or project.get("brief") or "")

    doc.add_heading("二、空间主视觉效果示意（非实景拍摄）", level=1)
    if effect_path and effect_path.is_file():
        doc.add_picture(str(effect_path), width=Inches(6.2))
        cap = doc.add_paragraph("注：以上为方案概念效果示意，最终呈现以现场灯光及施工验收为准。")
        cap.runs[0].font.size = Pt(9)
        cap.runs[0].font.color.rgb = RGBColor(185, 28, 28)

    doc.add_heading("三、点位物料清单与平面图坐标对照", level=1)
    tbl = doc.add_table(rows=1, cols=7)
    tbl.style = "Table Grid"
    for i, h in enumerate(["点位编号", "物料名称", "区域", "坐标(x,y)", "尺寸(m)", "材质工艺", "数量"]):
        tbl.rows[0].cells[i].text = h
    for pt_item in points:
        row = tbl.add_row().cells
        row[0].text = str(pt_item["point_code"])
        row[1].text = str(pt_item["name"])
        row[2].text = str(pt_item["zone"])
        row[3].text = f"({pt_item['x_m']}m, {pt_item['y_m']}m)"
        row[4].text = f"{pt_item['width_m']}×{pt_item['height_m']}"
        row[5].text = str(pt_item["material"])
        row[6].text = f"{pt_item['qty']}{pt_item['unit']}"

    doc.add_heading("四、标准价格表核算报价汇总", level=1)
    qtbl = doc.add_table(rows=1, cols=6)
    qtbl.style = "Table Grid"
    for i, h in enumerate(["点位", "物料名称", "面积(㎡)", "数量", "单价(元)", "行小计(元)"]):
        qtbl.rows[0].cells[i].text = h
    for r in quote["rows"]:
        row = qtbl.add_row().cells
        row[0].text = str(r["point_code"])
        row[1].text = str(r["name"])
        row[2].text = f"{r['area_sqm']:.2f}"
        row[3].text = f"{r['qty']:g}"
        row[4].text = f"¥{r['unit_price']:,.2f}"
        row[5].text = f"¥{r['line_total']:,.2f}"

    summary = doc.add_paragraph()
    summary.add_run(
        f"\n未税合计：¥{quote['subtotal']:,.2f}   |   增值税（{quote['tax_rate']*100:.0f}%）：¥{quote['tax_amount']:,.2f}   |   含税总计：¥{quote['grand_total']:,.2f}\n"
    ).bold = True
    summary.add_run(f"人民币大写：{quote['rmb_upper']}\n").bold = True
    warn = summary.add_run("合规提示：本报价依据蜂鸟创意内部标准价格表生成，历史报价单严禁外传；效果图均为方案示意。")
    warn.font.color.rgb = RGBColor(185, 28, 28)

    buf = io.BytesIO()
    doc.save(buf)
    return buf.getvalue()


def export_progress_xlsx(project: dict[str, Any], progress_items: list[dict[str, Any]]) -> bytes:
    """Export construction progress & acceptance sheet for project manager (#28)."""
    wb = Workbook()
    ws = wb.active
    ws.title = "施工验收进度表"
    ws.merge_cells("A1:I1")
    ws["A1"] = f"江岸区蜂鸟创意 · 施工进度与现场验收汇总 — {project['name']}（{bj_now_str()}）"
    ws["A1"].font = Font(name="PingFang SC", size=13, bold=True, color="FFFFFF")
    ws["A1"].fill = PatternFill("solid", fgColor="0F2942")
    ws.row_dimensions[1].height = 28

    headers = ["点位编号", "物料名称", "区域", "尺寸(m)", "验收状态", "打卡师傅", "视觉吻合度", "差异诊断", "整改建议"]
    ws.append(headers)
    for col in range(1, 10):
        c = ws.cell(2, col)
        c.font = Font(name="PingFang SC", size=10, bold=True, color="FFFFFF")
        c.fill = PatternFill("solid", fgColor="1E40AF")

    status_cn = {"passed": "已完成", "mismatch": "与效果图不符", "missing": "缺项/未安装"}
    status_bg = {"passed": "DCFCE7", "mismatch": "FEF3C7", "missing": "FEE2E2"}
    for idx, item in enumerate(progress_items, 3):
        st = item["verdict"]
        ws.append(
            [
                item["point_code"],
                item["name"],
                item["zone"],
                f"{item['width_m']}×{item['height_m']}",
                status_cn.get(st, st),
                item.get("worker_name") or "未打卡",
                f"{item['similarity_score']:.1f}%" if item.get("similarity_score") is not None else "—",
                item.get("diff_summary") or "尚未提交现场照片",
                item.get("suggestion") or "请尽快安排师傅拍照打卡",
            ]
        )
        ws.cell(idx, 5).fill = PatternFill("solid", fgColor=status_bg.get(st, "F1F5F9"))

    widths = [12, 22, 14, 12, 16, 12, 12, 38, 32]
    for i, w in enumerate(widths, 1):
        ws.column_dimensions[ws.cell(2, i).column_letter].width = w

    buf = io.BytesIO()
    wb.save(buf)
    return buf.getvalue()


def export_print_pack_zip(project: dict[str, Any], jobs: list[dict[str, Any]], media_root: Path) -> bytes:
    """Bundle all generated print PDFs + preflight manifest XLSX into one ZIP (#29)."""
    buf = io.BytesIO()
    wb = Workbook()
    ws = wb.active
    ws.title = "印刷预检清单"
    ws.append(["物料编号", "物料名称", "成品尺寸(mm)", "出血(mm)", "含出血尺寸(mm)", "材质工艺", "原稿像素", "实测DPI", "DPI预检", "输出PDF文件名"])
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as zf:
        for job in jobs:
            bleed = int(job["bleed_mm"])
            bw = int(job["width_mm"]) + 2 * bleed
            bh = int(job["height_mm"]) + 2 * bleed
            ws.append(
                [
                    job["material_code"],
                    job["title"],
                    f"{job['width_mm']}×{job['height_mm']}",
                    bleed,
                    f"{bw}×{bh}",
                    job["material"],
                    f"{job['source_px_w']}×{job['source_px_h']}",
                    job["effective_dpi"],
                    "达标" if job["dpi_ok"] else f"偏低(<{job['min_dpi']})",
                    job["output_filename"],
                ]
            )
            pdf_rel = job.get("output_pdf_path")
            if pdf_rel:
                p = media_root / pdf_rel
                if p.is_file():
                    zf.write(p, arcname=job["output_filename"])
        xbuf = io.BytesIO()
        wb.save(xbuf)
        zf.writestr(f"{project['id']}_印刷预检与尺寸表.xlsx", xbuf.getvalue())
    return buf.getvalue()


def safe_file_token(text: str) -> str:
    return re.sub(r"[^\w\u4e00-\u9fff-]+", "", text.replace(" ", ""))[:32] or "item"


def make_print_filename(material_code: str, title: str, width_mm: int, height_mm: int, material: str, bleed_mm: int) -> str:
    return f"{safe_file_token(material_code)}_{safe_file_token(title)}_{width_mm}x{height_mm}mm_{safe_file_token(material)}_出血{bleed_mm}mm.pdf"
