"use client";

import { useState } from "react";
import { apiFetch } from "@/lib/api";
import type { Unit } from "@/components/UnitPicker";

type UploadedUnit = {
  unit_code: string;
  unit_title: string;
};

type UploadResult = {
  units_found: number;
  added: UploadedUnit[];
  already_there: UploadedUnit[];
  warnings: string[];
};

export default function UnitUpload({ onSelectUnit, onBack }: { onSelectUnit: (unit: Unit) => void; onBack: () => void }) {
  const [file, setFile] = useState<File | null>(null);
  const [level, setLevel] = useState("4");
  const [cycle, setCycle] = useState("1");
  const [loading, setLoading] = useState(false);
  const [units, setUnits] = useState<UploadedUnit[]>([]);
  const [unitsFound, setUnitsFound] = useState<number | null>(null);
  const [warnings, setWarnings] = useState<string[]>([]);
  const [error, setError] = useState("");

  async function handleSubmit(e: React.FormEvent) {
    e.preventDefault();
    if (!file) return;
    setError("");
    setUnits([]);
    setUnitsFound(null);
    setWarnings([]);
    setLoading(true);
    try {
      const form = new FormData();
      form.append("file", file);
      form.append("level", level);
      form.append("cycle", cycle);
      const data = await apiFetch<UploadResult>("/units/upload", {
        method: "POST",
        body: form,
      });
      console.log("Upload response:", data);
      const uniqueUnits = new Map<string, UploadedUnit>();
      [...(data.added ?? []), ...(data.already_there ?? [])].forEach((unit) => {
        uniqueUnits.set(unit.unit_code, unit);
      });
      setUnits([...uniqueUnits.values()]);
      setUnitsFound(data.units_found ?? 0);
      setWarnings(data.warnings ?? []);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Upload failed");
    } finally {
      setLoading(false);
    }
  }

  return (
    <form
      onSubmit={handleSubmit}
      className="mt-3 space-y-3 rounded-lg border border-gray-200 bg-gray-50 p-4"
    >
      <div className="flex items-center justify-between gap-3">
        <h3 className="text-sm font-semibold text-gray-900">Upload a unit PDF</h3>
        <button type="button" onClick={onBack} className="rounded-lg border border-[#D1D5DB] bg-white px-3.5 py-1.5 text-sm font-medium text-[#374151] hover:bg-[#F9FAFB]">
          Back to search
        </button>
      </div>
      <p className="text-sm text-gray-700">
        Upload a CDACC Curriculum or Occupational Standards PDF. Detected units will appear here for you to select.
      </p>
      <label className="block cursor-pointer rounded-lg border-2 border-dashed border-[#D1D5DB] p-4 text-center transition hover:border-[#1F5C3F]">
        <span className="block text-sm font-medium text-gray-800">{file ? file.name : "Choose a PDF curriculum"}</span>
        <span className="mt-1 block text-xs text-gray-500">{file ? `${(file.size / (1024 * 1024)).toFixed(1)} MB · Click to change file` : "PDF file · Click to browse"}</span>
        <input
          type="file"
          accept="application/pdf,.pdf"
          onChange={(e) => {
            setFile(e.target.files?.[0] ?? null);
            setUnits([]);
            setUnitsFound(null);
            setWarnings([]);
            setError("");
          }}
          className="sr-only"
        />
      </label>
      <div className="flex gap-3">
        <select
          value={level}
          onChange={(e) => setLevel(e.target.value)}
          className="flex-1 rounded-lg border border-gray-300 px-2 py-2 text-gray-900"
        >
          {["3", "4", "5", "6"].map((l) => (
            <option key={l} value={l}>Level {l}</option>
          ))}
        </select>
        <select
          value={cycle}
          onChange={(e) => setCycle(e.target.value)}
          className="flex-1 rounded-lg border border-gray-300 px-2 py-2 text-gray-900"
        >
          {["1", "2", "3"].map((c) => (
            <option key={c} value={c}>Cycle {c}</option>
          ))}
        </select>
      </div>
      {error && <p className="text-sm text-red-600">{error}</p>}
      {unitsFound === 0 && <p className="rounded-lg bg-amber-50 p-3 text-sm text-amber-900">No units were detected in this PDF. Please check that it is a text-based CDACC PDF.</p>}
      {units.length > 0 && (
        <div className="space-y-2" aria-live="polite">
          <p className="text-sm font-semibold text-gray-800">Select a detected unit to continue:</p>
          {units.map((unit) => (
            <button
              key={unit.unit_code}
              type="button"
              onClick={() => onSelectUnit({
                id: `${unit.unit_code}-${level}-${cycle}`,
                unit_code: unit.unit_code,
                unit_title: unit.unit_title,
                level,
                cycle,
              })}
              className="w-full rounded-lg border border-[#D1D5DB] bg-white px-3 py-2 text-left hover:border-[#1F5C3F] hover:bg-[#EBF5EF]"
            >
              <span className="block text-sm font-semibold text-gray-900">{unit.unit_title}</span>
              <span className="block text-xs text-gray-500">{unit.unit_code} · Level {level} · Cycle {cycle}</span>
            </button>
          ))}
        </div>
      )}
      {unitsFound !== null && unitsFound > 0 && units.length === 0 && <p className="text-sm text-slate-600">The PDF was scanned, but no selectable units were returned.</p>}
      {warnings.length > 0 && <ul className="list-disc space-y-1 pl-5 text-xs text-amber-800">{warnings.map((warning, index) => <li key={`${index}-${warning}`}>{warning}</li>)}</ul>}
      <div className="flex flex-col gap-3 pt-2 sm:flex-row sm:items-center sm:justify-between">
        <p className="text-xs font-medium text-slate-600">{file ? "PDF selected and ready to upload." : "Select a CDACC Curriculum or OS PDF first."}</p>
        <button
          type="submit"
          disabled={!file || loading}
          className="self-start rounded-lg bg-[#1F5C3F] px-5 py-2.5 text-sm font-medium text-white hover:bg-[#174630] disabled:cursor-not-allowed disabled:bg-[#F3F4F6] disabled:text-[#6B7280] sm:self-auto"
        >
          {loading ? "Uploading..." : "Upload PDF"}
        </button>
      </div>
    </form>
  );
}
