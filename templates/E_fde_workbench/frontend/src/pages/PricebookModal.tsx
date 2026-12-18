import { useState } from "react";
import { Plus, Save, Trash2, X } from "lucide-react";
import { hbApi, type HBPricebookItem } from "../hbApi";

interface Props {
  pricebook: HBPricebookItem[];
  onClose: () => void;
  onUpdated: () => Promise<void>;
  onNotify: (msg: string) => void;
}

export function PricebookModal({ pricebook, onClose, onUpdated, onNotify }: Props) {
  const [items, setItems] = useState<HBPricebookItem[]>(pricebook);
  const [newSku, setNewSku] = useState("SKU-CUSTOM-01");
  const [newName, setNewName] = useState("新增定制物料");
  const [newMat, setNewMat] = useState("高清UV喷绘");
  const [newPrice, setNewPrice] = useState("150");
  const [newMode, setNewMode] = useState<"area" | "unit">("area");
  const [saving, setSaving] = useState(false);

  const saveRow = async (item: HBPricebookItem) => {
    setSaving(true);
    try {
      await hbApi.upsertPricebook(item);
      await onUpdated();
      onNotify(`价格表已更新：${item.sku_code} ¥${item.unit_price}/${item.unit}`);
    } catch (err: any) {
      onNotify(err.message || "保存失败");
    } finally {
      setSaving(false);
    }
  };

  const addSku = async (e: React.FormEvent) => {
    e.preventDefault();
    const item: HBPricebookItem = {
      sku_code: newSku,
      name: newName,
      category: "自定义物料",
      material: newMat,
      unit: newMode === "area" ? "㎡" : "套",
      unit_price: parseFloat(newPrice) || 100,
      pricing_mode: newMode,
      default_bleed_mm: 10,
      min_dpi: 72,
      notes: "现场价格表新增",
    };
    await saveRow(item);
    setItems((prev) => [...prev.filter((x) => x.sku_code !== item.sku_code), item]);
  };

  const removeSku = async (code: string) => {
    await hbApi.deletePricebook(code);
    setItems((prev) => prev.filter((x) => x.sku_code !== code));
    await onUpdated();
    onNotify(`已删除价格项 ${code}`);
  };

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center bg-slate-900/50 p-4 backdrop-blur-xs">
      <div className="flex max-h-[88vh] w-full max-w-4xl flex-col overflow-hidden rounded-2xl bg-white shadow-2xl">
        <div className="flex items-center justify-between border-b border-slate-200 px-5 py-4">
          <div>
            <h3 className="text-base font-bold text-slate-900">蜂鸟创意 · 标准物料价格表（系统实时可改）</h3>
            <p className="text-xs text-slate-500">修改单价后，新建活动方案与报价核算稽核均实时按最新价格表生效</p>
          </div>
          <button type="button" onClick={onClose} className="rounded-lg p-1.5 text-slate-500 hover:bg-slate-100">
            <X className="h-5 w-5" />
          </button>
        </div>

        <div className="overflow-y-auto p-5 space-y-4">
          <form onSubmit={addSku} className="grid grid-cols-2 gap-2 rounded-xl bg-slate-50 p-3 border border-slate-200 sm:grid-cols-6">
            <input value={newSku} onChange={(e) => setNewSku(e.target.value)} placeholder="SKU编码" className="rounded border border-slate-300 bg-white px-2 py-1 text-xs" required />
            <input value={newName} onChange={(e) => setNewName(e.target.value)} placeholder="物料名称" className="rounded border border-slate-300 bg-white px-2 py-1 text-xs" required />
            <input value={newMat} onChange={(e) => setNewMat(e.target.value)} placeholder="材质工艺" className="rounded border border-slate-300 bg-white px-2 py-1 text-xs" required />
            <select value={newMode} onChange={(e) => setNewMode(e.target.value as "area" | "unit")} className="rounded border border-slate-300 bg-white px-2 py-1 text-xs">
              <option value="area">按面积(㎡)</option>
              <option value="unit">按件/套</option>
            </select>
            <input type="number" value={newPrice} onChange={(e) => setNewPrice(e.target.value)} placeholder="单价" className="rounded border border-slate-300 bg-white px-2 py-1 text-xs" required />
            <button type="submit" disabled={saving} className="inline-flex items-center justify-center gap-1 rounded-lg bg-orange-600 px-3 py-1 text-xs font-bold text-white hover:bg-orange-700">
              <Plus className="h-3.5 w-3.5" /> 新增/更新
            </button>
          </form>

          <table className="w-full text-left text-xs border-collapse">
            <thead>
              <tr className="border-b border-slate-200 bg-slate-50 text-slate-600">
                <th className="py-2 px-2">编码</th>
                <th className="py-2 px-2">物料名称</th>
                <th className="py-2 px-2">材质工艺</th>
                <th className="py-2 px-2">计价</th>
                <th className="py-2 px-2 text-right">单价(元)</th>
                <th className="py-2 px-2 text-right">操作</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100">
              {items.map((it, idx) => (
                <tr key={it.sku_code}>
                  <td className="py-2 px-2 font-mono font-semibold text-slate-700">{it.sku_code}</td>
                  <td className="py-2 px-2 font-medium text-slate-900">{it.name}</td>
                  <td className="py-2 px-2 text-slate-600">{it.material}</td>
                  <td className="py-2 px-2 text-slate-500">{it.pricing_mode === "area" ? `按面积/${it.unit}` : `按件/${it.unit}`}</td>
                  <td className="py-2 px-2 text-right">
                    <input
                      type="number"
                      step="5"
                      value={it.unit_price}
                      onChange={(e) => {
                        const v = parseFloat(e.target.value) || 0;
                        setItems((prev) => prev.map((x, i) => (i === idx ? { ...x, unit_price: v } : x)));
                      }}
                      className="w-20 rounded border border-slate-200 px-2 py-1 text-right font-semibold"
                    />
                  </td>
                  <td className="py-2 px-2 text-right space-x-1">
                    <button
                      type="button"
                      disabled={saving}
                      onClick={() => saveRow(it)}
                      className="inline-flex items-center gap-1 rounded bg-emerald-600 px-2 py-1 text-[11px] font-semibold text-white hover:bg-emerald-700"
                    >
                      <Save className="h-3 w-3" /> 保存
                    </button>
                    <button
                      type="button"
                      onClick={() => removeSku(it.sku_code)}
                      className="inline-flex items-center rounded p-1 text-slate-400 hover:bg-red-50 hover:text-red-600"
                    >
                      <Trash2 className="h-3.5 w-3.5" />
                    </button>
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
