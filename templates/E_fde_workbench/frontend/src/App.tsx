import { useEffect, useState } from "react";
import {
  Calculator,
  Camera,
  Compass,
  Feather,
  Printer,
  SlidersHorizontal,
} from "lucide-react";
import { hbApi, type HBBootstrap, type HBProgress } from "./hbApi";
import { SpacePlanPage } from "./pages/SpacePlanPage";
import { QuoteAuditPage } from "./pages/QuoteAuditPage";
import { SiteCheckinPage } from "./pages/SiteCheckinPage";
import { PrintPrepressPage } from "./pages/PrintPrepressPage";
import { PricebookModal } from "./pages/PricebookModal";

type TabId = "plan" | "quote" | "checkin" | "print";

export function App() {
  const [data, setData] = useState<HBBootstrap | null>(null);
  const [tab, setTab] = useState<TabId>("plan");
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [toast, setToast] = useState<string | null>(null);
  const [showPricebook, setShowPricebook] = useState(false);

  const notify = (msg: string) => {
    setToast(msg);
    window.setTimeout(() => {
      setToast((cur) => (cur === msg ? null : cur));
    }, 3600);
  };

  const load = async (projectId?: string) => {
    setLoading(true);
    setError(null);
    try {
      const res = await hbApi.bootstrap(projectId);
      setData(res);
    } catch (err: any) {
      setError(err.message || "加载工作台失败");
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    load();
  }, []);

  const handleProgressUpdate = (progress: HBProgress) => {
    setData((prev) => (prev ? { ...prev, progress } : prev));
  };

  const tabs: Array<{ id: TabId; label: string; icon: typeof Compass }> = [
    { id: "plan", label: "空间方案", icon: Compass },
    { id: "quote", label: "报价核算", icon: Calculator },
    { id: "checkin", label: "现场验收", icon: Camera },
    { id: "print", label: "印刷出图", icon: Printer },
  ];

  return (
    <div className="min-h-screen bg-[#F6F8FB] text-slate-900">
      {/* Clean Agency Top Navigation */}
      <header className="sticky top-0 z-30 border-b border-slate-200 bg-white/95 backdrop-blur-sm">
        <div className="mx-auto flex max-w-7xl flex-wrap items-center justify-between gap-3 px-4 py-3">
          {/* Brand */}
          <div className="flex items-center gap-2.5">
            <div className="flex h-9 w-9 items-center justify-center rounded-xl bg-slate-900 text-orange-400 shadow-xs">
              <Feather className="h-5 w-5" />
            </div>
            <div>
              <div className="text-sm font-extrabold tracking-tight text-slate-900">蜂鸟空间 · 活动布置工作室</div>
              <div className="text-[11px] text-slate-500">江岸区蜂鸟创意 · 方案 / 报价 / 验收 / 印前一体化</div>
            </div>
          </div>

          {/* 4 Studio Tabs */}
          <nav className="order-3 flex w-full items-center gap-1 rounded-xl bg-slate-100 p-1 sm:order-2 sm:w-auto">
            {tabs.map((t) => {
              const Icon = t.icon;
              const active = tab === t.id;
              return (
                <button
                  key={t.id}
                  type="button"
                  onClick={() => setTab(t.id)}
                  className={`flex-1 sm:flex-initial inline-flex items-center justify-center gap-1.5 rounded-lg px-3.5 py-1.5 text-xs font-bold transition ${
                    active ? "bg-slate-900 text-white shadow-xs" : "text-slate-600 hover:text-slate-900"
                  }`}
                >
                  <Icon className="h-3.5 w-3.5" /> {t.label}
                </button>
              );
            })}
          </nav>

          {/* Venue Switcher + Editable Pricebook */}
          <div className="order-2 flex items-center gap-2 sm:order-3">
            {data && (
              <select
                aria-label="切换场地项目"
                value={data.project.id}
                onChange={(e) => load(e.target.value)}
                className="max-w-[200px] truncate rounded-xl border border-slate-200 bg-slate-50 px-2.5 py-1.5 text-xs font-semibold text-slate-800"
              >
                {data.projects.map((p) => (
                  <option key={p.id} value={p.id}>
                    {p.name.slice(0, 18)} ({p.width_m}×{p.depth_m}m)
                  </option>
                ))}
              </select>
            )}
            <button
              type="button"
              onClick={() => setShowPricebook(true)}
              className="inline-flex items-center gap-1 rounded-xl border border-slate-200 bg-white px-3 py-1.5 text-xs font-semibold text-slate-700 hover:bg-slate-50"
            >
              <SlidersHorizontal className="h-3.5 w-3.5 text-orange-600" /> 价格表
            </button>
          </div>
        </div>
      </header>

      {/* Main Studio Body */}
      <main className="mx-auto max-w-7xl px-4 py-5">
        {loading && !data && (
          <div className="rounded-2xl border border-slate-200 bg-white p-12 text-center text-sm text-slate-500">
            正在加载蜂鸟活动空间工作台与 2 个示例场地...
          </div>
        )}
        {error && (
          <div className="rounded-2xl border border-red-200 bg-red-50 p-4 text-sm text-red-700">
            {error}
          </div>
        )}
        {data && (
          <>
            {tab === "plan" && <SpacePlanPage data={data} onRefresh={setData} onNotify={notify} />}
            {tab === "quote" && <QuoteAuditPage data={data} onNotify={notify} />}
            {tab === "checkin" && (
              <SiteCheckinPage data={data} onUpdateProgress={handleProgressUpdate} onNotify={notify} />
            )}
            {tab === "print" && <PrintPrepressPage data={data} onRefresh={setData} onNotify={notify} />}
          </>
        )}
      </main>

      {/* Footer Compliance Statement */}
      <footer className="mx-auto max-w-7xl px-4 pb-8 pt-2 text-center text-[11px] text-slate-400">
        江岸区蜂鸟创意 · 活动与空间布置智能工作台 ｜ 效果图均已标注「示意」 ｜ 历史报价单、施工照片与设计原稿仅限本地内部使用，严禁外传
      </footer>

      {/* Toast Notification */}
      {toast && (
        <div className="fixed bottom-5 right-5 z-50 rounded-xl bg-slate-900 px-4 py-2.5 text-xs font-semibold text-white shadow-xl border border-slate-700">
          {toast}
        </div>
      )}

      {/* Shared Editable Pricebook Modal */}
      {showPricebook && data && (
        <PricebookModal
          pricebook={data.pricebook}
          onClose={() => setShowPricebook(false)}
          onUpdated={() => load(data.project.id)}
          onNotify={notify}
        />
      )}
    </div>
  );
}

export default App;
