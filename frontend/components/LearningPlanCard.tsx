"use client";

import { useEffect, useState } from "react";
import { API_URL } from "@/lib/api";

type Status = "idle" | "working" | "ready";

export default function LearningPlanCard({
  projectId,
  hasPlan = false,
  onGenerated,
}: {
  projectId: string;
  hasPlan?: boolean;
  onGenerated?: () => void;
}) {
  const [status, setStatus] = useState<Status>(hasPlan ? "ready" : "idle");
  const [seconds, setSeconds] = useState(0);
  const [downloading, setDownloading] = useState(false);
  const [error, setError] = useState("");

  useEffect(() => {
    if (status !== "working") return;
    setSeconds(0);
    const timer = setInterval(() => setSeconds((s) => s + 1), 1000);
    return () => clearInterval(timer);
  }, [status]);

  async function readError(res: Response, fallback: string) {
    try {
      const body = await res.json();
      if (typeof body?.detail === "string") return body.detail;
    } catch {
      // no JSON body
    }
    return `${fallback} (${res.status})`;
  }

  async function generate() {
    setError("");
    setStatus("working");
    try {
      const res = await fetch(
        `${API_URL}/projects/${projectId}/learning-plan`,
        { method: "POST" }
      );
      if (!res.ok) throw new Error(await readError(res, "Generation failed"));
      setStatus("ready");
      onGenerated?.();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Generation failed");
      setStatus("idle");
    }
  }

  async function download() {
    setError("");
    setDownloading(true);
    try {
      const res = await fetch(
        `${API_URL}/projects/${projectId}/learning-plan/download`
      );
      if (!res.ok) throw new Error(await readError(res, "Download failed"));

      const disposition = res.headers.get("Content-Disposition") ?? "";
      const match = disposition.match(/filename="?([^";]+)"?/i);
      const filename = match?.[1] ?? "Learning_Plan.docx";

      const blob = await res.blob();
      const url = URL.createObjectURL(blob);
      const link = document.createElement("a");
      link.href = url;
      link.download = filename;
      document.body.appendChild(link);
      link.click();
      link.remove();
      URL.revokeObjectURL(url);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Download failed");
    } finally {
      setDownloading(false);
    }
  }

  return (
    <div className="rounded-lg border border-gray-200 p-4">
      <h3 className="font-semibold text-gray-900">Learning Plan</h3>
      <p className="mt-1 text-sm text-gray-600">
        Your week-by-week plan for this unit, ready to print.
      </p>

      {status === "idle" && (
        <button
          onClick={generate}
          className="mt-3 w-full rounded-lg bg-green-700 py-2 font-medium text-white hover:bg-green-800"
        >
          Generate Learning Plan
        </button>
      )}

      {status === "working" && (
        <div className="mt-3 rounded-lg bg-yellow-50 p-3 text-sm text-yellow-800">
          <p className="font-medium">Working... ({seconds}s)</p>
          <p className="mt-1">
            This can take 1 to 2 minutes. Please keep this page open.
          </p>
        </div>
      )}

      {status === "ready" && (
        <div className="mt-3 space-y-2">
          <p className="text-sm text-green-700">Your Learning Plan is ready.</p>
          <button
            onClick={download}
            disabled={downloading}
            className="w-full rounded-lg bg-green-700 py-2 font-medium text-white hover:bg-green-800 disabled:opacity-50"
          >
            {downloading ? "Downloading..." : "Download (.docx)"}
          </button>
        </div>
      )}

      {error && <p className="mt-3 text-sm text-red-600">{error}</p>}
    </div>
  );
}