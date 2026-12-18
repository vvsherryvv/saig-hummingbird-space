import { useState } from "react";
import {
  AlertTriangle,
  Camera,
  CheckCircle2,
  ClipboardCopy,
  FileSpreadsheet,
  HelpCircle,
  Send,
  Smartphone,
  Sparkles,
} from "lucide-react";
import { hbApi, type HBBootstrap, type HBProgress } from "../hbApi";

interface Props {
  data: HBBootstrap;
  onUpdateProgress: (progress: HBProgress) => void;
  onNotify: (msg: string) => void;
}

const STATUS_BADGE = {
  passed: { label: "已完成", cls: "bg-emerald-100 text-emerald-800 border-emerald-200" },
  mismatch: { label: "与效果图不符", cls: "bg-amber-100 text-amber-800 border-amber-200" },
  missing: { label: "缺项/未安装", cls: "bg-red-100 text-red-700 border-red-200" },
};

export function SiteCheckinPage({ data, onUpdateProgress, onNotify }: Props) {
  const { project, progress } = data;
  const [pointCode, setPointCode] = useState<string>(
    progress.items.find((x) => x.verdict !== "passed")?.point_code ?? progress.items[0]?.point_code ?? "HB-P01",
  );
  const [workerName, setWorkerName] = useState("陈建国师傅");
  const [note, setNote] = useState("");
  const [photoFile, setPhotoFile] = useState<File | null>(null);
  const [demoMode, setDemoMode] = useState<"ok" | "mismatch" | "empty" | "">("ok");
  const [submitting, setSubmitting] = useState(false);
  const [lastResult, setLastResult] = useState<any | null>(null);

  const selectedItem = progress.items.find((i) => i.point_code === pointCode) ?? progress.items[0];

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setSubmitting(true);
    try {
      const fd = new FormData();
      fd.append("point_code", pointCode);
      fd.append("worker_name", workerName);
      fd.append("note", note);
      if (photoFile) {
        fd.append("photo", photoFile);
      } else {
        fd.append("demo_mode", demoMode || "ok");
      }
      const res = await hbApi.submitCheckin(project.id, fd);
      setLastResult(res.checkin);
      onUpdateProgress(res.progress);
      setPhotoFile(null);
      setNote("");
      const lbl =
        res.checkin.verdict === "passed"
          ? "验收通过"
          : res.checkin.verdict === "mismatch"
          ? "检出与效果图不符，已标黄提醒整改"
          : "识别为空场/缺项";
      onNotify(`${pointCode} 打卡完成：${lbl}`);
    } catch (err: any) {
      onNotify(err.message || "打卡提交失败");
    } finally {
      setSubmitting(false);
    }
  };

  const copyBrief = () => {
    navigator.clipboard?.writeText(progress.manager_brief);
    onNotify("已复制进度播报，可直接粘贴发微信给项目负责人！");
  };

  return (
    <div className="space-y-5">
      {/* Progress Overview KPI Strip */}
      <div className="rounded-2xl border border-slate-200 bg-white p-5 shadow-sm">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <div>
            <div className="flex flex-wrap items-center gap-2">
              <h2 className="text-lg font-bold text-slate-900">施工进度监控与师傅 3 步拍照打卡</h2>
              <span className="rounded-full bg-red-50 px-2.5 py-0.5 text-[11px] font-semibold text-red-700 border border-red-200">
                合规红线 · 现场照片仅限项目内部使用
              </span>
            </div>
            <p className="mt-1 text-xs text-slate-500">
              师傅手机端仅需「选点位 → 拍/传现场照 → 提交验收」3 步，系统自动对照效果图比对色调与结构并实时刷新负责人进度表。
            </p>
          </div>
          <div className="flex flex-wrap items-center gap-2">
            <button
              type="button"
              onClick={copyBrief}
              className="inline-flex items-center gap-1.5 rounded-xl bg-slate-900 px-3.5 py-2 text-xs font-semibold text-white hover:bg-slate-800"
            >
              <ClipboardCopy className="h-3.5 w-3.5" /> 一键复制进度播报发负责人
            </button>
            <a
              href={hbApi.exportProgressXlsxUrl(project.id)}
              className="inline-flex items-center gap-1.5 rounded-xl border border-slate-200 bg-white px-3.5 py-2 text-xs font-medium text-slate-700 hover:bg-slate-50"
            >
              <FileSpreadsheet className="h-4 w-4 text-emerald-600" /> 导出 Excel 进度表
            </a>
          </div>
        </div>

        <div className="mt-4 grid grid-cols-2 gap-3 sm:grid-cols-4">
          <div className="rounded-xl bg-slate-50 p-3.5 border border-slate-100">
            <div className="text-xs text-slate-500">整体完工率</div>
            <div className="mt-1 text-2xl font-extrabold text-slate-900">{progress.completion_pct}%</div>
            <div className="mt-1.5 h-1.5 w-full rounded-full bg-slate-200 overflow-hidden">
              <div className="h-full bg-emerald-500 rounded-full transition-all" style={{ width: `${progress.completion_pct}%` }} />
            </div>
          </div>
          <div className="rounded-xl bg-emerald-50/70 p-3.5 border border-emerald-100">
            <div className="text-xs text-emerald-700">已完成（验收通过）</div>
            <div className="mt-1 text-2xl font-extrabold text-emerald-700">{progress.passed} / {progress.total}</div>
          </div>
          <div className="rounded-xl bg-amber-50/70 p-3.5 border border-amber-100">
            <div className="text-xs text-amber-800">与效果图不符（待整改）</div>
            <div className="mt-1 text-2xl font-extrabold text-amber-700">{progress.mismatch} 个</div>
          </div>
          <div className="rounded-xl bg-red-50/70 p-3.5 border border-red-100">
            <div className="text-xs text-red-700">缺项 / 尚未安装</div>
            <div className="mt-1 text-2xl font-extrabold text-red-700">{progress.missing} 个</div>
          </div>
        </div>

        <div className="mt-3 rounded-xl bg-blue-50/60 px-4 py-2.5 text-xs text-blue-950 border border-blue-100">
          <strong>发负责人进度播报预览：</strong> {progress.manager_brief}
        </div>
      </div>

      {/* Main Split: Left = Mobile 3-Step Worker Check-in Card, Right = Point Checklist & Visual Diff */}
      <div className="grid grid-cols-1 gap-5 lg:grid-cols-12">
        {/* Mobile-First 3-Step Check-in Card */}
        <form
          onSubmit={handleSubmit}
          className="lg:col-span-5 rounded-2xl border-2 border-slate-900 bg-white p-5 shadow-md space-y-4 self-start"
        >
          <div className="flex items-center justify-between border-b border-slate-100 pb-3">
            <div className="flex items-center gap-2">
              <span className="flex h-8 w-8 items-center justify-center rounded-xl bg-orange-600 text-white">
                <Smartphone className="h-4 w-4" />
              </span>
              <div>
                <h3 className="text-sm font-bold text-slate-900">现场师傅手机打卡（3 步完成）</h3>
                <p className="text-[11px] text-slate-500">支持手机直接拍照，或一键选现场模拟样例演练</p>
              </div>
            </div>
            <span className="rounded-full bg-slate-100 px-2 py-0.5 text-[11px] font-semibold text-slate-700">≤3 步</span>
          </div>

          {/* Step 1 */}
          <div className="space-y-1.5">
            <div className="text-xs font-bold text-slate-800">第 1 步 · 选择施工点位与师傅姓名</div>
            <select
              value={pointCode}
              onChange={(e) => setPointCode(e.target.value)}
              className="w-full rounded-xl border border-slate-300 bg-slate-50 px-3 py-2 text-sm font-medium text-slate-900"
            >
              {progress.items.map((it) => (
                <option key={it.point_code} value={it.point_code}>
                  {it.point_code} · {it.name}（{STATUS_BADGE[it.verdict].label}）
                </option>
              ))}
            </select>
            <input
              value={workerName}
              onChange={(e) => setWorkerName(e.target.value)}
              placeholder="打卡师傅姓名"
              className="w-full rounded-xl border border-slate-200 px-3 py-1.5 text-xs"
            />
          </div>

          {/* Step 2 */}
          <div className="space-y-2">
            <div className="text-xs font-bold text-slate-800">第 2 步 · 现场拍照上传（或选择模拟实拍场景）</div>
            <label className="flex flex-col items-center justify-center gap-1.5 rounded-xl border-2 border-dashed border-orange-300 bg-orange-50/40 p-4 cursor-pointer hover:bg-orange-50 transition">
              <Camera className="h-6 w-6 text-orange-600" />
              <span className="text-xs font-semibold text-slate-800">
                {photoFile ? `已选照片：${photoFile.name}` : "点击调起手机相机拍照 / 选择现场照片"}
              </span>
              <span className="text-[11px] text-slate-500">自动叠加「仅限项目内部验收」水印并比对效果图</span>
              <input
                type="file"
                accept="image/*"
                capture="environment"
                className="hidden"
                onChange={(e) => {
                  const f = e.target.files?.[0] ?? null;
                  setPhotoFile(f);
                  if (f) setDemoMode("");
                }}
              />
            </label>

            <div className="grid grid-cols-3 gap-2">
              {[
                { id: "ok" as const, label: "模拟·合规实拍", cls: "border-emerald-300 bg-emerald-50 text-emerald-800" },
                { id: "mismatch" as const, label: "模拟·错版不符", cls: "border-amber-300 bg-amber-50 text-amber-800" },
                { id: "empty" as const, label: "模拟·空场缺项", cls: "border-red-300 bg-red-50 text-red-700" },
              ].map((opt) => (
                <button
                  key={opt.id}
                  type="button"
                  onClick={() => {
                    setPhotoFile(null);
                    setDemoMode(opt.id);
                  }}
                  className={`rounded-lg border px-2 py-1.5 text-[11px] font-semibold transition ${
                    !photoFile && demoMode === opt.id ? `${opt.cls} ring-2 ring-slate-900` : "border-slate-200 bg-white text-slate-600 hover:bg-slate-50"
                  }`}
                >
                  {opt.label}
                </button>
              ))}
            </div>
          </div>

          {/* Step 3 */}
          <div className="space-y-2">
            <div className="text-xs font-bold text-slate-800">第 3 步 · 提交并自动对照效果图验收</div>
            <input
              value={note}
              onChange={(e) => setNote(e.target.value)}
              placeholder="现场备注（选填，例如：已加固配重）"
              className="w-full rounded-xl border border-slate-200 px-3 py-1.5 text-xs"
            />
            <button
              type="submit"
              disabled={submitting}
              className="w-full inline-flex items-center justify-center gap-2 rounded-xl bg-orange-600 py-2.5 text-sm font-bold text-white shadow-sm hover:bg-orange-700 disabled:opacity-50"
            >
              <Send className="h-4 w-4" /> {submitting ? "正在视觉比对验收..." : `提交 ${pointCode} 现场验收打卡`}
            </button>
          </div>

          {lastResult && (
            <div
              className={`rounded-xl border p-3 text-xs space-y-1.5 ${
                lastResult.verdict === "passed"
                  ? "border-emerald-200 bg-emerald-50"
                  : lastResult.verdict === "mismatch"
                  ? "border-amber-200 bg-amber-50"
                  : "border-red-200 bg-red-50"
              }`}
            >
              <div className="flex items-center justify-between font-bold text-slate-900">
                <span className="flex items-center gap-1">
                  <Sparkles className="h-3.5 w-3.5 text-orange-600" /> 实时比对结论：{STATUS_BADGE[lastResult.verdict as keyof typeof STATUS_BADGE]?.label}
                </span>
                <span>吻合度 {lastResult.similarity_score}%</span>
              </div>
              <p className="text-slate-700 leading-relaxed">{lastResult.diff_summary}</p>
              <p className="text-slate-600"><strong>建议：</strong>{lastResult.suggestion}</p>
              {lastResult.photo_path && (
                <img
                  src={hbApi.mediaUrl(lastResult.photo_path)}
                  alt="现场验收照片"
                  className="mt-2 w-full rounded-lg border border-slate-200"
                />
              )}
            </div>
          )}
        </form>

        {/* Right: All Points Live Acceptance Board */}
        <div className="lg:col-span-7 rounded-2xl border border-slate-200 bg-white p-5 shadow-sm space-y-3">
          <div className="flex items-center justify-between">
            <h3 className="text-base font-bold text-slate-900">全部点位施工验收进度表（点击行可快速选中打卡）</h3>
            <span className="text-xs text-slate-500">共 {progress.total} 个点位</span>
          </div>

          <div className="space-y-2.5">
            {progress.items.map((item) => {
              const badge = STATUS_BADGE[item.verdict];
              const isSelected = item.point_code === pointCode;
              return (
                <div
                  key={item.point_code}
                  onClick={() => setPointCode(item.point_code)}
                  className={`rounded-xl border p-3 cursor-pointer transition ${
                    isSelected ? "border-orange-400 bg-orange-50/40 shadow-xs" : "border-slate-200 hover:bg-slate-50"
                  }`}
                >
                  <div className="flex flex-wrap items-center justify-between gap-2">
                    <div className="flex items-center gap-2">
                      {item.verdict === "passed" ? (
                        <CheckCircle2 className="h-4 w-4 text-emerald-600 shrink-0" />
                      ) : item.verdict === "mismatch" ? (
                        <AlertTriangle className="h-4 w-4 text-amber-600 shrink-0" />
                      ) : (
                        <HelpCircle className="h-4 w-4 text-red-500 shrink-0" />
                      )}
                      <span className="text-xs font-bold text-slate-900">{item.point_code}</span>
                      <span className="text-xs font-semibold text-slate-800">{item.name}</span>
                      <span className="text-[11px] text-slate-500">({item.zone} · {item.width_m}×{item.height_m}m)</span>
                    </div>
                    <div className="flex items-center gap-2">
                      {item.similarity_score != null && (
                        <span className="text-[11px] font-medium text-slate-600">
                          吻合度 {item.similarity_score}%
                        </span>
                      )}
                      <span className={`rounded-full border px-2 py-0.5 text-[11px] font-bold ${badge.cls}`}>
                        {badge.label}
                      </span>
                    </div>
                  </div>
                  <div className="mt-1.5 flex items-start gap-3">
                    {item.photo_path && (
                      <img
                        src={hbApi.mediaUrl(item.photo_path)}
                        alt={item.point_code}
                        className="h-14 w-24 shrink-0 rounded-lg object-cover border border-slate-200"
                      />
                    )}
                    <div className="text-[11px] text-slate-600 space-y-0.5">
                      <div>{item.diff_summary}</div>
                      <div className="text-slate-500">
                        {item.worker_name ? `师傅：${item.worker_name} · ${item.checked_at}` : "等待现场师傅拍照打卡"}
                      </div>
                    </div>
                  </div>
                </div>
              );
            })}
          </div>

          {selectedItem && selectedItem.photo_path && (
            <div className="rounded-xl bg-slate-50 p-3 border border-slate-200 text-xs text-slate-600">
              当前聚焦点位 <strong>{selectedItem.point_code}</strong> 整改/验收指引：{selectedItem.suggestion}
            </div>
          )}
        </div>
      </div>
    </div>
  );
}
