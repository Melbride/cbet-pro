"use client";

import { useEffect, useState } from "react";
import { apiFetch } from "@/lib/api";
import UnitUpload from "@/components/UnitUpload";

export type Unit = {
  id: string;
  unit_code: string;
  unit_title: string;
  level: string;
  cycle: string;
};

export default function UnitPicker({
  onSelect,
  mode = "picker",
}: {
  onSelect: (unit: Unit) => void;
  mode?: "picker" | "catalog";
}) {
  const [query, setQuery] = useState("");
  const [results, setResults] = useState<Unit[]>([]);
  const [searched, setSearched] = useState(false);
  const [searching, setSearching] = useState(false);
  const [error, setError] = useState("");
  const [showUpload, setShowUpload] = useState(false);

  useEffect(() => {
    if (query.trim().length < 2) {
      setResults([]);
      setSearched(false);
      return;
    }
    const timer = setTimeout(async () => {
      setSearching(true);
      setError("");
      try {
        const data = await apiFetch<{ results: Unit[] }>(
          `/units/search?q=${encodeURIComponent(query.trim())}`
        );
        setResults(data.results);
        setSearched(true);
      } catch (err) {
        setError(err instanceof Error ? err.message : "Search failed");
      } finally {
        setSearching(false);
      }
    }, 400);
    return () => clearTimeout(timer);
  }, [query]);

  return (
    <div>
      {showUpload ? (
        <UnitUpload onSelectUnit={onSelect} onBack={() => setShowUpload(false)} />
      ) : (
        <>
          <input
            type="text"
            placeholder="Search by unit title or code..."
            value={query}
            onChange={(e) => setQuery(e.target.value)}
            className="w-full rounded-lg border border-[#D1D5DB] bg-white px-3 py-2 text-gray-900 focus:outline-none focus:ring-2 focus:ring-[#1F5C3F]"
          />
          <div className="flex items-center justify-between pt-2">
            <p className="text-sm text-slate-500">Can't find your unit?</p>
            <button
              type="button"
              onClick={() => setShowUpload(true)}
              className="rounded-lg border border-[#D1D5DB] bg-white px-3.5 py-1.5 text-sm font-medium text-[#374151] transition hover:bg-[#F9FAFB]"
            >
              Upload a unit PDF
            </button>
          </div>

          {searching && <p className="mt-2 text-sm text-gray-500">Searching...</p>}
          {error && <p className="mt-2 text-sm text-red-600">{error}</p>}

          {results.length > 0 && (
            <ul className="mt-2 divide-y divide-[#E5E7EB] rounded-lg border border-[#E5E7EB] bg-white">
              {results.map((u) => (
                <li key={u.id}>
                  {mode === "catalog" ? (
                    <div className="flex items-center justify-between gap-3 px-3 py-3">
                      <div className="min-w-0">
                        <p className="truncate font-medium text-gray-900">{u.unit_title}</p>
                        <p className="mt-0.5 text-xs text-gray-500">{u.unit_code} · Level {u.level} · Cycle {u.cycle}</p>
                      </div>
                      <button type="button" onClick={() => onSelect(u)} className="shrink-0 rounded-lg bg-[#1F5C3F] px-3 py-2 text-sm font-semibold text-white hover:bg-[#174630]">
                        Start plan
                      </button>
                    </div>
                  ) : (
                    <button
                      type="button"
                      onClick={() => onSelect(u)}
                      className="w-full px-3 py-2 text-left hover:bg-[#EBF5EF]"
                    >
                      <span className="block font-medium text-gray-900">{u.unit_title}</span>
                      <span className="block text-xs text-gray-500">{u.unit_code} · {u.level} · {u.cycle}</span>
                    </button>
                  )}
                </li>
              ))}
            </ul>
          )}

          {searched && results.length === 0 && !searching && (
            <p className="mt-2 text-sm text-gray-500">No units found.</p>
          )}

        </>
      )}
    </div>
  );
}
