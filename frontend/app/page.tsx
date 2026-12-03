"use client";

import { useEffect, useState, useRef } from "react";
import { useRouter } from "next/navigation";
import Link from "next/link";
import { getSession } from "@/lib/session";
import { apiFetch } from "@/lib/api";

const PRICING = [
  { doc: "Learning Plan",     price: "KES 50" },
  { doc: "Session Plans",     price: "KES 8"  },
  { doc: "Record of Work",    price: "KES 20" },
  { doc: "Training Notes",    price: "KES 40" },
  { doc: "Assessment Bundle", price: "KES 18" },
];

type Unit = { id: string; unit_code: string; unit_title: string; level?: string; cycle?: string };

function LogoMark() {
  return (
    <span className="flex h-8 w-8 items-center justify-center rounded-lg bg-[#1F5C3F] text-white">
      <svg aria-hidden="true" viewBox="0 0 24 24" fill="none" stroke="currentColor"
        strokeWidth="1.8" strokeLinecap="round" strokeLinejoin="round" className="h-5 w-5">
        <path d="M8 7V4a2 2 0 0 1 2-2h7l4 4v9a2 2 0 0 1-2 2h-1" />
        <path d="M17 2v4h4" />
        <rect x="3" y="8" width="13" height="14" rx="2" />
        <path d="m6.5 15 2 2 4-4" />
      </svg>
    </span>
  );
}

function formatTitle(t: string) {
  if (t !== t.toLocaleUpperCase() || !/[A-Z]/.test(t)) return t;
  return t.toLocaleLowerCase().replace(/\b[a-z]/g, (l) => l.toLocaleUpperCase());
}

export default function LandingPage() {
  const router = useRouter();
  const [query, setQuery] = useState("");
  const [units, setUnits] = useState<Unit[]>([]);
  const [searching, setSearching] = useState(false);
  const debounce = useRef<ReturnType<typeof setTimeout> | null>(null);

  useEffect(() => {
    if (getSession()) router.replace("/dashboard");
  }, [router]);

  // Load sample units on mount
  useEffect(() => {
    apiFetch<{ results: Unit[] }>("/units/search?q=ma")
      .then((d) => setUnits(d.results.slice(0, 4)))
      .catch(() => {});
  }, []);

  function handleSearch(value: string) {
    setQuery(value);
    if (debounce.current) clearTimeout(debounce.current);
    if (value.trim().length < 2) {
      apiFetch<{ results: Unit[] }>("/units/search?q=ma")
        .then((d) => setUnits(d.results.slice(0, 4)))
        .catch(() => {});
      return;
    }
    debounce.current = setTimeout(() => {
      setSearching(true);
      apiFetch<{ results: Unit[] }>(`/units/search?q=${encodeURIComponent(value.trim())}`)
        .then((d) => setUnits(d.results.slice(0, 4)))
        .catch(() => {})
        .finally(() => setSearching(false));
    }, 300);
  }

  return (
    <div className="min-h-screen bg-[#F7F8F6] text-slate-900 flex flex-col">

      {/* ── Header ── */}
      <header className="border-b border-[#E5E7EB] bg-white">
        <div className="mx-auto flex max-w-6xl items-center justify-between px-4 py-3 sm:px-8">
          <div className="flex items-center gap-2.5">
            <LogoMark />
            <span className="text-sm font-bold">Scholar-Pro</span>
          </div>
          <Link href="/login"
            className="rounded-lg border border-[#D1D5DB] bg-white px-4 py-2 text-sm font-medium text-slate-700 hover:bg-slate-50">
            Sign in
          </Link>
        </div>
      </header>

      {/* ── 2-column body ── */}
      <main className="mx-auto w-full max-w-6xl flex-1 px-4 pt-3 pb-4 sm:px-8">
        <div className="grid grid-cols-1 items-start gap-6 lg:grid-cols-12">

          {/* ── Left: value + pricing ── */}
          <div className="lg:col-span-7">
            <h1 className="text-4xl font-extrabold leading-tight tracking-tight text-slate-900">
              CDACC &amp; KSTVET teaching documents, ready in minutes.
            </h1>

            <p className="mt-3 max-w-xl text-sm text-slate-600">
              Prepare your entire term&apos;s paperwork from a single unit selection. Pick from our
              pre-loaded Cycle 3 and Cycle 4 catalog or upload any CDACC PDF once and download
              editable Word <span className="font-medium text-slate-800">(.docx)</span> files ready
              for inspection.
            </p>

            <Link href="/login"
              className="mt-4 inline-block rounded-xl bg-[#1F5C3F] px-5 py-2.5 text-sm font-semibold text-white shadow-sm hover:bg-[#174630]">
              Start a plan
            </Link>

            {/* Pricing grid */}
            <div className="mt-4">
              <p className="mb-2 text-xs font-semibold uppercase tracking-wide text-slate-400">
                M-Pesa pricing · pay per document
              </p>
              <div className="grid grid-cols-3 gap-2 sm:grid-cols-5">
                {PRICING.map((item) => (
                  <div key={item.doc}
                    className="rounded-lg border border-[#E5E7EB] bg-white p-3 text-center">
                    <p className="text-[11px] leading-tight text-slate-500">{item.doc}</p>
                    <p className="mt-1 text-sm font-bold text-[#1F5C3F] whitespace-nowrap">{item.price}</p>
                  </div>
                ))}
              </div>
            </div>
          </div>

          {/* ── Right: live search card ── */}
          <div className="lg:col-span-5">
            <div className="rounded-2xl border border-[#E5E7EB] bg-white p-4 shadow-sm">
              <p className="mb-0.5 text-sm font-bold text-slate-900">Search 1,160+ CDACC Units</p>
              <p className="mb-3 text-xs text-slate-500">
                Type a subject or unit code to preview our catalog.
              </p>

              {/* Search input */}
              <div className="relative mb-3">
                <svg className="pointer-events-none absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-slate-400"
                  viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2">
                  <circle cx="11" cy="11" r="8" /><path d="m21 21-4.35-4.35" />
                </svg>
                <input
                  type="search"
                  placeholder="e.g. Electrical, Software, Hospitality…"
                  value={query}
                  onChange={(e) => handleSearch(e.target.value)}
                  className="w-full rounded-lg border border-[#D1D5DB] py-2.5 pl-9 pr-3 text-sm text-slate-900 placeholder:text-slate-400 focus:outline-none focus:ring-2 focus:ring-[#1F5C3F]"
                />
              </div>

              {/* Results */}
              <ul className="space-y-1.5">
                {searching && (
                  <li className="py-4 text-center text-xs text-slate-400">Searching…</li>
                )}
                {!searching && units.length === 0 && (
                  <li className="py-4 text-center text-xs text-slate-400">No units found — try a different term.</li>
                )}
                {!searching && units.map((u) => (
                  <li key={u.id}>
                    <button
                      onClick={() => { localStorage.setItem("cbet_pending_unit", JSON.stringify(u)); router.push("/login"); }}
                      className="flex w-full items-start justify-between gap-3 rounded-lg border border-[#F3F4F6] bg-[#F7F8F6] px-3 py-2.5 hover:border-[#1F5C3F] hover:bg-[#EBF5EF] transition-colors">
                      <div className="min-w-0 text-left">
                        <p className="truncate text-sm font-medium text-slate-900">{formatTitle(u.unit_title)}</p>
                        <p className="mt-0.5 text-xs text-slate-500">
                          {u.unit_code}{u.level ? ` · ${u.level}` : ""}{u.cycle ? ` · ${u.cycle}` : ""}
                        </p>
                      </div>
                      <span className="shrink-0 px-3 py-1 rounded-md text-xs font-medium bg-[#EBF5EF] text-[#1F5C3F] hover:bg-[#1F5C3F] hover:text-white transition-colors">Start</span>
                    </button>
                  </li>
                ))}
              </ul>

              {units.length > 0 && !searching && (
                <p className="mt-2 text-center text-xs text-slate-400">
                  Showing {units.length} result{units.length !== 1 ? "s" : ""} · sign in to see all
                </p>
              )}
            </div>
          </div>

        </div>
      </main>

      {/* ── Footer ── */}
      <footer className="border-t border-[#E5E7EB] py-5 text-center text-xs text-slate-400">
        © 2026 Scholar-Pro · Built for Kenyan TVET trainers
      </footer>

    </div>
  );
}
