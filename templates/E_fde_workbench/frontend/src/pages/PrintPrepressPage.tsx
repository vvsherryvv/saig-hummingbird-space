import { useState } from "react";
import {
  Archive,
  CheckCircle2,
  Download,
  FileCheck2,
  Printer,
  RefreshCw,
  ShieldAlert,
  Upload,
} from "lucide-react";
import { hbApi, type HBBootstrap } from "../hbApi";

interface Props {
  data: HBBootstrap;
  onRefresh: (next: HBBootstrap) => void;
  onNotify: (msg: string) => void;
}

export function PrintPrepressPage({ data, onRefresh, onNotify }: Props) {
  const { project, print_jobs: jobs } = data;
  const [bleedOverride, setBleedOverride] = useState<string>("");
  const [busy, setBusy] = useState(false);

  // Custom upload form
  const [showUpload, setShowUpload] = useState(false);
  const [uCode, setUCode] = useState("HB-P11");
  const [uTitle, setUTitle] = useState("加急新增指引立牌");
  const [uW, setUW] = useState("800");
  const [uH, setUH] = useState("2000");
  const [uBleed, setUBleed] = useState("5");
  const [uMat, setUMat] = useState("高清PP背胶过哑膜");
  const [uFile, setUFile] = useState<File | null>(null);

  const dpiPassCount = jobs.filter((j) => j.dpi_ok).length;

  const handleRegenerateAll = async () => {
    setBusy(true);
    try {
      const override = bleedOverride.trim() ? parseInt(bleedOverride, 10) : undefined;
      const next = await hbApi.generateAllPrintPdfs(project.id, override);
      onRefresh(next);
      onNotify(`已一键重生成全部 ${next.print_jobs.length} 份带出血、裁切线与材质标注的印刷 PDF！`);
    } catch (err: any) {
      onNotify(err.message || "批量生成失败");
    } finally {
      setBusy(false);
    }
  };

  const handleUploadCustom = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!uFile) {
      onNotify("请先选择要转印刷 PDF 的设计稿图片");
      return;
    }
    setBusy(true);
    try {
      const fd = new FormData();
      fd.append("material_code", uCode);
      fd.append("title", uTitle);
      fd.append("width_mm", uW);
      fd.append("height_mm", uH);
      fd.append("bleed_mm", uBleed);
      fd.append("material", uMat);
      fd.append("artwork", uFile);
      const next = await hbApi.uploadCustomArtwork(project.id, fd);
      onRefresh(next);
      setShowUpload(false);
      setUFile(null);
      onNotify(`已按物料编号 ${uCode} 生成带出血与裁切线的印刷 PDF！`);
    } catch (err: any) {
      onNotify(err.message || "上传生成失败");
    } finally {
      setBusy(false);
    }
  };

  return (
    <div className="space-y-5">
      {/* Header & Batch Actions */}
      <div className="rounded-2xl border border-slate-200 bg-white p-5 shadow-sm space-y-4">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <div>
            <div className="flex flex-wrap items-center gap-2">
              <h2 className="text-lg font-bold text-slate-900">设计稿一键出印刷文件（印前自动加出血 / 裁切线 / 材质标注）</h2>
              <span className="rounded-full bg-red-50 px-2.5 py-0.5 text-[11px] font-semibold text-red-700 border border-red-200">
                合规红线 · 设计稿纯本地处理严禁外传
              </span>
            </div>
            <p className="mt-1 text-xs text-slate-500">
              输出符合 PDF 1.6 印前标准的真实物理毫米文件（含精确 MediaBox / BleedBox / TrimBox、矢量四角裁切线、套准十字、CMYK 色条与高清中文材质标牌），严格按物料编号命名。
            </p>
          </div>
          <div className="flex flex-wrap items-center gap-2">
            <a
              href={hbApi.exportPrintZipUrl(project.id)}
              className="inline-flex items-center gap-1.5 rounded-xl bg-orange-600 px-4 py-2 text-xs font-bold text-white shadow-sm hover:bg-orange-700"
            >
              <Archive className="h-4 w-4" /> 一键打包下载全部 {jobs.length} 个印刷 PDF (.zip)
            </a>
            <button
              type="button"
              onClick={() => setShowUpload((v) => !v)}
              className="inline-flex items-center gap-1.5 rounded-xl border border-slate-200 bg-white px-3.5 py-2 text-xs font-semibold text-slate-700 hover:bg-slate-50"
            >
              <Upload className="h-4 w-4 text-blue-600" /> 上传新设计稿转印刷 PDF
            </button>
          </div>
        </div>

        {/* Summary & Batch Bleed Regeneration */}
        <div className="flex flex-wrap items-center justify-between gap-3 rounded-xl bg-slate-50 p-3.5 border border-slate-200">
          <div className="flex flex-wrap items-center gap-5 text-xs">
            <span className="flex items-center gap-1.5 font-bold text-slate-900">
              <Printer className="h-4 w-4 text-orange-600" /> 已备齐 {jobs.length} 份成品印刷 PDF
            </span>
            <span className="flex items-center gap-1 font-semibold text-emerald-700">
              <FileCheck2 className="h-4 w-4" /> 分辨率预检达标：{dpiPassCount} / {jobs.length}
            </span>
            <span className="text-slate-500">命名规范：物料编号_名称_成品mm_材质_出血mm.pdf</span>
          </div>
          <div className="flex items-center gap-2">
            <input
              type="number"
              min={3}
              max={100}
              placeholder="统一出血 mm（留空按材质默认）"
              value={bleedOverride}
              onChange={(e) => setBleedOverride(e.target.value)}
              className="w-52 rounded-lg border border-slate-300 bg-white px-2.5 py-1.5 text-xs"
            />
            <button
              type="button"
              disabled={busy}
              onClick={handleRegenerateAll}
              className="inline-flex items-center gap-1.5 rounded-lg bg-slate-900 px-3 py-1.5 text-xs font-semibold text-white hover:bg-slate-800 disabled:opacity-50"
            >
              <RefreshCw className={`h-3.5 w-3.5 ${busy ? "animate-spin" : ""}`} /> 批量重生成全部 PDF
            </button>
          </div>
        </div>

        {/* Upload Custom Artwork Form */}
        {showUpload && (
          <form onSubmit={handleUploadCustom} className="rounded-xl border border-blue-200 bg-blue-50/40 p-4 space-y-3">
            <div className="text-xs font-bold text-slate-900">上传任意设计稿图片并指定尺寸/出血/材质，即时输出合规印刷 PDF</div>
            <div className="grid grid-cols-2 gap-3 sm:grid-cols-6">
              <label className="text-xs text-slate-700">
                物料编号
                <input value={uCode} onChange={(e) => setUCode(e.target.value)} className="mt-1 w-full rounded border border-slate-300 bg-white px-2 py-1 text-xs" required />
              </label>
              <label className="text-xs text-slate-700 sm:col-span-2">
                物料名称
                <input value={uTitle} onChange={(e) => setUTitle(e.target.value)} className="mt-1 w-full rounded border border-slate-300 bg-white px-2 py-1 text-xs" required />
              </label>
              <label className="text-xs text-slate-700">
                宽 (mm)
                <input type="number" value={uW} onChange={(e) => setUW(e.target.value)} className="mt-1 w-full rounded border border-slate-300 bg-white px-2 py-1 text-xs" required />
              </label>
              <label className="text-xs text-slate-700">
                高 (mm)
                <input type="number" value={uH} onChange={(e) => setUH(e.target.value)} className="mt-1 w-full rounded border border-slate-300 bg-white px-2 py-1 text-xs" required />
              </label>
              <label className="text-xs text-slate-700">
                出血 (mm)
                <input type="number" value={uBleed} onChange={(e) => setUBleed(e.target.value)} className="mt-1 w-full rounded border border-slate-300 bg-white px-2 py-1 text-xs" required />
              </label>
            </div>
            <div className="flex flex-wrap items-center gap-3">
              <input value={uMat} onChange={(e) => setUMat(e.target.value)} placeholder="材质工艺" className="rounded border border-slate-300 bg-white px-2.5 py-1.5 text-xs w-56" />
              <input type="file" accept="image/*" onChange={(e) => setUFile(e.target.files?.[0] ?? null)} className="text-xs" />
              <button
                type="submit"
                disabled={busy}
                className="ml-auto rounded-lg bg-blue-700 px-3.5 py-1.5 text-xs font-semibold text-white hover:bg-blue-800"
              >
                生成并加入印刷队列
              </button>
            </div>
          </form>
        )}
      </div>

      {/* 10-Item Print Preflight & Download Table */}
      <div className="rounded-2xl border border-slate-200 bg-white p-5 shadow-sm">
        <div className="overflow-x-auto">
          <table className="w-full text-left text-xs border-collapse">
            <thead>
              <tr className="border-b border-slate-200 bg-slate-50 text-slate-600">
                <th className="py-2.5 px-2 font-semibold">原稿预览</th>
                <th className="py-2.5 px-2 font-semibold">物料编号 & 名称</th>
                <th className="py-2.5 px-2 font-semibold">成品尺寸 / 含出血尺寸</th>
                <th className="py-2.5 px-2 font-semibold">材质工艺</th>
                <th className="py-2.5 px-2 font-semibold">原稿像素 & 分辨率预检</th>
                <th className="py-2.5 px-2 font-semibold">标准输出文件名</th>
                <th className="py-2.5 px-2 font-semibold text-right">成品 PDF</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100">
              {jobs.map((job) => (
                <tr key={job.id} className="hover:bg-slate-50">
                  <td className="py-2 px-2">
                    <img
                      src={hbApi.mediaUrl(job.source_image_path)}
                      alt={job.material_code}
                      className="h-11 w-16 rounded border border-slate-200 object-cover"
                    />
                  </td>
                  <td className="py-2 px-2">
                    <div className="font-bold text-slate-900">{job.material_code}</div>
                    <div className="text-slate-600">{job.title}</div>
                  </td>
                  <td className="py-2 px-2">
                    <div className="font-semibold text-slate-800">
                      成品 {job.width_mm} × {job.height_mm} mm
                    </div>
                    <div className="text-[11px] text-blue-700">
                      出血 +{job.bleed_mm}mm → {job.width_mm + job.bleed_mm * 2} × {job.height_mm + job.bleed_mm * 2} mm
                    </div>
                  </td>
                  <td className="py-2 px-2 text-slate-600 max-w-[170px]">{job.material}</td>
                  <td className="py-2 px-2">
                    <div className="flex items-center gap-1">
                      {job.dpi_ok ? (
                        <CheckCircle2 className="h-3.5 w-3.5 text-emerald-600 shrink-0" />
                      ) : (
                        <ShieldAlert className="h-3.5 w-3.5 text-red-600 shrink-0" />
                      )}
                      <span className={`font-bold ${job.dpi_ok ? "text-emerald-700" : "text-red-700"}`}>
                        {job.effective_dpi} DPI {job.dpi_ok ? "够印" : "偏低"}
                      </span>
                    </div>
                    <div className="text-[11px] text-slate-500">
                      {job.source_px_w}×{job.source_px_h}px · {job.dpi_standard_label}
                    </div>
                  </td>
                  <td className="py-2 px-2 font-mono text-[11px] text-slate-700 max-w-[240px] break-all">
                    {job.output_filename}
                  </td>
                  <td className="py-2 px-2 text-right">
                    <a
                      href={hbApi.printPdfUrl(job.id)}
                      className="inline-flex items-center gap-1 rounded-lg bg-slate-900 px-2.5 py-1.5 text-[11px] font-semibold text-white hover:bg-slate-800"
                    >
                      <Download className="h-3.5 w-3.5" /> 下载 PDF
                    </a>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </div>
    </div>
  );
}
