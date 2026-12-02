"use client";

import { useEffect, useRef, useState } from "react";
import { API_URL, apiFetch } from "@/lib/api";

type Status = "idle" | "working" | "ready";

function MpesaModal({
  title,
  price,
  projectId,
  docType,
  docPath,
  fallbackFilename,
  defaultPhone,
  onClose,
  onPaid,
}: {
  title: string;
  price: number;
  projectId: string;
  docType: string;
  docPath: string;
  fallbackFilename: string;
  defaultPhone: string;
  onClose: () => void;
  onPaid: () => void;
}) {
  const [phone, setPhone] = useState(defaultPhone);
  const [step, setStep] = useState<"form" | "polling" | "paid">("form");
  const [displayText, setDisplayText] = useState("");
  const [error, setError] = useState("");
  const [reference, setReference] = useState("");
  const pollRef = useRef<ReturnType<typeof setInterval> | null>(null);
  const doneRef = useRef(false);

  function stopPolling() {
    if (pollRef.current) clearInterval(pollRef.current);
  }

  useEffect(() => () => stopPolling(), []);

  async function triggerDownload() {
    try {
      const res = await fetch(`${API_URL}/projects/${projectId}/${docPath}/download`, {
        headers: { Authorization: `Bearer ${JSON.parse(localStorage.getItem("cbet_session") ?? "{}").token ?? ""}` },
      });
      if (!res.ok) return;
      const disposition = res.headers.get("Content-Disposition") ?? "";
      const match = disposition.match(/filename="?([^";]+)"?/i);
      const filename = match?.[1] ?? fallbackFilename;
      const blob = await res.blob();
      const url = URL.createObjectURL(blob);
      const link = document.createElement("a");
      link.href = url;
      link.download = filename;
      document.body.appendChild(link);
      link.click();
      link.remove();
      URL.revokeObjectURL(url);
    } catch { /* silent */ }
  }

  async function initiate() {
    setError("");
    try {
      const data = await apiFetch<{
        already_paid?: boolean;
        reference?: string;
        display_text?: string;
      }>("/payments/initiate", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ project_id: projectId, doc_type: docType, phone }),
      });

      if (data.already_paid) {
        onPaid();
        await triggerDownload();
        onClose();
        return;
      }

      setReference(data.reference!);
      setDisplayText(data.display_text || "Complete the M-Pesa prompt on your phone…");
      setStep("polling");

      if (pollRef.current) clearInterval(pollRef.current);
      doneRef.current = false;

      const timer = setInterval(async () => {
        if (doneRef.current) return;
        try {
          const status = await apiFetch<{ status: string }>(`/payments/status/${data.reference}`);
          if (status.status === "paid" && !doneRef.current) {
            doneRef.current = true;
            clearInterval(timer);
            setStep("paid");
            onPaid();
            await triggerDownload();
            setTimeout(onClose, 1500);
          }
        } catch { /* keep polling */ }
      }, 3000);
      pollRef.current = timer;
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to initiate payment");
    }
  }

  return (
    <div
      className="fixed inset-0 z-50 flex items-center justify-center bg-black/40 p-4"
      role="presentation"
      onClick={onClose}
    >
      <section
        className="w-full max-w-sm rounded-xl bg-white p-6 shadow-xl"
        role="dialog"
        aria-modal="true"
        aria-labelledby="mpesa-modal-heading"
        onClick={(e) => e.stopPropagation()}
      >
        <div className="mb-4 flex items-start justify-between">
          <div>
            <h2 id="mpesa-modal-heading" className="text-lg font-bold">Pay via M-Pesa</h2>
            <p className="mt-0.5 text-sm text-slate-500">{title}</p>
          </div>
          <button onClick={onClose} aria-label="Close" className="rounded px-2 py-1 text-xl text-slate-500 hover:bg-slate-100">×</button>
        </div>

        {step === "form" && (
          <div className="space-y-4">
            <div>
              <label className="block text-sm font-medium text-slate-700 mb-1">M-Pesa phone number</label>
              <input
                type="tel"
                value={phone}
                onChange={(e) => setPhone(e.target.value)}
                placeholder="e.g. 0712345678"
                className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm focus:outline-none focus:ring-2 focus:ring-[#1F5C3F]"
              />
            </div>
            {error && <p className="text-sm text-red-600">{error}</p>}
            <button
              onClick={initiate}
              className="w-full rounded-lg bg-[#1F5C3F] py-2.5 text-sm font-semibold text-white hover:bg-[#174630]"
            >
              Pay KES {price} via M-Pesa
            </button>
          </div>
        )}

        {step === "polling" && (
          <div className="space-y-4 text-center">
            <div className="flex justify-center">
              <span className="inline-block h-8 w-8 animate-spin rounded-full border-4 border-[#1F5C3F] border-t-transparent" />
            </div>
            <p className="text-sm font-medium text-slate-800">{displayText}</p>
            <p className="text-xs text-slate-500">Checking payment status every 3 seconds…</p>
          </div>
        )}

        {step === "paid" && (
          <div className="space-y-3 text-center">
            <span className="flex h-12 w-12 mx-auto items-center justify-center rounded-full bg-[#EBF5EF] text-2xl">✓</span>
            <p className="text-sm font-semibold text-[#1F5C3F]">Payment confirmed! Downloading…</p>
          </div>
        )}
      </section>
    </div>
  );
}

export default function DocCard({
  projectId,
  title,
  description,
  path,
  docType,
  price,
  hasDoc = false,
  isPaid = false,
  disabled = false,
  disabledNote = "",
  waitText = "This can take 1 to 2 minutes. Please keep this page open.",
  fallbackFilename = "Document.docx",
  layout = "card",
  userPhone = "",
  onGenerated,
  onPaid,
}: {
  projectId: string;
  title: string;
  description: string;
  path: string;
  docType: string;
  price: number;
  hasDoc?: boolean;
  isPaid?: boolean;
  disabled?: boolean;
  disabledNote?: string;
  waitText?: string;
  fallbackFilename?: string;
  layout?: "card" | "row";
  userPhone?: string;
  onGenerated?: () => void;
  onPaid?: () => void;
}) {
  const [status, setStatus] = useState<Status>(hasDoc ? "ready" : "idle");
  const [seconds, setSeconds] = useState(0);
  const [downloading, setDownloading] = useState(false);
  const [error, setError] = useState("");
  const [showPayModal, setShowPayModal] = useState(false);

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
    } catch { /* no JSON body */ }
    return `${fallback} (${res.status})`;
  }

  async function generate() {
    setError("");
    setStatus("working");
    try {
      const res = await fetch(`${API_URL}/projects/${projectId}/${path}`, {
        method: "POST",
      });
      if (!res.ok) throw new Error(await readError(res, "Generation failed"));
      setStatus("ready");
      onGenerated?.();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Generation failed");
      setStatus(hasDoc ? "ready" : "idle");
    }
  }

  async function download() {
    setError("");
    setDownloading(true);
    try {
      const res = await fetch(`${API_URL}/projects/${projectId}/${path}/download`, {
        headers: { Authorization: `Bearer ${JSON.parse(localStorage.getItem("cbet_session") ?? "{}").token ?? ""}` },
      });
      if (!res.ok) throw new Error(await readError(res, "Download failed"));
      const disposition = res.headers.get("Content-Disposition") ?? "";
      const match = disposition.match(/filename="?([^";]+)"?/i);
      const filename = match?.[1] ?? fallbackFilename;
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

  const greyed = disabled && status === "idle";

  const actionClass =
    layout === "row"
      ? "rounded-lg border border-slate-300 px-3 py-1.5 text-xs font-semibold text-slate-800 hover:bg-slate-50"
      : "w-full rounded-lg bg-[#1F5C3F] py-2.5 font-semibold text-white hover:bg-[#174630] disabled:opacity-50";
  const controlsClass =
    layout === "row"
      ? "flex items-center gap-3 shrink-0 flex-wrap justify-end sm:flex-nowrap"
      : "mt-3 flex w-full shrink-0 flex-col items-stretch gap-3";

  return (
    <>
      <div
        className={`${layout === "row" ? "-mx-3 flex flex-col gap-3 rounded-lg px-3 py-3.5 transition-colors hover:bg-[#F9FAFB] sm:flex-row sm:items-center sm:justify-between sm:gap-4" : "rounded-xl border border-slate-200 bg-white p-4 shadow-sm"} ${greyed && layout !== "row" ? "bg-slate-50" : ""}`}
      >
        <div className="flex min-w-0 flex-1 items-center gap-3">
          <span
            className={`flex h-9 w-9 shrink-0 items-center justify-center rounded-lg ${status === "ready" ? "bg-green-50 text-green-800" : disabled ? "bg-slate-100 text-slate-500" : status === "working" ? "bg-amber-50 text-amber-800" : "bg-slate-100 text-slate-600"}`}
            aria-hidden="true"
          >
            ▤
          </span>
          <div className="min-w-0 flex-1 pr-4">
            <h3 className="font-semibold text-slate-900">{title}</h3>
            <p className="text-xs leading-4 text-slate-500">{description}</p>
            {layout === "card" && disabled && disabledNote && status === "idle" && (
              <p className="mt-0.5 text-[11px] text-slate-500">{disabledNote}</p>
            )}
            {error && <p className="mt-1 text-xs text-red-600">{error}</p>}
          </div>
        </div>

        <div className={controlsClass}>
          <span
            className={`inline-flex items-center gap-1.5 rounded-full px-2.5 py-1 text-xs font-medium ${status === "ready" ? "bg-[#EBF5EF] text-[#1F5C3F]" : status === "working" ? "bg-[#FEF3C7] text-[#B45309]" : "bg-[#F3F4F6] text-[#6B7280]"}`}
          >
            <span
              className={`h-1.5 w-1.5 rounded-full ${status === "ready" ? "bg-[#1F5C3F]" : status === "working" ? "bg-[#B45309]" : "bg-[#9CA3AF]"}`}
            />
            {status === "ready"
              ? "Ready"
              : status === "working"
              ? `Generating · ${Math.floor(seconds / 60)}m ${seconds % 60}s`
              : "Not generated"}
          </span>

          {status === "idle" && (
            <button
              onClick={generate}
              disabled={disabled}
              className={`${actionClass} ${layout === "row" ? "bg-[#1F5C3F] text-white enabled:hover:bg-[#174630] disabled:bg-[#E5E7EB] disabled:text-[#374151] disabled:hover:bg-[#D1D5DB] focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-[#1F5C3F] focus-visible:ring-offset-2" : ""}`}
            >
              Generate
            </button>
          )}

          {status === "working" && (
            <span className="rounded-md bg-amber-50 px-3 py-1.5 text-xs text-amber-800">
              Please keep this page open
            </span>
          )}

          {status === "ready" && (
            <>
              <button
                onClick={() => {
                  if (window.confirm(`Generate a new ${title}? The current one will be replaced.`)) generate();
                }}
                className={layout === "row" ? "px-2 py-1.5 text-xs text-slate-500 hover:text-slate-900" : "w-full text-sm text-gray-600 underline"}
              >
                Regenerate
              </button>

              {isPaid ? (
                <button
                  onClick={download}
                  disabled={downloading}
                  className={`${actionClass} ${layout === "row" ? "inline-flex items-center gap-1.5 bg-white disabled:opacity-50" : ""}`}
                >
                  {downloading ? "Downloading…" : "Download"}
                </button>
              ) : (
                <button
                  onClick={() => setShowPayModal(true)}
                  className={`${actionClass} ${layout === "row" ? "inline-flex items-center gap-1.5 bg-white" : ""}`}
                >
                  Download · KES {price}
                </button>
              )}
            </>
          )}
        </div>

        {status === "working" && layout === "card" && (
          <p className="mt-1 text-sm text-slate-600">{waitText}</p>
        )}
      </div>

      {showPayModal && (
        <MpesaModal
          title={title}
          price={price}
          projectId={projectId}
          docType={docType}
          docPath={path}
          fallbackFilename={fallbackFilename}
          defaultPhone={userPhone}
          onClose={() => setShowPayModal(false)}
          onPaid={() => onPaid?.()}
        />
      )}
    </>
  );
}
