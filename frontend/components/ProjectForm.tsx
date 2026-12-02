"use client";

import { useState } from "react";
import { apiPost } from "@/lib/api";
import type { Unit } from "@/components/UnitPicker";

export type Project = {
  project_id: string;
  unit_code: string;
  unit_title: string;
  institution?: string;
  weeks: number;
  lessons_per_week: number;
};

const digitsOnly = (s: string) => s.replace(/\D/g, "");

export default function ProjectForm({
  unit,
  userId,
  defaultName,
  onCreated,
}: {
  unit: Unit;
  userId: string;
  defaultName?: string;
  onCreated: (p: Project) => void;
}) {
  const [institution, setInstitution] = useState("");
  const [trainerName, setTrainerName] = useState(defaultName ?? "");
  const [weeks, setWeeks] = useState(4);
  const [lessons, setLessons] = useState(2);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState("");

  async function handleSubmit(e: React.FormEvent) {
    e.preventDefault();
    setError("");
    setLoading(true);
    try {
      const project = await apiPost<Project>("/projects", {
        user_id: userId,
        unit_code: unit.unit_code,
        institution: institution.trim(),
        trainer_name: trainerName.trim(),
        level: digitsOnly(unit.level),
        cycle: digitsOnly(unit.cycle),
        weeks,
        lessons_per_week: lessons,
      });
      onCreated({ ...project, institution: institution.trim() });
    } catch (err) {
      setError(err instanceof Error ? err.message : "Could not start your plan");
    } finally {
      setLoading(false);
    }
  }

  const input =
    "w-full rounded-lg border border-[#D1D5DB] bg-white px-3 py-2 text-gray-900 focus:outline-none focus:ring-2 focus:ring-[#1F5C3F]";

  return (
    <form onSubmit={handleSubmit} className="space-y-3">
      <div>
        <label className="mb-1 block text-sm text-gray-700">Institution</label>
        <input
          className={input}
          value={institution}
          onChange={(e) => setInstitution(e.target.value)}
          placeholder="e.g. Nairobi Technical Training Institute"
          required
        />
      </div>
      <div>
        <label className="mb-1 block text-sm text-gray-700">Trainer name</label>
        <input
          className={input}
          value={trainerName}
          onChange={(e) => setTrainerName(e.target.value)}
          required
        />
      </div>
      <div className="flex gap-3">
        <div className="flex-1">
          <label className="mb-1 block text-sm text-gray-700">Weeks</label>
          <input
            type="number"
            min={1}
            max={52}
            className={input}
            value={weeks}
            onChange={(e) => setWeeks(Number(e.target.value))}
            required
          />
        </div>
        <div className="flex-1">
          <label className="mb-1 block text-sm text-gray-700">
            Lessons / week
          </label>
          <input
            type="number"
            min={1}
            max={20}
            className={input}
            value={lessons}
            onChange={(e) => setLessons(Number(e.target.value))}
            required
          />
        </div>
      </div>
      {error && <p className="text-sm text-red-600">{error}</p>}
      <button
        type="submit"
        disabled={loading}
        className="w-full rounded-lg bg-[#1F5C3F] py-2 font-medium text-white hover:bg-[#174630] disabled:opacity-50"
      >
        {loading ? "Creating..." : "Start my plan"}
      </button>
    </form>
  );
}
