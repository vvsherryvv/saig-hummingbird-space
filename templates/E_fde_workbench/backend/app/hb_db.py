"""SQLite schema and rich seeded data for Hummingbird Space Studio (T05 #26-#29)."""
from __future__ import annotations

import json
import sqlite3
from pathlib import Path
from typing import Any

from backend.app.hb_engine import (
    bj_now_str,
    build_print_pdf,
    compare_checkin_photo,
    generate_artwork_png,
    make_print_filename,
    make_simulated_checkin_photo,
    recommended_min_dpi,
    render_effect_image,
)

SEED_PRICEBOOK = [
    ("SKU-TRUSS-BG", "桁架喷绘背景板（黑底宝丽布）", "主背景", "黑底550g阻燃喷绘布+铝合金桁架", "㎡", 135.0, "area", 50, 72, "含桁架搭拆、灯光预埋配重"),
    ("SKU-WOOD-SIGN", "木结构特装签到打卡墙", "签到区", "木结构绷布+5mm亚克力立体字", "㎡", 380.0, "area", 30, 72, "含木作烤漆收边及现场安装"),
    ("SKU-ARCH-GATE", "主题迎宾主门头（木作/桁架）", "入口区", "加厚木结构+高清UV喷绘画面", "㎡", 420.0, "area", 30, 72, "含配重底座防倾倒加固"),
    ("SKU-KT-BOARD", "高清KT板/雪弗板异形展板", "导视展示", "10mm高密度PVC雪弗板UV直喷", "㎡", 110.0, "area", 5, 100, "含CNC异形裁切与背面铁架"),
    ("SKU-ROLLUP", "加厚铝合金易拉宝/门型展架", "陈列展示", "高清PP背胶过哑膜+加厚底座", "套", 220.0, "unit", 3, 120, "标准 800×2000mm，含画面安装"),
    ("SKU-FLAG-WATER", "户外防风注水道旗（双面）", "户外氛围", "双面经编春亚纺热升华+注水底座", "面", 160.0, "unit", 5, 100, "标准 600×1200mm，抗6级江风"),
    ("SKU-MEDIA-WALL", "媒体采访/嘉宾签名背板", "互动区", "320g哑面无反光布+铝合金快展架", "㎡", 165.0, "area", 30, 72, "防闪光灯眩光专用哑面布"),
    ("SKU-FLOOR-DECAL", "防滑磨砂导视地贴", "动线导视", "加厚防滑磨砂背胶覆耐磨膜", "㎡", 95.0, "area", 10, 100, "撕除不留残胶，适用大理石/木地板"),
    ("SKU-ACRYLIC-SIGN", "双面亚克力桌面/台面指示牌", "细节导视", "5mm进口透明亚克力UV彩印", "块", 85.0, "unit", 3, 180, "标准 400×600mm / A3 台卡"),
    ("SKU-BOOTH-FASCIA", "市集摊位门楣吊牌", "市集搭建", "5mm雪弗板覆哑膜+快装卡槽", "套", 260.0, "unit", 5, 100, "单摊位 2400×400mm 门楣"),
    ("SKU-LIGHTBOX", "双面落地LED超薄灯箱立牌", "夜间导视", "铝合金边框+高清灯箱片+LED模组", "套", 680.0, "unit", 5, 120, "适用户外夜间活动与室内主通道"),
    ("SKU-DESK-WRAP", "签到台/服务台围挡包边", "服务区", "高清车身贴覆哑膜+雪弗板基层", "㎡", 140.0, "area", 10, 100, "含台面桌布与电源走线遮挡"),
    ("SKU-LIGHT-AUDIO", "基础会场氛围面光与调试包", "机电配套", "面光灯8盏+控制台+线槽保护", "项", 3200.0, "unit", 0, 72, "按场次计费，含现场电工值守"),
    ("SKU-LABOR-TRANS", "市内运输、夜间进场搭拆与撤场", "人工物流", "4.2m厢货往返+6名搭建师傅", "项", 2400.0, "unit", 0, 72, "江岸区/汉口片区含税标准包干"),
]

SEED_PROJECTS = [
    {
        "id": "PRJ-SAIG-2026",
        "name": "SAIG 2026 武汉国际 AI 大赛主会场空间布置",
        "client_name": "数命 SPU 社区 / SAIG 组委会",
        "venue_name": "武汉江岸区会议中心主厅（室内 24m×16m）",
        "event_type": "科技大赛开幕式与路演",
        "brief": "下周在江岸区会议中心主厅办一场 300 人国际 AI 大赛开幕式与路演，场地 24m×16m，科技蓝金风格，需要主舞台背景墙、签到打卡墙、迎宾门头、赛道易拉宝、导视立牌、媒体采访背板与防滑地贴，30 分钟内出齐布置方案、点位图、效果图、物料清单和报价单。",
        "style": "科技蓝金 · 极简未来感",
        "width_m": 24.0,
        "depth_m": 16.0,
        "ceiling_m": 6.5,
        "budget": 38000.0,
        "tax_rate": 0.06,
        "plan_summary": "围绕 24m×16m 矩形主厅采用「前区迎宾签到—中轴动线导视—主厅沉浸舞台」三段式空间布局：北侧居中布置 10×4.5m 无反光黑底主舞台背景（HB-P01），东西两侧形成 3.2m 宽嘉宾与媒体动线；入口设置 5×3.5m 主题迎宾门头（HB-P03）与 6×3m 木作特装签到打卡墙（HB-P02），配合防滑地贴与 6 组赛道易拉宝将人流自然引导至主会场与路演区。全部 10 个点位尺寸均与平面图坐标严格绑定，现场搭建周期预计 6 小时。",
        "points": [
            ("HB-P01", "主舞台主视觉背景墙", "主舞台区", "SKU-TRUSS-BG", "黑底550g阻燃喷绘布+铝合金桁架", 10.0, 4.5, 1, "㎡", "area", 135.0, 12.0, 2.2, 50, 72),
            ("HB-P02", "嘉宾签到立体打卡墙", "入口签到区", "SKU-WOOD-SIGN", "木结构绷布+5mm亚克力立体字", 6.0, 3.0, 1, "㎡", "area", 380.0, 4.2, 13.8, 30, 72),
            ("HB-P03", "主会场迎宾主题门头", "主入口", "SKU-ARCH-GATE", "加厚木结构+高清UV喷绘画面", 5.0, 3.5, 1, "㎡", "area", 420.0, 12.0, 14.8, 30, 72),
            ("HB-P04", "会场总览导视异形展板", "西侧主通道", "SKU-KT-BOARD", "10mm高密度PVC雪弗板UV直喷", 1.2, 2.2, 2, "㎡", "area", 110.0, 2.5, 9.2, 5, 100),
            ("HB-P05", "路演赛程时间表立牌", "东侧主通道", "SKU-KT-BOARD", "10mm高密度PVC雪弗板UV直喷", 1.2, 2.2, 2, "㎡", "area", 110.0, 21.5, 9.2, 5, 100),
            ("HB-P06", "T01-T06赛道介绍易拉宝", "两侧展示廊", "SKU-ROLLUP", "高清PP背胶过哑膜+加厚底座", 0.8, 2.0, 6, "套", "unit", 220.0, 2.6, 5.5, 3, 120),
            ("HB-P07", "合作机构与导师席易拉宝", "东侧展示廊", "SKU-ROLLUP", "高清PP背胶过哑膜+加厚底座", 0.8, 2.0, 4, "套", "unit", 220.0, 21.4, 5.5, 3, 120),
            ("HB-P08", "媒体采访与合影背板", "东北互动区", "SKU-MEDIA-WALL", "320g哑面无反光布+快展架", 4.0, 2.8, 1, "㎡", "area", 165.0, 19.6, 13.2, 30, 72),
            ("HB-P09", "主入口动线防滑导视地贴", "中轴动线区", "SKU-FLOOR-DECAL", "加厚防滑磨砂背胶覆耐磨膜", 4.0, 2.0, 2, "㎡", "area", 95.0, 12.0, 10.4, 10, 100),
            ("HB-P10", "评委席/茶歇区亚克力台牌", "前排与茶歇区", "SKU-ACRYLIC-SIGN", "5mm进口透明亚克力UV彩印", 0.4, 0.6, 12, "块", "unit", 85.0, 12.0, 6.2, 3, 180),
        ],
    },
    {
        "id": "PRJ-JIANGTAN-2026",
        "name": "汉口江滩 · 蜂鸟创意品牌快闪市集布置",
        "client_name": "江岸区文旅商联盟",
        "venue_name": "汉口江滩三阳广场（户外滨江 30m×20m）",
        "event_type": "户外品牌快闪与市集",
        "brief": "周末在汉口江滩户外广场办一场品牌快闪市集，场地 30m×20m，日落暖橙活力风，需抗江风设计：包含户外防风主门头、品牌快闪舞台、互动打卡艺术墙、12 面注水道旗、8 套摊位门楣、防晒地贴与夜间 LED 灯箱立牌。",
        "style": "滨江日落暖橙 · 潮流户外",
        "width_m": 30.0,
        "depth_m": 20.0,
        "ceiling_m": 5.0,
        "budget": 42000.0,
        "tax_rate": 0.06,
        "plan_summary": "针对汉口江滩 30m×20m 开放式滨江广场的强江风与夜间人流特点，全部立面结构均采用加厚配重与双面注水底座：南入口设 6×4m 户外防风主门头（HB-P01），东西沿线等距排布 12 面抗风注水道旗（HB-P04）与 8 座市集快闪摊位门楣（HB-P06），中心区布置 8×3.5m 快闪演出舞台（HB-P02）与 5×2.8m 滨江打卡艺术墙（HB-P03），夜间由 4 套双面超薄 LED 灯箱立牌（HB-P10）提供高辨识度导视。",
        "points": [
            ("HB-P01", "滨江市集防风主题主门头", "广场南入口", "SKU-ARCH-GATE", "加厚木结构+配重箱+UV喷绘", 6.0, 4.0, 1, "㎡", "area", 420.0, 15.0, 18.2, 30, 72),
            ("HB-P02", "品牌快闪主舞台背景", "广场北主区", "SKU-TRUSS-BG", "抗风网孔宝丽布+加厚桁架", 8.0, 3.5, 1, "㎡", "area", 135.0, 15.0, 3.0, 50, 72),
            ("HB-P03", "江滩落日互动打卡艺术墙", "西侧网红区", "SKU-WOOD-SIGN", "防潮木作+亚克力立体发光字", 5.0, 2.8, 1, "㎡", "area", 380.0, 5.5, 10.5, 30, 72),
            ("HB-P04", "滨江大道防风注水道旗", "广场主步道", "SKU-FLAG-WATER", "双面春亚纺热升华+注水底座", 0.6, 1.2, 12, "面", "unit", 160.0, 3.2, 14.5, 5, 100),
            ("HB-P05", "东侧活动导视注水道旗", "东侧入口", "SKU-FLAG-WATER", "双面春亚纺热升华+注水底座", 0.6, 1.2, 6, "面", "unit", 160.0, 26.8, 14.5, 5, 100),
            ("HB-P06", "文创快闪摊位门楣吊牌", "东西市集区", "SKU-BOOTH-FASCIA", "5mm雪弗板覆哑膜+快装卡槽", 2.4, 0.4, 8, "套", "unit", 260.0, 23.5, 9.8, 5, 100),
            ("HB-P07", "户外防晒防滑主通道地贴", "中心动线", "SKU-FLOOR-DECAL", "户外防晒耐磨防滑地贴", 6.0, 2.0, 1, "㎡", "area", 95.0, 15.0, 12.6, 10, 100),
            ("HB-P08", "市集服务台与核销围挡", "入口东侧", "SKU-DESK-WRAP", "高清车身贴覆哑膜+雪弗板", 3.0, 1.0, 2, "㎡", "area", 140.0, 22.8, 16.5, 10, 100),
            ("HB-P09", "快闪区域总览导视展板", "中庭交汇处", "SKU-KT-BOARD", "10mm高密度PVC雪弗板UV直喷", 1.2, 2.2, 2, "㎡", "area", 110.0, 9.0, 15.5, 5, 100),
            ("HB-P10", "夜间双面LED超薄灯箱立牌", "全场地四角", "SKU-LIGHTBOX", "铝合金灯箱+高清灯片+LED", 0.8, 1.8, 4, "套", "unit", 680.0, 6.2, 5.2, 5, 120),
        ],
    },
]


def init_hb_db(db_path: Path, media_root: Path) -> None:
    """Create Hummingbird tables and seed both venues, 10 artworks, print PDFs, and sample check-ins."""
    media_root.mkdir(parents=True, exist_ok=True)
    with sqlite3.connect(db_path) as conn:
        conn.row_factory = sqlite3.Row
        conn.executescript(
            """
            CREATE TABLE IF NOT EXISTS hb_pricebook (
                sku_code TEXT PRIMARY KEY,
                name TEXT NOT NULL,
                category TEXT NOT NULL,
                material TEXT NOT NULL,
                unit TEXT NOT NULL,
                unit_price REAL NOT NULL,
                pricing_mode TEXT NOT NULL DEFAULT 'area',
                default_bleed_mm INTEGER NOT NULL DEFAULT 10,
                min_dpi INTEGER NOT NULL DEFAULT 72,
                notes TEXT NOT NULL DEFAULT '',
                updated_at TEXT NOT NULL
            );

            CREATE TABLE IF NOT EXISTS hb_projects (
                id TEXT PRIMARY KEY,
                name TEXT NOT NULL,
                client_name TEXT NOT NULL,
                venue_name TEXT NOT NULL,
                event_type TEXT NOT NULL,
                brief TEXT NOT NULL,
                style TEXT NOT NULL,
                width_m REAL NOT NULL,
                depth_m REAL NOT NULL,
                ceiling_m REAL NOT NULL DEFAULT 5.5,
                budget REAL NOT NULL DEFAULT 35000,
                tax_rate REAL NOT NULL DEFAULT 0.06,
                status TEXT NOT NULL DEFAULT 'ready',
                venue_photo_path TEXT NOT NULL DEFAULT '',
                floorplan_photo_path TEXT NOT NULL DEFAULT '',
                effect_image_path TEXT NOT NULL DEFAULT '',
                plan_summary TEXT NOT NULL DEFAULT '',
                created_at TEXT NOT NULL,
                updated_at TEXT NOT NULL
            );

            CREATE TABLE IF NOT EXISTS hb_points (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                project_id TEXT NOT NULL,
                point_code TEXT NOT NULL,
                name TEXT NOT NULL,
                zone TEXT NOT NULL,
                sku_code TEXT NOT NULL,
                material TEXT NOT NULL,
                width_m REAL NOT NULL,
                height_m REAL NOT NULL,
                qty REAL NOT NULL DEFAULT 1,
                unit TEXT NOT NULL DEFAULT '㎡',
                pricing_mode TEXT NOT NULL DEFAULT 'area',
                unit_price REAL NOT NULL,
                x_m REAL NOT NULL,
                y_m REAL NOT NULL,
                bleed_mm INTEGER NOT NULL DEFAULT 10,
                min_dpi INTEGER NOT NULL DEFAULT 72,
                sort_order INTEGER NOT NULL DEFAULT 0,
                UNIQUE(project_id, point_code)
            );

            CREATE TABLE IF NOT EXISTS hb_checkins (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                project_id TEXT NOT NULL,
                point_code TEXT NOT NULL,
                worker_name TEXT NOT NULL,
                photo_path TEXT NOT NULL,
                note TEXT NOT NULL DEFAULT '',
                verdict TEXT NOT NULL,
                similarity_score REAL NOT NULL,
                color_match REAL NOT NULL,
                edge_match REAL NOT NULL,
                diff_summary TEXT NOT NULL,
                suggestion TEXT NOT NULL,
                created_at TEXT NOT NULL
            );

            CREATE TABLE IF NOT EXISTS hb_print_jobs (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                project_id TEXT NOT NULL,
                point_code TEXT NOT NULL,
                material_code TEXT NOT NULL,
                title TEXT NOT NULL,
                width_mm INTEGER NOT NULL,
                height_mm INTEGER NOT NULL,
                bleed_mm INTEGER NOT NULL,
                material TEXT NOT NULL,
                source_image_path TEXT NOT NULL,
                source_px_w INTEGER NOT NULL,
                source_px_h INTEGER NOT NULL,
                effective_dpi REAL NOT NULL,
                min_dpi INTEGER NOT NULL DEFAULT 72,
                dpi_ok INTEGER NOT NULL DEFAULT 1,
                output_pdf_path TEXT NOT NULL DEFAULT '',
                output_filename TEXT NOT NULL DEFAULT '',
                status TEXT NOT NULL DEFAULT 'pending',
                created_at TEXT NOT NULL,
                UNIQUE(project_id, material_code)
            );
            """
        )

        now = bj_now_str()
        if conn.execute("SELECT COUNT(*) FROM hb_pricebook").fetchone()[0] == 0:
            for row in SEED_PRICEBOOK:
                conn.execute(
                    """
                    INSERT INTO hb_pricebook
                    (sku_code, name, category, material, unit, unit_price, pricing_mode, default_bleed_mm, min_dpi, notes, updated_at)
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                    """,
                    (*row, now),
                )

        if conn.execute("SELECT COUNT(*) FROM hb_projects").fetchone()[0] == 0:
            for proj in SEED_PROJECTS:
                pid = proj["id"]
                pts_dicts = []
                for idx, pt in enumerate(proj["points"], 1):
                    conn.execute(
                        """
                        INSERT INTO hb_points
                        (project_id, point_code, name, zone, sku_code, material, width_m, height_m, qty, unit, pricing_mode, unit_price, x_m, y_m, bleed_mm, min_dpi, sort_order)
                        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                        """,
                        (pid, *pt, idx),
                    )
                    pts_dicts.append(
                        {
                            "point_code": pt[0],
                            "name": pt[1],
                            "zone": pt[2],
                            "sku_code": pt[3],
                            "material": pt[4],
                            "width_m": pt[5],
                            "height_m": pt[6],
                            "qty": pt[7],
                            "unit": pt[8],
                            "pricing_mode": pt[9],
                            "unit_price": pt[10],
                            "x_m": pt[11],
                            "y_m": pt[12],
                            "bleed_mm": pt[13],
                            "min_dpi": pt[14],
                        }
                    )

                # Render concept effect image (using bundled real SAIG venue photo for Venue A!)
                bundled_real = Path(__file__).resolve().parent / "assets" / "saig_venue_real.jpg"
                venue_rel = ""
                base_photo: Path | None = None
                if pid == "PRJ-SAIG-2026" and bundled_real.is_file():
                    venue_rel = f"uploads/{pid}_venue_real.jpg"
                    dest = media_root / venue_rel
                    dest.parent.mkdir(parents=True, exist_ok=True)
                    dest.write_bytes(bundled_real.read_bytes())
                    base_photo = dest

                effect_rel = f"effects/{pid}_effect.png"
                render_effect_image(proj, pts_dicts, media_root / effect_rel, base_photo_path=base_photo)

                conn.execute(
                    """
                    INSERT INTO hb_projects
                    (id, name, client_name, venue_name, event_type, brief, style, width_m, depth_m, ceiling_m, budget, tax_rate, status, venue_photo_path, effect_image_path, plan_summary, created_at, updated_at)
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 'ready', ?, ?, ?, ?, ?)
                    """,
                    (
                        pid,
                        proj["name"],
                        proj["client_name"],
                        proj["venue_name"],
                        proj["event_type"],
                        proj["brief"],
                        proj["style"],
                        proj["width_m"],
                        proj["depth_m"],
                        proj["ceiling_m"],
                        proj["budget"],
                        proj["tax_rate"],
                        venue_rel,
                        effect_rel,
                        proj["plan_summary"],
                        now,
                        now,
                    ),
                )

                # Seed 10 high-DPI sample design artworks & pre-generate print PDFs for #29
                for idx, pt in enumerate(pts_dicts):
                    w_mm = max(200, int(round(pt["width_m"] * 1000)))
                    h_mm = max(200, int(round(pt["height_m"] * 1000)))
                    bleed = max(3, int(pt["bleed_mm"]))
                    min_dpi, _ = recommended_min_dpi(w_mm, h_mm)
                    art_rel = f"artworks/{pid}/{pt['point_code']}_artwork.png"
                    px_w, px_h, eff_dpi = generate_artwork_png(
                        pt["point_code"], pt["name"], w_mm, h_mm, pt["material"], idx, media_root / art_rel, min_dpi
                    )
                    out_fname = make_print_filename(pt["point_code"], pt["name"], w_mm, h_mm, pt["material"], bleed)
                    pdf_rel = f"print_pdfs/{pid}/{out_fname}"
                    pdf_meta = build_print_pdf(
                        media_root / art_rel,
                        media_root / pdf_rel,
                        pt["point_code"],
                        pt["name"],
                        w_mm,
                        h_mm,
                        bleed,
                        pt["material"],
                        min_dpi=min_dpi,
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
                            pid,
                            pt["point_code"],
                            pt["point_code"],
                            pt["name"],
                            w_mm,
                            h_mm,
                            bleed,
                            pt["material"],
                            art_rel,
                            px_w,
                            px_h,
                            pdf_meta["effective_dpi"],
                            min_dpi,
                            1 if pdf_meta["dpi_ok"] else 0,
                            pdf_rel,
                            out_fname,
                            now,
                        ),
                    )

                # Seed realistic partial field check-ins on Venue A (6 passed, 2 mismatch, 2 missing) for #28
                if pid == "PRJ-SAIG-2026":
                    seed_modes = [
                        ("HB-P01", "陈建国师傅", "ok", "主舞台桁架已固定，黑底喷绘绷紧无褶皱"),
                        ("HB-P02", "陈建国师傅", "ok", "签到墙木作封边完成，亚克力立体字居中上墙"),
                        ("HB-P03", "王强师傅", "ok", "迎宾门头配重已加满，主通道通行顺畅"),
                        ("HB-P04", "王强师傅", "mismatch", "西侧导视展板已立好，请核对画面版本"),
                        ("HB-P05", "李明师傅", "ok", "东侧赛程立牌摆放完毕"),
                        ("HB-P06", "李明师傅", "ok", "西廊 6 组赛道易拉宝已按序展开"),
                        ("HB-P07", "周磊师傅", "ok", "东廊导师席易拉宝摆放完成"),
                        ("HB-P08", "周磊师傅", "mismatch", "媒体采访背板已挂画，颜色偏红请确认"),
                    ]
                    for pcode, worker, mode, note in seed_modes:
                        art_rel = f"artworks/{pid}/{pcode}_artwork.png"
                        chk_rel = f"checkins/{pid}/{pcode}_seed.jpg"
                        make_simulated_checkin_photo(media_root / art_rel, mode, media_root / chk_rel, pcode)
                        comp = compare_checkin_photo(media_root / chk_rel, media_root / art_rel)
                        conn.execute(
                            """
                            INSERT INTO hb_checkins
                            (project_id, point_code, worker_name, photo_path, note, verdict, similarity_score, color_match, edge_match, diff_summary, suggestion, created_at)
                            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                            """,
                            (
                                pid,
                                pcode,
                                worker,
                                chk_rel,
                                note,
                                comp["verdict"],
                                comp["similarity_score"],
                                comp["color_match"],
                                comp["edge_match"],
                                comp["diff_summary"],
                                comp["suggestion"],
                                now,
                            ),
                        )
        conn.commit()
