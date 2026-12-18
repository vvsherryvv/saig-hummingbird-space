import { useEffect, useState } from "react";
import {
  AlertTriangle,
  Bug,
  CheckCircle2,
  FileSpreadsheet,
  ShieldAlert,
  Trash2,
  Upload,
  Wrench,
} from "lucide-react";
import { hbApi, type HBAuditReport, type HBBootstrap, type HBQuoteRow } from "../hbApi";

interface Props {
  data: HBBootstrap;
  onNotify: (msg: string) => void;
}

const ISSUE_LABELS: Record<string, string> = {
  MISSING_POINT: "漏项（对照点位清单）",
  EXTRA_POINT: "多余/未知点位",
  AREA_ERROR: "面积算错",
  LINE_TOTAL_ERROR: "行小计算错",
  PRICEBOOK_DRIFT: "单价偏离价格表",
  DIMENSION_MISMATCH: "尺寸/数量不符",
  SUMMARY_TAX_ERROR: "合计/税额算错",
  UPPERCASE_MISMATCH: "大小写金额不一致",
};

export function QuoteAuditPage({ data, onNotify }: Props) {
  const { project, quote } = data;
  const [rows, setRows] = useState<HBQuoteRow[]>(quote.rows);
  const [taxRate, setTaxRate] = useState<number>(quote.tax_rate);
  const [declSubtotal, setDeclSubtotal] = useState<string>(quote.subtotal.toFixed(2));
  const [declTax, setDeclTax] = useState<string>(quote.tax_amount.toFixed(2));
  const [declTotal, setDeclTotal] = useState<string>(quote.grand_total.toFixed(2));
  const [declUpper, setDeclUpper] = useState<string>(quote.rmb_upper);
  const [injectedNotes, setInjectedNotes] = useState<string[]>([]);
  const [report, setReport] = useState<HBAuditReport | null>(null);
  const [busy, setBusy] = useState(false);

  useEffect(() => {
    setRows(quote.rows);
    setTaxRate(quote.tax_rate);
    setDeclSubtotal(quote.subtotal.toFixed(2));
    setDeclTax(quote.tax_amount.toFixed(2));
    setDeclTotal(quote.grand_total.toFixed(2));
    setDeclUpper(quote.rmb_upper);
    setInjectedNotes([]);
    setReport(null);
  }, [project.id, quote.grand_total]);

  const runAudit = async (
    nextRows = rows,
    nextTax = taxRate,
    s = declSubtotal,
    t = declTax,
    tot = declTotal,
    up = declUpper,
  ) => {
    setBusy(true);
    try {
      const res = await hbApi.auditQuote(project.id, {
        rows: nextRows,
        tax_rate: nextTax,
        declared_subtotal: parseFloat(s),
        declared_tax: parseFloat(t),
        declared_total: parseFloat(tot),
        declared_upper: up,
      });
      setReport(res);
      onNotify(res.passed ? "报价单核算完全通过，大小写一致、零漏项！" : `已精准检出 ${res.issue_count} 处错漏`);
    } catch (err: any) {
      onNotify(err.message || "核验失败");
    } finally {
      setBusy(false);
    }
  };

  const handleInject5 = async () => {
    setBusy(true);
    try {
      const res = await hbApi.inject5Errors(project.id);
      setRows(res.corrupted.rows);
      setTaxRate(res.corrupted.tax_rate);
      setDeclSubtotal(res.corrupted.declared_subtotal.toFixed(2));
      setDeclTax(res.corrupted.declared_tax.toFixed(2));
      setDeclTotal(res.corrupted.declared_total.toFixed(2));
      setDeclUpper(res.corrupted.declared_upper);
      setInjectedNotes(res.corrupted.injected_summary);
      setReport(res.audit);
      onNotify(`已注入 5 处典型错漏，系统自动检出 ${res.audit.issue_count} 条异常！`);
    } catch (err: any) {
      onNotify(err.message || "注入测试失败");
    } finally {
      setBusy(false);
    }
  };

  const handleAutoFix = async () => {
    const fixed = report?.full_fixed ?? quote;
    setRows(fixed.rows);
    setTaxRate(fixed.tax_rate);
    setDeclSubtotal(fixed.subtotal.toFixed(2));
    setDeclTax(fixed.tax_amount.toFixed(2));
    setDeclTotal(fixed.grand_total.toFixed(2));
    setDeclUpper(fixed.rmb_upper);
    setInjectedNotes([]);
    await runAudit(
      fixed.rows,
      fixed.tax_rate,
      fixed.subtotal.toFixed(2),
      fixed.tax_amount.toFixed(2),
      fixed.grand_total.toFixed(2),
      fixed.rmb_upper,
    );
  };

  const handleUploadXlsx = async (file: File) => {
    setBusy(true);
    try {
      const res = await hbApi.auditQuoteXlsx(project.id, file);
      setRows(res.parsed.rows);
      setTaxRate(res.parsed.tax_rate);
      if (res.parsed.declared_subtotal != null) setDeclSubtotal(Number(res.parsed.declared_subtotal).toFixed(2));
      if (res.parsed.declared_tax != null) setDeclTax(Number(res.parsed.declared_tax).toFixed(2));
      if (res.parsed.declared_total != null) setDeclTotal(Number(res.parsed.declared_total).toFixed(2));
      if (res.parsed.declared_upper != null) setDeclUpper(String(res.parsed.declared_upper));
      setInjectedNotes([]);
      setReport(res.audit);
      onNotify(`已解析外部 Excel 并检出 ${res.audit.issue_count} 处错漏`);
    } catch (err: any) {
      onNotify(err.message || "Excel 解析失败");
    } finally {
      setBusy(false);
    }
  };

  const editCell = (idx: number, field: keyof HBQuoteRow, val: string) => {
    const next = rows.map((r, i) => {
      if (i !== idx) return r;
      if (field === "area_sqm" || field === "qty" || field === "unit_price" || field === "line_total" || field === "width_m" || field === "height_m") {
        const n = parseFloat(val);
        return { ...r, [field]: Number.isNaN(n) ? 0 : n };
      }
      return { ...r, [field]: val };
    });
    setRows(next);
  };

  const deleteRow = (idx: number) => {
    setRows((prev) => prev.filter((_, i) => i !== idx));
  };

  return (
    <div className="space-y-5">
      {/* Top Action & Redline Banner */}
      <div className="rounded-2xl border border-slate-200 bg-white p-5 shadow-sm space-y-4">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <div>
            <div className="flex items-center gap-2">
              <h2 className="text-lg font-bold text-slate-900">物料报价自动核算与错漏稽核台</h2>
              <span className="rounded-full bg-red-50 px-2.5 py-0.5 text-[11px] font-semibold text-red-700 border border-red-200">
                内部核算 · 历史报价单严禁外传
              </span>
            </div>
            <p className="mt-1 text-xs text-slate-500">
              自动复算面积、数量、单价、税点与财务大写金额，并逐项对照平面图点位清单与价格表，支持任意手动改错或上传外部 Excel 查漏。
            </p>
          </div>
          <div className="flex flex-wrap items-center gap-2">
            <button
              type="button"
              disabled={busy}
              onClick={handleInject5}
              className="inline-flex items-center gap-1.5 rounded-xl bg-amber-500 px-3.5 py-2 text-xs font-bold text-white shadow-sm hover:bg-amber-600"
            >
              <Bug className="h-4 w-4" /> 一键注入 5 处错漏测试
            </button>
            <button
              type="button"
              disabled={busy}
              onClick={() => runAudit()}
              className="inline-flex items-center gap-1.5 rounded-xl bg-slate-900 px-3.5 py-2 text-xs font-semibold text-white hover:bg-slate-800"
            >
              <ShieldAlert className="h-4 w-4" /> 立即全面核验
            </button>
            <button
              type="button"
              disabled={busy}
              onClick={handleAutoFix}
              className="inline-flex items-center gap-1.5 rounded-xl bg-emerald-600 px-3.5 py-2 text-xs font-semibold text-white hover:bg-emerald-700"
            >
              <Wrench className="h-4 w-4" /> 一键自动修复
            </button>
            <label className="inline-flex items-center gap-1.5 cursor-pointer rounded-xl border border-slate-200 bg-white px-3 py-2 text-xs font-medium text-slate-700 hover:bg-slate-50">
              <Upload className="h-4 w-4 text-blue-600" /> 上传修改后 Excel 查漏
              <input
                type="file"
                accept=".xlsx"
                className="hidden"
                onChange={(e) => {
                  const f = e.target.files?.[0];
                  if (f) handleUploadXlsx(f);
                  e.target.value = "";
                }}
              />
            </label>
            <a
              href={hbApi.exportQuoteXlsxUrl(project.id)}
              className="inline-flex items-center gap-1.5 rounded-xl border border-slate-200 bg-white px-3 py-2 text-xs font-medium text-slate-700 hover:bg-slate-50"
            >
              <FileSpreadsheet className="h-4 w-4 text-emerald-600" /> 导出合规 Excel
            </a>
          </div>
        </div>

        {/* Audit Result Panel */}
        {report && (
          <div
            className={`rounded-xl border p-4 ${
              report.passed
                ? "border-emerald-200 bg-emerald-50/70"
                : "border-red-200 bg-red-50/70"
            }`}
          >
            <div className="flex flex-wrap items-center justify-between gap-2">
              <div className="flex items-center gap-2">
                {report.passed ? (
                  <CheckCircle2 className="h-5 w-5 text-emerald-600" />
                ) : (
                  <AlertTriangle className="h-5 w-5 text-red-600" />
                )}
                <span className={`text-sm font-bold ${report.passed ? "text-emerald-900" : "text-red-900"}`}>
                  {report.passed
                    ? "全部核验通过：面积、小计、税点、大小写金额及点位清单 100% 准确无漏项！"
                    : `共精准定位 ${report.issue_count} 处错漏（含 ${report.missing_count} 项点位漏报），支持上方「一键自动修复」`}
                </span>
              </div>
              <span className="text-xs font-semibold text-slate-700">
                系统复算含税总计：¥{report.computed.grand_total.toLocaleString("zh-CN", { minimumFractionDigits: 2 })}（{report.computed.rmb_upper}）
              </span>
            </div>

            {injectedNotes.length > 0 && (
              <div className="mt-2.5 rounded-lg bg-white/80 px-3 py-2 text-xs text-slate-600 border border-amber-200">
                <strong className="text-amber-800">本次注入的 5 处模拟错漏：</strong>
                {injectedNotes.join(" ｜ ")}
              </div>
            )}

            {!report.passed && (
              <div className="mt-3 space-y-2">
                {report.issues.map((iss, i) => (
                  <div
                    key={i}
                    className="flex flex-wrap items-start justify-between gap-2 rounded-lg bg-white px-3 py-2 text-xs border border-red-100 shadow-xs"
                  >
                    <div className="flex items-start gap-2">
                      <span className="shrink-0 rounded bg-red-100 px-1.5 py-0.5 font-bold text-red-700">
                        {ISSUE_LABELS[iss.type] || iss.type}
                      </span>
                      <span className="text-slate-800">{iss.message}</span>
                    </div>
                    <span className="shrink-0 text-[11px] font-medium text-emerald-700">
                      应为：{String(iss.expected)}
                    </span>
                  </div>
                ))}
              </div>
            )}
          </div>
        )}
      </div>

      {/* Editable Quote Sheet (Judges can modify ANY cell, delete ANY row, or corrupt uppercase directly) */}
      <div className="rounded-2xl border border-slate-200 bg-white p-5 shadow-sm space-y-4">
        <div className="flex flex-wrap items-center justify-between gap-2">
          <h3 className="text-sm font-bold text-slate-900">待核验报价明细（导师可直接删行、改面积/单价/小计/大写后点「立即全面核验」）</h3>
          <div className="flex items-center gap-2 text-xs">
            <span className="text-slate-500">税率：</span>
            <select
              value={taxRate}
              onChange={(e) => setTaxRate(parseFloat(e.target.value))}
              className="rounded-lg border border-slate-200 bg-slate-50 px-2 py-1 text-xs font-medium"
            >
              <option value={0}>0%（不含税）</option>
              <option value={0.03}>3%（小规模普票）</option>
              <option value={0.06}>6%（文化创意专票）</option>
              <option value={0.13}>13%（物料销售专票）</option>
            </select>
          </div>
        </div>

        <div className="overflow-x-auto">
          <table className="w-full text-left text-xs border-collapse">
            <thead>
              <tr className="border-b border-slate-200 bg-slate-50 text-slate-600">
                <th className="py-2 px-2 font-semibold">点位</th>
                <th className="py-2 px-2 font-semibold">物料名称</th>
                <th className="py-2 px-2 font-semibold text-right">宽×高(m)</th>
                <th className="py-2 px-2 font-semibold text-right">填报面积(㎡)</th>
                <th className="py-2 px-2 font-semibold text-right">数量</th>
                <th className="py-2 px-2 font-semibold text-right">填报单价(元)</th>
                <th className="py-2 px-2 font-semibold text-right">填报小计(元)</th>
                <th className="py-2 px-2 font-semibold text-center">模拟漏项</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100">
              {rows.map((r, idx) => {
                const rowHasIssue = report?.issues.some((i) => i.point_code === r.point_code);
                return (
                  <tr key={`${r.point_code}-${idx}`} className={rowHasIssue ? "bg-red-50/50" : "hover:bg-slate-50"}>
                    <td className="py-2 px-2 font-bold text-slate-900">{r.point_code}</td>
                    <td className="py-2 px-2 text-slate-800">{r.name}</td>
                    <td className="py-2 px-2 text-right text-slate-500">
                      {r.width_m}×{r.height_m}
                    </td>
                    <td className="py-2 px-2 text-right">
                      <input
                        type="number"
                        step="0.1"
                        value={r.area_sqm}
                        onChange={(e) => editCell(idx, "area_sqm", e.target.value)}
                        className="w-20 rounded border border-slate-200 bg-white px-2 py-1 text-right"
                      />
                    </td>
                    <td className="py-2 px-2 text-right">
                      <input
                        type="number"
                        step="1"
                        value={r.qty}
                        onChange={(e) => editCell(idx, "qty", e.target.value)}
                        className="w-14 rounded border border-slate-200 bg-white px-2 py-1 text-right"
                      />
                    </td>
                    <td className="py-2 px-2 text-right">
                      <input
                        type="number"
                        step="5"
                        value={r.unit_price}
                        onChange={(e) => editCell(idx, "unit_price", e.target.value)}
                        className="w-20 rounded border border-slate-200 bg-white px-2 py-1 text-right"
                      />
                    </td>
                    <td className="py-2 px-2 text-right">
                      <input
                        type="number"
                        step="10"
                        value={r.line_total}
                        onChange={(e) => editCell(idx, "line_total", e.target.value)}
                        className="w-24 rounded border border-slate-200 bg-white px-2 py-1 text-right font-semibold"
                      />
                    </td>
                    <td className="py-2 px-2 text-center">
                      <button
                        type="button"
                        onClick={() => deleteRow(idx)}
                        title="删掉此行以模拟漏项"
                        className="rounded p-1 text-slate-400 hover:bg-red-50 hover:text-red-600"
                      >
                        <Trash2 className="h-3.5 w-3.5" />
                      </button>
                    </td>
                  </tr>
                );
              })}
            </tbody>
          </table>
        </div>

        {/* Declared Totals & Uppercase Check Bar */}
        <div className="grid grid-cols-1 gap-3 rounded-xl bg-slate-50 p-4 border border-slate-200 sm:grid-cols-4">
          <label className="text-xs font-medium text-slate-600">
            表底填报未税合计 (元)
            <input value={declSubtotal} onChange={(e) => setDeclSubtotal(e.target.value)} className="mt-1 w-full rounded-lg border border-slate-300 bg-white px-3 py-1.5 text-sm font-semibold" />
          </label>
          <label className="text-xs font-medium text-slate-600">
            表底填报税额 (元)
            <input value={declTax} onChange={(e) => setDeclTax(e.target.value)} className="mt-1 w-full rounded-lg border border-slate-300 bg-white px-3 py-1.5 text-sm font-semibold" />
          </label>
          <label className="text-xs font-medium text-slate-600">
            表底填报含税总计 (元)
            <input value={declTotal} onChange={(e) => setDeclTotal(e.target.value)} className="mt-1 w-full rounded-lg border border-slate-300 bg-white px-3 py-1.5 text-sm font-bold text-orange-700" />
          </label>
          <label className="text-xs font-medium text-slate-600 sm:col-span-4">
            表底填报人民币大写金额（尝试改错任意一个字再点核验）
            <input value={declUpper} onChange={(e) => setDeclUpper(e.target.value)} className="mt-1 w-full rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm font-bold text-blue-900" />
          </label>
        </div>
      </div>
    </div>
  );
}
