"use client";

import { useEffect, useState } from "react";
import { useRouter } from "next/navigation";
import Link from "next/link";
import { apiFetch, apiPost } from "@/lib/api";
import { getSession, saveSession } from "@/lib/session";
import PinInput from "@/components/PinInput";

type AuthResponse = { token: string; user_id: string; phone: string; name?: string };
type Step = "phone" | "pin" | "forgot";

const INPUT_CLS = "w-full rounded-lg border border-[#D1D5DB] bg-white px-3.5 py-2.5 text-sm text-[#111827] placeholder:text-slate-400 focus:outline-none focus:border-[#1F5C3F] focus:ring-2 focus:ring-[#1F5C3F]/15 transition-all";
const BTN = "w-full rounded-lg bg-[#1F5C3F] py-2.5 text-sm font-semibold text-white hover:bg-[#174630] disabled:opacity-50";

export default function LoginPage() {
  const router = useRouter();

  const [phone, setPhone] = useState("");
  const [step, setStep] = useState<Step>("phone");
  const [isNew, setIsNew] = useState(false);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState("");

  // register fields
  const [name, setName] = useState("");
  const [pin, setPin] = useState("");
  const [pinKey, setPinKey] = useState(0);
  const [securityAnswer, setSecurityAnswer] = useState("");

  // forgot fields
  const [forgotQuestion, setForgotQuestion] = useState("");
  const [forgotAnswer, setForgotAnswer] = useState("");
  const [newPin, setNewPin] = useState("");

  useEffect(() => {
    if (getSession()) router.replace("/dashboard");
  }, [router]);

  function resetToPhone() {
    setStep("phone"); setPin(""); setError("");
    setName(""); setSecurityAnswer("");
    setForgotQuestion(""); setForgotAnswer(""); setNewPin("");
  }

  async function handlePhoneContinue(e: React.FormEvent) {
    e.preventDefault();
    setError(""); setLoading(true);
    try {
      const data = await apiPost<{ exists: boolean }>("/auth/check-phone", { phone });
      setIsNew(!data.exists);
      setStep("pin");
    } catch (err) {
      setError(err instanceof Error ? err.message : "Could not check phone");
    } finally { setLoading(false); }
  }

  async function handlePinSubmit(e: React.FormEvent) {
    e.preventDefault();
    setError(""); setLoading(true);
    try {
      let data: AuthResponse;
      if (isNew) {
        data = await apiPost<AuthResponse>("/auth/register", {
          phone, name, pin,
          security_question: "What is your favorite meal?",
          security_answer: securityAnswer,
        });
      } else {
        data = await apiPost<AuthResponse>("/auth/login", { phone, pin });
      }
      saveSession({ phone: data.phone, userId: data.user_id, token: data.token, name: data.name });
      router.push("/dashboard");
    } catch (err) {
      setError(err instanceof Error ? err.message : "Authentication failed");
      if (!isNew) { setPin(""); setPinKey((k) => k + 1); }
    } finally { setLoading(false); }
  }

  async function handleForgotStart() {
    setError(""); setLoading(true);
    try {
      const data = await apiFetch<{ security_question: string }>(
        `/auth/forgot-pin/question?phone=${encodeURIComponent(phone)}`
      );
      setForgotQuestion(data.security_question);
      setStep("forgot");
    } catch (err) {
      setError(err instanceof Error ? err.message : "Could not load recovery question");
    } finally { setLoading(false); }
  }

  async function handleForgotReset(e: React.FormEvent) {
    e.preventDefault();
    setError(""); setLoading(true);
    try {
      const data = await apiPost<AuthResponse>("/auth/forgot-pin/reset", {
        phone, security_answer: forgotAnswer, new_pin: newPin,
      });
      saveSession({ phone: data.phone, userId: data.user_id, token: data.token, name: data.name });
      router.push("/dashboard");
    } catch (err) {
      setError(err instanceof Error ? err.message : "Recovery failed");
    } finally { setLoading(false); }
  }

  return (
    <div className="min-h-screen bg-[#F7F8F6] text-slate-900 flex flex-col">

      {/* ── Header ── */}
      <header className="border-b border-[#E5E7EB] bg-white">
        <div className="mx-auto flex max-w-6xl items-center justify-between px-4 py-3 sm:px-8">
          <Link href="/" className="flex items-center gap-2.5">
            <span className="flex h-8 w-8 items-center justify-center rounded-lg bg-[#1F5C3F] text-white">
              <svg aria-hidden="true" viewBox="0 0 24 24" fill="none" stroke="currentColor"
                strokeWidth="1.8" strokeLinecap="round" strokeLinejoin="round" className="h-5 w-5">
                <path d="M8 7V4a2 2 0 0 1 2-2h7l4 4v9a2 2 0 0 1-2 2h-1" />
                <path d="M17 2v4h4" />
                <rect x="3" y="8" width="13" height="14" rx="2" />
                <path d="m6.5 15 2 2 4-4" />
              </svg>
            </span>
            <span className="text-sm font-bold">Scholar-Pro</span>
          </Link>
          <Link href="/"
            className="rounded-lg border border-[#D1D5DB] bg-white px-4 py-2 text-sm font-medium text-slate-700 hover:bg-slate-50">
            Home
          </Link>
        </div>
      </header>

      <main className="flex flex-1 justify-center px-4 pt-10 pb-12">
        <div className="w-full max-w-md">

          {/* ── Step 1: Phone ── */}
          {step === "phone" && (
            <form onSubmit={handlePhoneContinue} className="space-y-4">
              <div>
                <h1 className="text-xl font-bold text-slate-900">Sign in or create account</h1>
                <p className="mt-1 text-sm text-slate-500">Enter your Kenyan phone number to continue.</p>
              </div>
              <div>
                <label htmlFor="phone" className="block text-sm font-medium text-slate-700 mb-1">Phone number</label>
                <input id="phone" type="tel" inputMode="tel" placeholder="0712 345 678"
                  value={phone} onChange={(e) => setPhone(e.target.value)} required className={INPUT_CLS} />
              </div>
              {error && <p className="text-sm text-red-600">{error}</p>}
              <button type="submit" disabled={loading} className={BTN}>
                {loading ? "Checking…" : "Continue"}
              </button>
            </form>
          )}

          {/* ── Step 2A: New user — Create account ── */}
          {step === "pin" && isNew && (
            <form onSubmit={handlePinSubmit} className="space-y-3">
              <div>
                <h1 className="text-xl font-bold text-slate-900">Create your account</h1>
                <div className="mt-2 flex items-center justify-between rounded-lg bg-[#F7F8F6] px-3 py-2">
                  <span className="text-sm text-slate-700">{phone}</span>
                  <button type="button" onClick={resetToPhone}
                    className="text-xs font-medium text-[#1F5C3F] hover:underline">Change</button>
                </div>
              </div>

              <div className="grid grid-cols-1 gap-3 sm:grid-cols-2">
                <div>
                  <label htmlFor="name" className="block text-sm font-medium text-slate-700 mb-1">Full name</label>
                  <input id="name" type="text" placeholder="e.g. Jane Wanjiku"
                    value={name} onChange={(e) => setName(e.target.value)} required className={INPUT_CLS} />
                </div>
                <div>
                  <label className="block text-sm font-medium text-slate-700 mb-2">Create a 4-digit PIN</label>
                  <PinInput value={pin} onChange={setPin} />
                </div>
              </div>

              <div>
                <p className="mb-1 text-sm font-medium text-slate-700">Recovery question</p>
                <div className="rounded-lg bg-[#F7F8F6] px-3 py-2.5 text-sm text-slate-600">
                  What is your favorite meal?
                </div>
              </div>

              <div>
                <label htmlFor="sa" className="block text-sm font-medium text-slate-700 mb-1">Your answer</label>
                <input id="sa" type="text" placeholder="e.g. Ugali and sukuma wiki"
                  value={securityAnswer} onChange={(e) => setSecurityAnswer(e.target.value)}
                  required className={INPUT_CLS} />
                <p className="mt-1 text-xs text-slate-400">Not case-sensitive. Used to recover your PIN if forgotten.</p>
              </div>

              {error && <p className="text-sm text-red-600">{error}</p>}

              <button type="submit"
                disabled={loading || pin.length !== 4 || name.trim().length < 2 || securityAnswer.trim().length === 0}
                className={BTN}>
                {loading ? "Creating account…" : "Create Account & Continue"}
              </button>
            </form>
          )}

          {/* ── Step 2B: Returning user — Sign in ── */}
          {step === "pin" && !isNew && (
            <form onSubmit={handlePinSubmit} className="space-y-4">
              <div>
                <h1 className="text-xl font-bold text-slate-900">Welcome back</h1>
                <div className="mt-2 flex items-center justify-between rounded-lg bg-[#F7F8F6] px-3 py-2">
                  <span className="text-sm text-slate-700">{phone}</span>
                  <button type="button" onClick={resetToPhone}
                    className="text-xs font-medium text-[#1F5C3F] hover:underline">Change</button>
                </div>
              </div>

              <div>
                <label className="block text-sm font-medium text-slate-700 mb-2">Your 4-digit PIN</label>
                <PinInput key={pinKey} value={pin} onChange={setPin} />
              </div>

              {error && <p className="text-sm text-red-600">{error}</p>}

              <button type="submit" disabled={loading || pin.length !== 4} className={BTN}>
                {loading ? "Signing in…" : "Sign in"}
              </button>

              <button type="button" onClick={handleForgotStart} disabled={loading}
                className="w-full text-center text-xs text-slate-500 hover:text-[#1F5C3F] disabled:opacity-50">
                Forgot PIN?
              </button>
            </form>
          )}

          {/* ── Forgot PIN ── */}
          {step === "forgot" && (
            <form onSubmit={handleForgotReset} className="space-y-4">
              <div>
                <h1 className="text-xl font-bold text-slate-900">Reset your PIN</h1>
                <p className="mt-1 text-sm text-slate-500">Answer your recovery question to set a new PIN.</p>
              </div>

              <div>
                <p className="mb-1 text-sm font-medium text-slate-700">Security question</p>
                <div className="rounded-lg border border-[#E5E7EB] bg-white px-3.5 py-2.5 text-sm font-medium text-[#111827]">
                  {forgotQuestion}
                </div>
              </div>

              <div>
                <label htmlFor="fa" className="block text-sm font-medium text-slate-700 mb-1">Your answer</label>
                <input id="fa" type="text" placeholder="Type your answer"
                  value={forgotAnswer} onChange={(e) => setForgotAnswer(e.target.value)}
                  required className={INPUT_CLS} />
              </div>

              <div>
                <label className="block text-sm font-medium text-slate-700 mb-2">New 4-digit PIN</label>
                <PinInput value={newPin} onChange={setNewPin} />
              </div>

              {error && <p className="text-sm text-red-600">{error}</p>}

              <button type="submit"
                disabled={loading || newPin.length !== 4 || forgotAnswer.trim().length === 0}
                className={BTN}>
                {loading ? "Resetting…" : "Reset PIN & Sign in"}
              </button>
            </form>
          )}

        </div>
      </main>
    </div>
  );
}
