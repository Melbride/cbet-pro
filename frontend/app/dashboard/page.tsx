"use client";

import { useCallback, useEffect, useState } from "react";
import { useRouter } from "next/navigation";
import { clearSession, getSession, type Session } from "@/lib/session";
import { apiFetch } from "@/lib/api";
import UnitPicker, { type Unit } from "@/components/UnitPicker";
import ProjectForm, { type Project } from "@/components/ProjectForm";
import DocCard from "@/components/DocCard";
import { DOCS } from "@/lib/docs";
import PinInput from "@/components/PinInput";

type ProjectSummary = {
  project_id: string;
  unit_code?: string;
  unit_title: string;
  institution: string;
  trainer_name?: string;
  level?: string | null;
  cycle?: string | null;
  weeks: number;
  lessons_per_week?: number;
  created_at: string | null;
  docs: string[];
};

function formatUnitTitle(title: string) {
  if (title !== title.toLocaleUpperCase() || !/[A-Z]/.test(title)) return title;
  return title.toLocaleLowerCase().replace(/\b[a-z]/g, (letter) => letter.toLocaleUpperCase());
}

function WorkspaceLogoMark() {
  return (
    <span className="flex h-7 w-7 items-center justify-center rounded-md bg-[#1F5C3F] text-white">
      <svg
        aria-hidden="true"
        viewBox="0 0 24 24"
        fill="none"
        stroke="currentColor"
        strokeWidth="1.8"
        strokeLinecap="round"
        strokeLinejoin="round"
        className="h-[18px] w-[18px]"
      >
        <path d="M8 7V4a2 2 0 0 1 2-2h7l4 4v9a2 2 0 0 1-2 2h-1" />
        <path d="M17 2v4h4" />
        <rect x="3" y="8" width="13" height="14" rx="2" />
        <path d="m6.5 15 2 2 4-4" />
      </svg>
    </span>
  );
}

export default function DashboardPage() {
  const router = useRouter();
  const [session, setSession] = useState<Session | null>(null);
  const [projects, setProjects] = useState<ProjectSummary[] | null>(null);
  const [selected, setSelected] = useState<ProjectSummary | null>(null);
  const [paidDocTypes, setPaidDocTypes] = useState<string[]>([]);
  const [planFilter, setPlanFilter] = useState("");
  const [error, setError] = useState("");
  const [refreshKey, setRefreshKey] = useState(0);
  const [showStart, setShowStart] = useState(false);
  const [showHelp, setShowHelp] = useState(false);
  const [unit, setUnit] = useState<Unit | null>(null);
  const [activeNav, setActiveNav] = useState<"plans" | "catalog" | "help">("plans");
  const [showChangePin, setShowChangePin] = useState(false);
  const [cpCurrent, setCpCurrent] = useState("");
  const [cpNew, setCpNew] = useState("");
  const [cpLoading, setCpLoading] = useState(false);
  const [cpError, setCpError] = useState("");
  const [cpSuccess, setCpSuccess] = useState(false);

  useEffect(() => {
    const current = getSession();
    if (!current) router.replace("/login");
    else {
      setSession(current);
      const raw = localStorage.getItem("cbet_pending_unit");
      if (raw) {
        try {
          const pending: Unit = JSON.parse(raw);
          setUnit(pending);
          setShowStart(true);
        } catch { /* ignore malformed */ }
        localStorage.removeItem("cbet_pending_unit");
      }
    }
  }, [router]);

  async function handleChangePin(e: React.FormEvent) {
    e.preventDefault();
    setCpError(""); setCpLoading(true);
    try {
      await apiFetch("/auth/change-pin", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ current_pin: cpCurrent, new_pin: cpNew }),
      });
      setCpSuccess(true);
      setCpCurrent(""); setCpNew("");
    } catch (err) {
      setCpError(err instanceof Error ? err.message : "Failed to change PIN");
    } finally { setCpLoading(false); }
  }

  function openChangePin() {
    setCpCurrent(""); setCpNew(""); setCpError(""); setCpSuccess(false);
    setShowChangePin(true);
  }

  const loadProjects = useCallback(() => {
    if (!session?.userId) return;
    setError("");
    apiFetch<{ projects: ProjectSummary[] }>("/projects")
      .then((data) => {
        setProjects(data.projects);
        setSelected((current) => current ?? data.projects[0] ?? null);
      })
      .catch((err) => {
        setError(err instanceof Error ? err.message : "Could not load your plans");
        setProjects([]);
      });
  }, [session?.userId]);

  useEffect(() => loadProjects(), [loadProjects, refreshKey]);

  const loadPaidDocTypes = useCallback((projectId: string) => {
    apiFetch<{ paid_doc_types: string[] }>(`/projects/${projectId}/payments`)
      .then((data) => setPaidDocTypes(data.paid_doc_types))
      .catch(() => setPaidDocTypes([]));
  }, []);

  useEffect(() => {
    if (selected?.project_id) loadPaidDocTypes(selected.project_id);
  }, [selected?.project_id, loadPaidDocTypes]);

  if (!session) return null;

  const date = (value: string | null, includeYear = false) =>
    value
      ? new Date(value).toLocaleDateString("en-KE", {
          day: "numeric",
          month: "short",
          ...(includeYear ? { year: "numeric" } : {}),
        })
      : "Date unavailable";

  const handleCreated = (project: Project) => {
    const created: ProjectSummary = {
      ...project,
      institution: project.institution ?? "",
      trainer_name: session.name,
      created_at: new Date().toISOString(),
      docs: [],
      lessons_per_week: project.lessons_per_week,
    };
    setSelected(created);
    setShowStart(false);
    setUnit(null);
    setRefreshKey((key) => key + 1);
  };

  const updateDoc = (projectId: string, type: string) => {
    setProjects((current) =>
      current?.map((item) =>
        item.project_id === projectId && !item.docs.includes(type)
          ? { ...item, docs: [...item.docs, type] }
          : item
      ) ?? current
    );
    setSelected((current) =>
      current?.project_id === projectId && !current.docs.includes(type)
        ? { ...current, docs: [...current.docs, type] }
        : current
    );
  };

  const plans = projects ?? [];
  const visiblePlans = plans.filter((plan) =>
    `${plan.unit_title} ${plan.institution}`.toLowerCase().includes(planFilter.trim().toLowerCase())
  );
  const readyCount = plans.reduce((sum, plan) => sum + plan.docs.length, 0);
  const completedCount = plans.filter((plan) => plan.docs.length === DOCS.length).length;
  const inProgressCount = plans.filter((plan) => plan.docs.length > 0 && plan.docs.length < DOCS.length).length;
  const unitCount = new Set(plans.map((plan) => plan.unit_code || plan.unit_title)).size;
  const greetingHour = new Date().getHours();
  const greeting = greetingHour < 12 ? "Good morning" : greetingHour < 17 ? "Good afternoon" : "Good evening";
  const selectedPlan = selected && (plans.find((plan) => plan.project_id === selected.project_id) ?? selected);
  const learningPlanReady = selectedPlan?.docs.includes("learning_plan") ?? false;

  return (
    <div className="dashboard-shell min-h-screen bg-[#F7F8F6] text-slate-900 lg:flex">
      <aside className="dashboard-sidebar sticky top-0 hidden h-screen w-60 shrink-0 flex-col justify-between border-r border-[#E5E7EB] bg-white px-3 py-4 lg:flex">
        <div className="mb-4 flex items-center gap-2.5 px-2">
          <WorkspaceLogoMark />
          <span className="text-sm font-bold">Scholar-Pro</span>
        </div>
        <nav className="space-y-1 text-sm">
          <button onClick={() => { setActiveNav("plans"); setShowStart(false); }} className={`flex w-full items-center gap-3 rounded-lg px-3 py-2 ${activeNav === "plans" ? "bg-[#EBF5EF] font-semibold text-[#1F5C3F]" : "text-slate-600 hover:bg-slate-50"}`} aria-current={activeNav === "plans" ? "page" : undefined}>
            <span aria-hidden="true">☷</span> My plans
          </button>
          <button onClick={() => { setActiveNav("catalog"); setShowStart(false); setUnit(null); }} className={`flex w-full items-center gap-3 rounded-lg px-3 py-2 ${activeNav === "catalog" ? "bg-[#EBF5EF] font-semibold text-[#1F5C3F]" : "text-slate-600 hover:bg-slate-50"}`} aria-current={activeNav === "catalog" ? "page" : undefined}>
            <span aria-hidden="true">▣</span> Unit catalog
          </button>
          <button onClick={() => { setActiveNav("help"); setShowHelp(true); }} className={`flex w-full items-center gap-3 rounded-lg px-3 py-2 ${activeNav === "help" ? "bg-[#EBF5EF] font-semibold text-[#1F5C3F]" : "text-slate-600 hover:bg-slate-50"}`} aria-current={activeNav === "help" ? "page" : undefined}>
            <span aria-hidden="true">ⓘ</span> Help
          </button>
        </nav>
        <div className="mt-auto border-t border-slate-200 px-2 pt-2 pb-3 text-xs">
          {session.name && <p className="font-semibold text-sm text-[#111827]">{session.name}</p>}
          <p className="mt-0.5 text-xs text-[#6B7280]">{session.phone}</p>
          <div className="mt-2 flex items-center gap-2">
            <button onClick={openChangePin} className="text-slate-500 hover:text-slate-900">Change PIN</button>
            <span className="text-[#D1D5DB]">·</span>
            <button onClick={() => { clearSession(); router.replace("/"); }} className="text-slate-500 hover:text-red-600">Log out</button>
          </div>
        </div>
      </aside>

      <main className="min-w-0 w-full flex-1 bg-[#F7F8F6] px-3 pt-1 pb-3 sm:px-5 lg:h-screen lg:overflow-y-auto lg:px-6 lg:pt-2 lg:pb-4">
        <div className="mx-auto min-w-0 w-full max-w-[1500px]">
          <div className="mb-2 lg:hidden">
            <div className="flex items-center gap-2">
              <WorkspaceLogoMark />
              <span className="text-sm font-bold">Scholar-Pro</span>
            </div>
            <nav aria-label="Mobile navigation" className="mt-2 flex gap-2 overflow-x-auto pb-1">
              <button onClick={() => { setActiveNav("plans"); setShowStart(false); }} className={`shrink-0 rounded-full px-3 py-1.5 text-xs font-medium ${activeNav === "plans" ? "bg-[#EBF5EF] text-[#1F5C3F]" : "bg-white text-slate-600"}`}>My plans</button>
              <button onClick={() => { setActiveNav("catalog"); setShowStart(false); setUnit(null); }} className={`shrink-0 rounded-full px-3 py-1.5 text-xs font-medium ${activeNav === "catalog" ? "bg-[#EBF5EF] text-[#1F5C3F]" : "bg-white text-slate-600"}`}>Unit catalog</button>
              <button onClick={() => { setActiveNav("help"); setShowHelp(true); }} className={`shrink-0 rounded-full px-3 py-1.5 text-xs font-medium ${activeNav === "help" ? "bg-[#EBF5EF] text-[#1F5C3F]" : "bg-white text-slate-600"}`}>Help</button>
              <button onClick={openChangePin} className="shrink-0 rounded-full bg-white px-3 py-1.5 text-xs font-medium text-slate-600">Change PIN</button>
              <button onClick={() => { clearSession(); router.replace("/"); }} className="shrink-0 rounded-full bg-white px-3 py-1.5 text-xs font-medium text-slate-600">Log out</button>
            </nav>
          </div>
          <div className="mb-1.5 flex flex-col items-start gap-2 sm:flex-row sm:items-center sm:justify-between">
            <div>
              <h1 className="text-2xl font-bold tracking-tight sm:text-3xl">{activeNav === "catalog" ? "Unit Catalog" : `${greeting}${session.name ? `, ${session.name.split(" ")[0]}` : ""}`}</h1>
              <p className="mt-0.5 text-sm text-slate-500">{activeNav === "catalog" ? "Search the unit catalog or upload a curriculum PDF." : "Here is where your plans stand today."}</p>
            </div>
            <button onClick={() => { setShowStart((show) => !show); setUnit(null); setActiveNav("plans"); }} className="w-full rounded-lg bg-[#1F5C3F] px-3.5 py-2.5 text-sm font-semibold text-white shadow-sm hover:bg-[#174630] sm:w-auto sm:px-4">
              <span aria-hidden="true">＋</span><span className="hidden sm:inline"> &nbsp;Start a new plan</span><span className="sm:hidden"> Start plan</span>
            </button>
          </div>

          {activeNav !== "catalog" && <section aria-label="Plan summary" className="dashboard-summary mb-3 grid grid-cols-2 gap-2 lg:grid-cols-4">
            {[
              { label: "Plans", value: plans.length, note: `across ${unitCount} units` },
              { label: "Documents ready", value: readyCount, note: `of ${plans.length * DOCS.length}` },
              { label: "In progress", value: inProgressCount, note: "need attention" },
              { label: "Completed", value: completedCount, note: "all 5 documents" },
            ].map((item) => (
              <div key={item.label} className="rounded-xl border border-[#E5E7EB] bg-white p-3">
                <p className="text-xs text-slate-500">{item.label}</p>
                <p className="mt-0.5 text-xl font-bold leading-6">{item.value}</p>
                <p className="mt-0.5 text-xs text-slate-500">{item.note}</p>
              </div>
            ))}
          </section>}

          {activeNav === "catalog" ? (
              <section className="rounded-xl border border-[#E5E7EB] bg-white p-4 shadow-sm sm:p-5">
              <div className="max-w-2xl">
                <div className="mb-4">
                  <h2 className="text-lg font-bold">Find a unit</h2>
                  <p className="mt-1 text-sm text-slate-500">Search by unit title or code, then start a plan for that unit.</p>
                </div>
                <UnitPicker mode="catalog" onSelect={(selectedUnit) => { setUnit(selectedUnit); setShowStart(true); }} />
              </div>
            </section>
          ) : <>
            {error && <p className="mb-4 rounded-lg bg-red-50 p-3 text-sm text-red-700">{error}</p>}
            {!projects && <p className="rounded-xl border border-slate-200 bg-white p-6 text-sm text-slate-500">Loading your plans…</p>}
            {projects?.length === 0 && (
              <section className="flex flex-col items-center justify-center rounded-xl border border-slate-200 bg-white px-6 py-16 text-center sm:py-24">
                <span className="flex h-12 w-12 items-center justify-center rounded-full bg-[#EBF5EF] text-2xl">📋</span>
                <h2 className="mt-4 text-lg font-bold">No plans yet</h2>
                <p className="mt-2 max-w-sm text-sm text-slate-500">
                  Search from 1,160+ CDACC units or upload a curriculum PDF to create your first plan.
                </p>
                <button
                  onClick={() => { setShowStart(true); setUnit(null); }}
                  className="mt-6 rounded-lg bg-[#1F5C3F] px-5 py-2.5 text-sm font-semibold text-white hover:bg-[#174630]">
                  + Start a new plan
                </button>
              </section>
            )}

            {projects && projects.length > 0 && (
            <div className="dashboard-content-grid grid w-full min-w-0 grid-cols-1 items-start gap-3 lg:grid-cols-12">
              <section className="dashboard-plans-column min-w-0 self-start overflow-hidden rounded-xl border border-[#E5E7EB] bg-white lg:col-span-4">
                <h2 className="border-b border-slate-200 px-3 py-2 text-sm font-semibold">All plans <span className="font-normal text-slate-500">· {plans.length}</span></h2>
                <div className="px-3 pt-2">
                  <input
                    type="search"
                    value={planFilter}
                    onChange={(event) => setPlanFilter(event.target.value)}
                    placeholder="Filter by unit or school..."
                    aria-label="Filter plans by unit or school"
                    className="w-full rounded-lg border border-[#D1D5DB] bg-white px-3 py-2 text-sm text-slate-800 placeholder:text-slate-400 focus:outline-none focus:ring-2 focus:ring-[#1F5C3F]"
                  />
                  {visiblePlans.length > 4 && <p className="mt-1.5 text-xs text-slate-500">Showing 4 of {visiblePlans.length} matching plans. Use the filter to find another.</p>}
                </div>
                <ul className="space-y-1.5 p-3">
                  {visiblePlans.length === 0 ? (
                    <li className="rounded-lg bg-slate-50 p-3 text-sm text-slate-500">No plans match that filter.</li>
                  ) : visiblePlans.slice(0, 4).map((plan) => {
                    const active = selectedPlan?.project_id === plan.project_id;
                    const count = plan.docs.length;
                    return <li key={plan.project_id}>
                      <button onClick={() => setSelected(plan)} className={`block w-full rounded-xl border p-3 text-left transition focus:outline-none focus-visible:outline-none ${active ? "border-[#1F5C3F] bg-[#F3F8F5] shadow-xs" : "border-[#E5E7EB] bg-white hover:bg-slate-50"}`}>
                        <div className="flex items-start justify-between gap-2">
                          <span className="truncate text-sm font-semibold">{formatUnitTitle(plan.unit_title)}</span>
                          <span className="shrink-0 text-xs text-slate-500">{count} of 5</span>
                        </div>
                        <p className="mt-0.5 truncate text-xs text-slate-500">{plan.institution} · {date(plan.created_at)}</p>
                        <span className="mt-2 block h-1 overflow-hidden rounded-full bg-[#E5E7EB]"><span className="block h-full rounded-full bg-green-800" style={{ width: `${Math.min(count / DOCS.length, 1) * 100}%` }} /></span>
                      </button>
                    </li>;
                  })}
                </ul>
              </section>

              {selectedPlan && <section className="dashboard-detail-column min-w-0 w-full overflow-hidden rounded-xl border border-[#E5E7EB] bg-white p-4 sm:p-5 lg:col-span-8">
                <div className="border-b border-slate-200">
                  <div className="flex flex-wrap items-start justify-between gap-2">
                    <div>
                      <h2 className="text-lg font-bold leading-6">{formatUnitTitle(selectedPlan.unit_title)}</h2>
                      <p className="mt-0.5 text-xs text-slate-500">{selectedPlan.unit_code}{selectedPlan.level ? ` · Level ${selectedPlan.level}` : ""}{selectedPlan.cycle ? ` · ${selectedPlan.cycle.toLowerCase().startsWith("cycle") ? selectedPlan.cycle : `Cycle ${selectedPlan.cycle}`}` : ""}</p>
                    </div>
                    <span className={`rounded-full px-2.5 py-1 text-xs font-semibold ${selectedPlan.docs.length === DOCS.length ? "bg-[#EBF5EF] text-[#1F5C3F]" : "bg-[#FEF3C7] text-[#B45309]"}`}>
                      {selectedPlan.docs.length === DOCS.length ? "Completed" : `In progress · ${selectedPlan.docs.length} of 5 documents`}
                    </span>
                  </div>
                  <div className="mt-3 mb-4 grid grid-cols-2 gap-x-3 gap-y-2 rounded-lg bg-[#F7F8F6] px-3 py-2.5 text-xs sm:flex sm:flex-wrap sm:items-center sm:justify-between sm:gap-x-6 sm:gap-y-2">
                    <div><p className="text-slate-500">Institution</p><p className="mt-0.5 font-semibold">{selectedPlan.institution}</p></div>
                    <div><p className="text-slate-500">Trainer</p><p className="mt-0.5 font-semibold">{selectedPlan.trainer_name || session.name || "—"}</p></div>
                    <div><p className="text-slate-500">Schedule</p><p className="mt-0.5 font-semibold sm:whitespace-nowrap">{selectedPlan.weeks === 1 ? "1 week" : `${selectedPlan.weeks} weeks`} · {selectedPlan.lessons_per_week === 1 ? "1 lesson" : `${selectedPlan.lessons_per_week ?? "—"} lessons`} a week</p></div>
                    <div><p className="text-slate-500">Created</p><p className="mt-0.5 font-semibold">{date(selectedPlan.created_at, true)}</p></div>
                  </div>
                </div>
                <div>
                  {DOCS.map((doc, index) => <div key={`${selectedPlan.project_id}-${doc.type}`} className={index < DOCS.length - 1 ? "border-b border-[#F3F4F6]" : ""}>
                    <DocCard
                      layout="row"
                      projectId={selectedPlan.project_id}
                      title={doc.title}
                      description={doc.description}
                      path={doc.path}
                      docType={doc.type}
                      price={doc.price}
                      hasDoc={selectedPlan.docs.includes(doc.type)}
                      isPaid={paidDocTypes.includes(doc.type)}
                      disabled={doc.needsPlan && !learningPlanReady}
                      disabledNote="Generate your Learning Plan first."
                      waitText={doc.waitText}
                      fallbackFilename={doc.filename}
                      userPhone={session.phone ?? ""}
                      onGenerated={() => updateDoc(selectedPlan.project_id, doc.type)}
                      onPaid={() => loadPaidDocTypes(selectedPlan.project_id)}
                    />
                  </div>)}
                </div>
              </section>}
            </div>
            )}
          </>}
        </div>
      </main>

      {showStart && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/40 p-4" role="presentation" onClick={() => { setShowStart(false); setUnit(null); }}>
          <section className="max-h-[90vh] w-full max-w-lg overflow-y-auto rounded-xl bg-white p-6 shadow-xl" role="dialog" aria-modal="true" aria-labelledby="start-plan-heading" onClick={(event) => event.stopPropagation()}>
            <div className="mb-4 flex items-start justify-between gap-4">
              <div><h2 id="start-plan-heading" className="text-lg font-bold">Start a new plan</h2><p className="mt-1 text-sm text-slate-500">Choose your unit and add your teaching details.</p></div>
              <button onClick={() => { setShowStart(false); setUnit(null); }} aria-label="Close" className="rounded px-2 py-1 text-xl text-slate-500 hover:bg-slate-100">×</button>
            </div>
            {!unit ? <UnitPicker onSelect={setUnit} /> : <>
              <div className="mb-4 flex items-start justify-between rounded-lg bg-[#EBF5EF] p-3">
                <div><p className="font-semibold">{unit.unit_title}</p><p className="text-xs text-slate-600">{unit.unit_code} · {unit.level} · {unit.cycle}</p></div>
                <button onClick={() => setUnit(null)} className="rounded-lg border border-[#D1D5DB] bg-white px-3 py-1.5 text-sm font-medium text-[#374151] hover:bg-[#F9FAFB]">Change unit</button>
              </div>
              <ProjectForm unit={unit} userId={session.userId ?? ""} defaultName={session.name} onCreated={(project) => { handleCreated(project); setActiveNav("plans"); }} />
            </>}
          </section>
        </div>
      )}

      {showChangePin && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/40 p-4" role="presentation" onClick={() => setShowChangePin(false)}>
          <section className="w-full max-w-sm rounded-xl bg-white p-6 shadow-xl" role="dialog" aria-modal="true" aria-labelledby="change-pin-heading" onClick={(e) => e.stopPropagation()}>
            <div className="mb-4 flex items-start justify-between">
              <h2 id="change-pin-heading" className="text-lg font-bold">Change PIN</h2>
              <button onClick={() => setShowChangePin(false)} aria-label="Close" className="rounded px-2 py-1 text-xl text-slate-500 hover:bg-slate-100">×</button>
            </div>
            {cpSuccess ? (
              <div className="space-y-4">
                <p className="rounded-lg bg-[#EBF5EF] px-4 py-3 text-sm font-medium text-[#1F5C3F]">PIN changed successfully.</p>
                <button onClick={() => setShowChangePin(false)} className="w-full rounded-lg bg-[#1F5C3F] py-2.5 text-sm font-semibold text-white hover:bg-[#174630]">Done</button>
              </div>
            ) : (
              <form onSubmit={handleChangePin} className="space-y-4">
                <div>
                  <label className="block text-sm font-medium text-slate-700 mb-2">Current PIN</label>
                  <PinInput value={cpCurrent} onChange={setCpCurrent} />
                </div>
                <div>
                  <label className="block text-sm font-medium text-slate-700 mb-2">New PIN</label>
                  <PinInput value={cpNew} onChange={setCpNew} />
                </div>
                {cpError && <p className="text-sm text-red-600">{cpError}</p>}
                {!cpError && cpCurrent.length === 4 && cpNew.length === 4 && cpCurrent === cpNew && (
                  <p className="text-sm text-amber-600">New PIN must be different from your current PIN.</p>
                )}
                <button type="submit" disabled={cpLoading || cpCurrent.length !== 4 || cpNew.length !== 4 || cpCurrent === cpNew}
                  className="w-full rounded-lg bg-[#1F5C3F] py-2.5 text-sm font-semibold text-white hover:bg-[#174630] disabled:opacity-50">
                  {cpLoading ? "Saving…" : "Save new PIN"}
                </button>
              </form>
            )}
          </section>
        </div>
      )}

      {showHelp && <div className="fixed inset-0 z-20 flex items-center justify-center bg-slate-900/30 p-4" role="presentation" onClick={() => setShowHelp(false)}>
        <section className="max-h-[90vh] w-full max-w-md overflow-y-auto rounded-xl bg-white p-5 shadow-xl" role="dialog" aria-modal="true" aria-labelledby="help-heading" onClick={(event) => event.stopPropagation()}>
          <div className="flex items-start justify-between"><h2 id="help-heading" className="text-lg font-bold">How to use your workspace</h2><button onClick={() => setShowHelp(false)} aria-label="Close help" className="text-xl text-slate-500">×</button></div>
          <ol className="mt-3 space-y-3 text-sm text-slate-600">
            <li><strong className="text-slate-900">1. Select or Upload Your Unit:</strong> Search the catalog or upload a CDACC Curriculum/OS PDF once to create a plan.</li>
            <li><strong className="text-slate-900">2. Generate Your Learning Plan First:</strong> Your Learning Plan builds the master weekly schedule that powers all other documents.</li>
            <li><strong className="text-slate-900">3. Unlock the Rest of Your Term Documents:</strong> Once your Learning Plan is ready, generate your Session Plans, Record of Work, Training Notes, and Assessment Bundle in one click—no re-uploading needed.</li>
          </ol>
          <button onClick={() => setShowHelp(false)} className="mt-5 rounded-lg bg-green-800 px-4 py-2 text-sm font-semibold text-white">Got it</button>
        </section>
      </div>}
    </div>
  );
}
