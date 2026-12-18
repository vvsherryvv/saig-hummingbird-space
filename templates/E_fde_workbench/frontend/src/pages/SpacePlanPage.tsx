import { useState } from "react";
import {
  Download,
  FileSpreadsheet,
  FileText,
  Layers,
  MapPin,
  Plus,
  RefreshCw,
  Save,
  Sparkles,
  Upload,
} from "lucide-react";
import { hbApi, type HBBootstrap, type HBPoint } from "../hbApi";

interface Props {
  data: HBBootstrap;
  onRefresh: (next: HBBootstrap) => void;
  onNotify: (msg: string) => void;
}

export function SpacePlanPage({ data, onRefresh, onNotify }: Props) {
  const { project, points, quote } = data;
  const [selectedCode, setSelectedCode] = useState<string>(points[0]?.point_code ?? "");
  const [editingPoints, setEditingPoints] = useState<HBPoint[] | null>(null);
  const [saving, setSaving] = useState(false);
  const [showCreate, setShowCreate] = useState(false);
  const [generating, setGenerating] = useState(false);
  const [showRawVenue, setShowRawVenue] = useState(false);

  // New venue brief state
  const [newName, setNewName] = useState("江岸科创峰会 · 主会场空间布置");
  const [newClient, setNewClient] = useState("江岸区科技创新中心");
  const [newVenue, setNewVenue] = useState("汉口国际会议厅（22m×15m）");
  const [newStyle, setNewStyle] = useState("现代科技蓝金");
  const [newWidth, setNewWidth] = useState("22");
  const [newDepth, setNewDepth] = useState("15");
  const [newBrief, setNewBrief] = useState(
    "下周办一场 250 人 AI 科技峰会，需要主舞台背景墙、嘉宾签到墙、迎宾门头、赛道易拉宝和动线防滑地贴，30 分钟内出齐方案和报价。",
  );
  const [venueFile, setVenueFile] = useState<File | null>(null);
  const [floorFile, setFloorFile] = useState<File | null>(null);

  const activePoints = editingPoints ?? points;
  const selectedPoint = activePoints.find((p) => p.point_code === selectedCode) ?? activePoints[0];

  const handleFieldChange = (idx: number, field: keyof HBPoint, raw: string) => {
    const base = editingPoints ? [...editingPoints] : points.map((p) => ({ ...p }));
    const item = { ...base[idx] };
    if (field === "width_m" || field === "height_m" || field === "qty" || field === "unit_price" || field === "x_m" || field === "y_m") {
      const n = parseFloat(raw);
      if (!Number.isNaN(n) && n >= 0) {
        (item as any)[field] = n;
      }
    } else {
      (item as any)[field] = raw;
    }
    base[idx] = item;
    setEditingPoints(base);
  };

  const handleSavePoints = async () => {
    if (!editingPoints) return;
    setSaving(true);
    try {
      const next = await hbApi.updatePoints(project.id, editingPoints, project.tax_rate);
      setEditingPoints(null);
      onRefresh(next);
      onNotify("点位尺寸、平面图坐标与报价单已同步更新");
    } catch (err: any) {
      onNotify(err.message || "保存失败");
    } finally {
      setSaving(false);
    }
  };

  const handleGenerate = async (e: React.FormEvent) => {
    e.preventDefault();
    setGenerating(true);
    try {
      const fd = new FormData();
      fd.append("name", newName);
      fd.append("client_name", newClient);
      fd.append("venue_name", newVenue);
      fd.append("style", newStyle);
      fd.append("width_m", newWidth);
      fd.append("depth_m", newDepth);
      fd.append("brief", newBrief);
      if (venueFile) fd.append("venue_photo", venueFile);
      if (floorFile) fd.append("floorplan_photo", floorFile);
      const next = await hbApi.generateProject(fd);
      const full = await hbApi.bootstrap(next.project.id);
      setShowCreate(false);
      setEditingPoints(null);
      onRefresh(full);
      onNotify(`已生成「${next.project.name}」完整方案、点位图、效果示意与报价单！`);
    } catch (err: any) {
      onNotify(err.message || "生成方案失败");
    } finally {
      setGenerating(false);
    }
  };

  // SVG proportional floorplan geometry
  const svgW = 640;
  const svgH = 420;
  const pad = 42;
  const scaleX = (svgW - pad * 2) / Math.max(1, project.width_m);
  const scaleY = (svgH - pad * 2) / Math.max(1, project.depth_m);

  return (
    <div className="space-y-5">
      {/* Hero Project Brief & Quick Actions */}
      <div className="rounded-2xl border border-slate-200 bg-white p-5 shadow-sm">
        <div className="flex flex-wrap items-start justify-between gap-4">
          <div className="space-y-1.5 max-w-3xl">
            <div className="flex flex-wrap items-center gap-2">
              <span className="inline-flex items-center gap-1 rounded-full bg-orange-50 px-2.5 py-0.5 text-xs font-semibold text-orange-700 border border-orange-200">
                <Sparkles className="h-3.5 w-3.5" /> 方案四件套已就绪
              </span>
              <span className="text-xs text-slate-500">
                场地尺寸 {project.width_m}m × {project.depth_m}m · 风格：{project.style}
              </span>
            </div>
            <h2 className="text-xl font-bold text-slate-900">{project.name}</h2>
            <p className="text-sm text-slate-600 leading-relaxed">{project.plan_summary}</p>
          </div>
          <div className="flex flex-wrap items-center gap-2">
            <button
              type="button"
              onClick={() => setShowCreate((v) => !v)}
              className="inline-flex items-center gap-1.5 rounded-xl bg-orange-600 px-3.5 py-2 text-sm font-semibold text-white shadow-sm hover:bg-orange-700 transition"
            >
              <Plus className="h-4 w-4" /> 新建场地一键出方案
            </button>
            <a
              href={hbApi.exportPlanDocxUrl(project.id)}
              className="inline-flex items-center gap-1.5 rounded-xl border border-slate-200 bg-white px-3.5 py-2 text-sm font-medium text-slate-700 hover:bg-slate-50"
            >
              <FileText className="h-4 w-4 text-blue-600" /> 导出 Word 提案
            </a>
            <a
              href={hbApi.exportQuoteXlsxUrl(project.id)}
              className="inline-flex items-center gap-1.5 rounded-xl border border-slate-200 bg-white px-3.5 py-2 text-sm font-medium text-slate-700 hover:bg-slate-50"
            >
              <FileSpreadsheet className="h-4 w-4 text-emerald-600" /> 导出 Excel 报价单
            </a>
          </div>
        </div>

        {/* KPI Summary Strip */}
        <div className="mt-4 grid grid-cols-2 gap-3 sm:grid-cols-4">
          <div className="rounded-xl bg-slate-50 px-4 py-3 border border-slate-100">
            <div className="text-xs text-slate-500">平面点位 / 物料数</div>
            <div className="mt-1 text-lg font-bold text-slate-900">{activePoints.length} 个点位</div>
          </div>
          <div className="rounded-xl bg-slate-50 px-4 py-3 border border-slate-100">
            <div className="text-xs text-slate-500">未税报价小计</div>
            <div className="mt-1 text-lg font-bold text-slate-900">¥{quote.subtotal.toLocaleString("zh-CN", { minimumFractionDigits: 2 })}</div>
          </div>
          <div className="rounded-xl bg-slate-50 px-4 py-3 border border-slate-100">
            <div className="text-xs text-slate-500">含税总计（税率 {(quote.tax_rate * 100).toFixed(0)}%）</div>
            <div className="mt-1 text-lg font-bold text-orange-600">¥{quote.grand_total.toLocaleString("zh-CN", { minimumFractionDigits: 2 })}</div>
          </div>
          <div className="rounded-xl bg-blue-50/70 px-4 py-3 border border-blue-100">
            <div className="text-xs text-blue-700">财务大写自动校验</div>
            <div className="mt-1 text-sm font-semibold text-blue-950 truncate" title={quote.rmb_upper}>
              {quote.rmb_upper}
            </div>
          </div>
        </div>

        {/* Collapsible New Venue Generator */}
        {showCreate && (
          <form onSubmit={handleGenerate} className="mt-5 rounded-2xl border border-orange-200 bg-orange-50/40 p-4 space-y-3">
            <div className="flex items-center justify-between">
              <h3 className="text-sm font-bold text-slate-900">输入场地信息与活动需求，秒级出齐 4 件套（支持上传实景照片与平面图）</h3>
              <button type="button" onClick={() => setShowCreate(false)} className="text-xs text-slate-500 hover:text-slate-700">
                收起
              </button>
            </div>
            <div className="grid grid-cols-1 gap-3 sm:grid-cols-3">
              <label className="block text-xs font-medium text-slate-700">
                活动方案名称
                <input value={newName} onChange={(e) => setNewName(e.target.value)} className="mt-1 w-full rounded-lg border border-slate-300 bg-white px-3 py-1.5 text-sm" required />
              </label>
              <label className="block text-xs font-medium text-slate-700">
                客户名称
                <input value={newClient} onChange={(e) => setNewClient(e.target.value)} className="mt-1 w-full rounded-lg border border-slate-300 bg-white px-3 py-1.5 text-sm" required />
              </label>
              <label className="block text-xs font-medium text-slate-700">
                目标场地
                <input value={newVenue} onChange={(e) => setNewVenue(e.target.value)} className="mt-1 w-full rounded-lg border border-slate-300 bg-white px-3 py-1.5 text-sm" required />
              </label>
              <label className="block text-xs font-medium text-slate-700">
                场地宽 (m)
                <input type="number" step="0.5" value={newWidth} onChange={(e) => setNewWidth(e.target.value)} className="mt-1 w-full rounded-lg border border-slate-300 bg-white px-3 py-1.5 text-sm" required />
              </label>
              <label className="block text-xs font-medium text-slate-700">
                场地深 (m)
                <input type="number" step="0.5" value={newDepth} onChange={(e) => setNewDepth(e.target.value)} className="mt-1 w-full rounded-lg border border-slate-300 bg-white px-3 py-1.5 text-sm" required />
              </label>
              <label className="block text-xs font-medium text-slate-700">
                视觉风格
                <input value={newStyle} onChange={(e) => setNewStyle(e.target.value)} className="mt-1 w-full rounded-lg border border-slate-300 bg-white px-3 py-1.5 text-sm" />
              </label>
            </div>
            <label className="block text-xs font-medium text-slate-700">
              客户需求描述
              <textarea rows={2} value={newBrief} onChange={(e) => setNewBrief(e.target.value)} className="mt-1 w-full rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm" />
            </label>
            <div className="flex flex-wrap items-center gap-4 text-xs text-slate-600">
              <label className="inline-flex items-center gap-2 cursor-pointer rounded-lg border border-dashed border-slate-300 bg-white px-3 py-1.5 hover:border-orange-400">
                <Upload className="h-3.5 w-3.5 text-orange-600" />
                <span>{venueFile ? `场地照：${venueFile.name}` : "上传场地实景照片（可选）"}</span>
                <input type="file" accept="image/*" className="hidden" onChange={(e) => setVenueFile(e.target.files?.[0] ?? null)} />
              </label>
              <label className="inline-flex items-center gap-2 cursor-pointer rounded-lg border border-dashed border-slate-300 bg-white px-3 py-1.5 hover:border-orange-400">
                <Upload className="h-3.5 w-3.5 text-blue-600" />
                <span>{floorFile ? `平面图：${floorFile.name}` : "上传场地平面图（可选）"}</span>
                <input type="file" accept="image/*" className="hidden" onChange={(e) => setFloorFile(e.target.files?.[0] ?? null)} />
              </label>
              <button
                type="submit"
                disabled={generating}
                className="ml-auto inline-flex items-center gap-1.5 rounded-xl bg-slate-900 px-4 py-2 text-sm font-semibold text-white hover:bg-slate-800 disabled:opacity-50"
              >
                {generating ? <RefreshCw className="h-4 w-4 animate-spin" /> : <Sparkles className="h-4 w-4" />}
                {generating ? "正在生成四件套..." : "立即生成完整布置方案"}
              </button>
            </div>
          </form>
        )}
      </div>

      {/* Main 2-Column Visual Canvas: Floorplan Map + Concept Rendering */}
      <div className="grid grid-cols-1 gap-5 lg:grid-cols-2">
        {/* Interactive Proportional Floorplan */}
        <div className="rounded-2xl border border-slate-200 bg-white p-4 shadow-sm flex flex-col">
          <div className="mb-3 flex items-center justify-between">
            <div>
              <h3 className="text-base font-bold text-slate-900 flex items-center gap-1.5">
                <MapPin className="h-4 w-4 text-orange-600" /> 场地比例平面点位图
              </h3>
              <p className="text-xs text-slate-500">
                严格按 {project.width_m}m × {project.depth_m}m 比例绘制，点击点位可与下方物料清单联动高亮
              </p>
            </div>
            {selectedPoint && (
              <span className="rounded-lg bg-slate-900 px-2.5 py-1 text-xs font-medium text-white">
                {selectedPoint.point_code} · ({selectedPoint.x_m}m, {selectedPoint.y_m}m)
              </span>
            )}
          </div>
          <div className="relative overflow-hidden rounded-xl border border-slate-200 bg-slate-50">
            <svg viewBox={`0 0 ${svgW} ${svgH}`} className="w-full h-auto block">
              {/* Architectural Grid */}
              <rect x={pad} y={pad} width={svgW - pad * 2} height={svgH - pad * 2} fill="#FFFFFF" stroke="#0F2942" strokeWidth="2.5" rx="6" />
              {Array.from({ length: 7 }).map((_, i) => {
                const gx = pad + ((svgW - pad * 2) * (i + 1)) / 8;
                return <line key={`vx-${i}`} x1={gx} y1={pad} x2={gx} y2={svgH - pad} stroke="#E2E8F0" strokeDasharray="4 4" />;
              })}
              {Array.from({ length: 5 }).map((_, i) => {
                const gy = pad + ((svgH - pad * 2) * (i + 1)) / 6;
                return <line key={`hy-${i}`} x1={pad} y1={gy} x2={svgW - pad} y2={gy} stroke="#E2E8F0" strokeDasharray="4 4" />;
              })}
              {/* Dimension rulers */}
              <text x={svgW / 2} y={24} textAnchor="middle" fontSize="12" fill="#334155" fontWeight="600">
                北侧主舞台方向 · 场宽 {project.width_m}m
              </text>
              <text x={svgW / 2} y={svgH - 12} textAnchor="middle" fontSize="12" fill="#64748B">
                南侧主入口 / 嘉宾签到动线
              </text>
              <text x={18} y={svgH / 2} textAnchor="middle" fontSize="11" fill="#64748B" transform={`rotate(-90 18 ${svgH / 2})`}>
                进深 {project.depth_m}m
              </text>

              {/* Center aisle guide */}
              <line x1={svgW / 2} y1={pad + 12} x2={svgW / 2} y2={svgH - pad - 12} stroke="#CBD5E1" strokeWidth="1.5" strokeDasharray="6 4" />

              {/* Spatial Points */}
              {activePoints.map((pt) => {
                const cx = pad + Math.min(project.width_m - 0.5, Math.max(0.5, pt.x_m)) * scaleX;
                const cy = pad + Math.min(project.depth_m - 0.5, Math.max(0.5, pt.y_m)) * scaleY;
                const active = pt.point_code === selectedCode;
                const boxW = Math.min(130, Math.max(24, pt.width_m * scaleX * 0.48));
                const boxH = Math.min(34, Math.max(18, pt.height_m * 6));
                return (
                  <g
                    key={pt.point_code}
                    onClick={() => setSelectedCode(pt.point_code)}
                    className="cursor-pointer"
                  >
                    <rect
                      x={cx - boxW / 2}
                      y={cy - boxH / 2}
                      width={boxW}
                      height={boxH}
                      rx="6"
                      fill={active ? "#EA580C" : "#0F2942"}
                      fillOpacity={active ? 0.95 : 0.85}
                      stroke={active ? "#FDE047" : "#FFFFFF"}
                      strokeWidth={active ? 2.5 : 1.5}
                    />
                    <text x={cx} y={cy + 4} textAnchor="middle" fontSize="10.5" fill="#FFFFFF" fontWeight="700">
                      {pt.point_code.replace("HB-", "")}
                    </text>
                    <text x={cx} y={cy + boxH / 2 + 12} textAnchor="middle" fontSize="9.5" fill="#334155" fontWeight="600">
                      {pt.name.slice(0, 6)} ({pt.width_m}×{pt.height_m}m)
                    </text>
                  </g>
                );
              })}
            </svg>
          </div>
          {selectedPoint && (
            <div className="mt-3 flex flex-wrap items-center justify-between gap-2 rounded-xl bg-slate-50 px-3.5 py-2.5 text-xs text-slate-700 border border-slate-100">
              <span>
                <strong className="text-slate-900">{selectedPoint.point_code} {selectedPoint.name}</strong> · 区域：{selectedPoint.zone} · 材质：{selectedPoint.material}
              </span>
              <span className="font-semibold text-orange-700">
                尺寸 {selectedPoint.width_m}×{selectedPoint.height_m}m · 数量 {selectedPoint.qty}{selectedPoint.unit}
              </span>
            </div>
          )}
        </div>

        {/* Concept Effect Rendering (with mandatory "效果示意" watermark) */}
        <div className="rounded-2xl border border-slate-200 bg-white p-4 shadow-sm flex flex-col">
          <div className="mb-3 flex items-center justify-between gap-2">
            <div>
              <h3 className="text-base font-bold text-slate-900 flex items-center gap-1.5">
                <Layers className="h-4 w-4 text-blue-600" /> 主视角空间效果示意
              </h3>
              <p className="text-xs text-slate-500">
                已按合规红线清晰标注「效果示意 · 非实景拍摄」，设计师微调参数后可立即给客户提案
              </p>
            </div>
            <div className="flex items-center gap-2 shrink-0">
              {project.venue_photo_path && (
                <button
                  type="button"
                  onClick={() => setShowRawVenue((v) => !v)}
                  className="rounded-full border border-slate-200 bg-slate-50 px-2.5 py-1 text-xs font-semibold text-slate-700 hover:bg-slate-100"
                >
                  {showRawVenue ? "看布置效果示意" : "对比原场地实拍"}
                </button>
              )}
              <span className="rounded-full bg-red-50 px-2.5 py-1 text-xs font-bold text-red-700 border border-red-200">
                效果示意 · 非实景
              </span>
            </div>
          </div>
          <div className="relative overflow-hidden rounded-xl border border-slate-200 bg-slate-900 flex-1 flex items-center">
            <img
              src={`${hbApi.mediaUrl(showRawVenue && project.venue_photo_path ? project.venue_photo_path : project.effect_image_path)}?t=${encodeURIComponent(project.updated_at)}`}
              alt={showRawVenue ? "原场地实拍照片" : "活动空间效果示意"}
              className="w-full h-auto object-cover"
            />
          </div>
          <div className="mt-3 flex items-center justify-between text-xs text-slate-500">
            <span>画面标注的主背景、签到墙及导视尺寸均与左侧点位图实时联动。</span>
            <a
              href={hbApi.mediaUrl(project.effect_image_path)}
              download={`${project.id}_效果示意.png`}
              className="inline-flex items-center gap-1 font-semibold text-blue-700 hover:underline"
            >
              <Download className="h-3.5 w-3.5" /> 下载高清效果图
            </a>
          </div>
        </div>
      </div>

      {/* Editable BOM + Synchronized Quote Table */}
      <div className="rounded-2xl border border-slate-200 bg-white p-5 shadow-sm">
        <div className="mb-3 flex flex-wrap items-center justify-between gap-3">
          <div>
            <h3 className="text-base font-bold text-slate-900">物料清单（BOM）与按价格表同步报价</h3>
            <p className="text-xs text-slate-500">设计师可直接微调尺寸、数量或单价，保存后自动刷新平面图、效果图与正式报价单</p>
          </div>
          {editingPoints && (
            <div className="flex items-center gap-2">
              <button
                type="button"
                onClick={() => setEditingPoints(null)}
                className="rounded-lg border border-slate-200 px-3 py-1.5 text-xs font-medium text-slate-600 hover:bg-slate-50"
              >
                放弃修改
              </button>
              <button
                type="button"
                disabled={saving}
                onClick={handleSavePoints}
                className="inline-flex items-center gap-1 rounded-lg bg-emerald-600 px-3.5 py-1.5 text-xs font-semibold text-white hover:bg-emerald-700"
              >
                <Save className="h-3.5 w-3.5" /> {saving ? "保存中..." : "保存微调并重算报价"}
              </button>
            </div>
          )}
        </div>

        <div className="overflow-x-auto">
          <table className="w-full text-left text-xs border-collapse">
            <thead>
              <tr className="border-b border-slate-200 bg-slate-50 text-slate-600">
                <th className="py-2.5 px-2.5 font-semibold">点位编号</th>
                <th className="py-2.5 px-2.5 font-semibold">物料名称</th>
                <th className="py-2.5 px-2.5 font-semibold">区域 / 坐标</th>
                <th className="py-2.5 px-2.5 font-semibold">材质工艺</th>
                <th className="py-2.5 px-2 font-semibold text-right">宽(m)</th>
                <th className="py-2.5 px-2 font-semibold text-right">高(m)</th>
                <th className="py-2.5 px-2 font-semibold text-right">面积(㎡)</th>
                <th className="py-2.5 px-2 font-semibold text-right">数量</th>
                <th className="py-2.5 px-2 font-semibold text-right">单价(元)</th>
                <th className="py-2.5 px-2.5 font-semibold text-right">行小计(元)</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100">
              {activePoints.map((pt, idx) => {
                const area = +(pt.width_m * pt.height_m).toFixed(2);
                const sub = +(
                  (pt.pricing_mode === "area" ? area * pt.qty : pt.qty) * pt.unit_price
                ).toFixed(2);
                const active = pt.point_code === selectedCode;
                return (
                  <tr
                    key={pt.point_code}
                    onClick={() => setSelectedCode(pt.point_code)}
                    className={`transition cursor-pointer ${active ? "bg-orange-50/70" : "hover:bg-slate-50"}`}
                  >
                    <td className="py-2 px-2.5 font-bold text-slate-900">{pt.point_code}</td>
                    <td className="py-2 px-2.5 font-medium text-slate-800">{pt.name}</td>
                    <td className="py-2 px-2.5 text-slate-500">
                      {pt.zone} <span className="text-[11px] text-slate-400">({pt.x_m},{pt.y_m}m)</span>
                    </td>
                    <td className="py-2 px-2.5 text-slate-600 max-w-[200px] truncate" title={pt.material}>
                      {pt.material}
                    </td>
                    <td className="py-2 px-2 text-right">
                      <input
                        type="number"
                        step="0.1"
                        value={pt.width_m}
                        onChange={(e) => handleFieldChange(idx, "width_m", e.target.value)}
                        className="w-16 rounded border border-slate-200 bg-white px-1.5 py-0.5 text-right text-xs"
                      />
                    </td>
                    <td className="py-2 px-2 text-right">
                      <input
                        type="number"
                        step="0.1"
                        value={pt.height_m}
                        onChange={(e) => handleFieldChange(idx, "height_m", e.target.value)}
                        className="w-16 rounded border border-slate-200 bg-white px-1.5 py-0.5 text-right text-xs"
                      />
                    </td>
                    <td className="py-2 px-2 text-right text-slate-600">{area.toFixed(2)}</td>
                    <td className="py-2 px-2 text-right">
                      <input
                        type="number"
                        step="1"
                        value={pt.qty}
                        onChange={(e) => handleFieldChange(idx, "qty", e.target.value)}
                        className="w-14 rounded border border-slate-200 bg-white px-1.5 py-0.5 text-right text-xs"
                      />
                    </td>
                    <td className="py-2 px-2 text-right">
                      <input
                        type="number"
                        step="5"
                        value={pt.unit_price}
                        onChange={(e) => handleFieldChange(idx, "unit_price", e.target.value)}
                        className="w-20 rounded border border-slate-200 bg-white px-1.5 py-0.5 text-right text-xs"
                      />
                    </td>
                    <td className="py-2 px-2.5 text-right font-semibold text-slate-900">
                      ¥{sub.toLocaleString("zh-CN", { minimumFractionDigits: 2 })}
                    </td>
                  </tr>
                );
              })}
            </tbody>
          </table>
        </div>
      </div>
    </div>
  );
}
