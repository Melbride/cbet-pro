"use client";

import { useEffect, useState } from "react";
import { apiFetch } from "@/lib/api";
import DocCard from "@/components/DocCard";
import { DOCS } from "@/lib/docs";

type ProjectSummary = {
  project_id: string;
  unit_title: string;
  institution: string;
  weeks: number;
  created_at: string | null;
  docs: string[];
};

export default function MyDocuments({
  userId,
  refreshKey,
}: {
  userId: string;
  refreshKey: number;
}) {
  const [projects, setProjects] = useState<ProjectSummary[] | null>(null);
  const [error, setError] = useState("");
  const [openId, setOpenId] = useState<string | null>(null);

  useEffect(() => {
    if (!userId) return;
    setError("");
    apiFetch<{ projects: ProjectSummary[] }>(
      `/projects?user_id=${encodeURIComponent(userId)}`
    )
      .then((d) => setProjects(d.projects))
      .catch((err) =>
        setError(err instanceof Error ? err.message : "Could not load")
      );
  }, [userId, refreshKey]);

  function formatDate(iso: string | null) {
    if (!iso) return "";
    return new Date(iso).toLocaleDateString("en-KE", {
      day: "numeric",
      month: "short",
      year: "numeric",
    });
  }

  function addDoc(projectId: string, type: string) {
    setProjects((list) =>
      list
        ? list.map((x) =>
            x.project_id === projectId && !x.docs.includes(type)
              ? { ...x, docs: [...x.docs, type] }
              : x
          )
        : list
    );
  }

  function pill(p: ProjectSummary): [string, string] {
    const n = p.docs.length;
    if (n === 0) return ["No plan yet", "bg-gray-100 text-gray-600"];
    if (n === 1) return ["Plan ready", "bg-green-100 text-green-800"];
    return [`${n} documents`, "bg-green-100 text-green-800"];
  }

  return (
    <section className="mt-6 rounded-xl bg-white p-4 shadow">
      <h2 className="mb-3 font-semibold text-gray-900">My Documents</h2>

      {error && <p className="text-sm text-red-600">{error}</p>}
      {!projects && !error && (
        <p className="text-sm text-gray-500">Loading...</p>
      )}
      {projects && projects.length === 0 && (
        <p className="text-sm text-gray-500">
          No plans yet. Start one above and it will appear here.
        </p>
      )}

      <ul className="space-y-2">
        {projects?.map((p) => {
          const [label, color] = pill(p);
          const hasPlan = p.docs.includes("learning_plan");
          return (
            <li key={p.project_id} className="rounded-lg border border-gray-200">
              <button
                type="button"
                onClick={() =>
                  setOpenId(openId === p.project_id ? null : p.project_id)
                }
                className="flex w-full items-start justify-between gap-3 p-3 text-left"
              >
                <span>
                  <span className="block font-medium text-gray-900">
                    {p.unit_title}
                  </span>
                  <span className="block text-xs text-gray-500">
                    {p.institution} · {p.weeks} weeks ·{" "}
                    {formatDate(p.created_at)}
                  </span>
                </span>
                <span
                  className={`shrink-0 rounded-full px-2 py-0.5 text-xs ${color}`}
                >
                  {label}
                </span>
              </button>

              {openId === p.project_id && (
                <div className="space-y-3 border-t border-gray-200 p-3">
                  {DOCS.map((d) => (
                    <DocCard
                      key={`${d.type}-${p.project_id}-${hasPlan}`}
                      projectId={p.project_id}
                      title={d.title}
                      description={d.description}
                      path={d.path}
                      docType={d.type}
                      price={d.price}
                      hasDoc={p.docs.includes(d.type)}
                      disabled={d.needsPlan && !hasPlan}
                      disabledNote="Generate your Learning Plan first."
                      waitText={d.waitText}
                      fallbackFilename={d.filename}
                      onGenerated={() => addDoc(p.project_id, d.type)}
                    />
                  ))}
                </div>
              )}
            </li>
          );
        })}
      </ul>
    </section>
  );
}
