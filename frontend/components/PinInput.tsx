"use client";

import { useRef } from "react";

const BOX = "w-12 h-12 text-center text-lg font-semibold bg-white border border-[#D1D5DB] rounded-lg focus:outline-none focus:border-[#1F5C3F] focus:ring-2 focus:ring-[#1F5C3F]/15 transition-all";

interface Props {
  value: string;
  onChange: (v: string) => void;
  id?: string;
}

export default function PinInput({ value, onChange, id }: Props) {
  const refs = [
    useRef<HTMLInputElement>(null),
    useRef<HTMLInputElement>(null),
    useRef<HTMLInputElement>(null),
    useRef<HTMLInputElement>(null),
  ];

  function focus(i: number) {
    refs[i]?.current?.focus();
  }

  function handleChange(i: number, raw: string) {
    const digit = raw.replace(/\D/g, "").slice(-1);
    const arr = (value + "    ").slice(0, 4).split("");
    arr[i] = digit;
    const next = arr.join("").replace(/ /g, "");
    onChange(next);
    if (digit && i < 3) focus(i + 1);
  }

  function handleKeyDown(i: number, e: React.KeyboardEvent<HTMLInputElement>) {
    if (e.key === "Backspace") {
      if (value[i]) {
        const arr = value.split("");
        arr[i] = "";
        onChange(arr.join(""));
      } else if (i > 0) {
        focus(i - 1);
        const arr = value.split("");
        arr[i - 1] = "";
        onChange(arr.join(""));
      }
    } else if (e.key === "ArrowLeft" && i > 0) {
      focus(i - 1);
    } else if (e.key === "ArrowRight" && i < 3) {
      focus(i + 1);
    }
  }

  function handlePaste(e: React.ClipboardEvent) {
    e.preventDefault();
    const digits = e.clipboardData.getData("text").replace(/\D/g, "").slice(0, 4);
    onChange(digits);
    focus(Math.min(digits.length, 3));
  }

  return (
    <div className="flex items-center gap-3" id={id}>
      {[0, 1, 2, 3].map((i) => (
        <input
          key={i}
          ref={refs[i]}
          type="password"
          inputMode="numeric"
          maxLength={1}
          value={value[i] ?? ""}
          onChange={(e) => handleChange(i, e.target.value)}
          onKeyDown={(e) => handleKeyDown(i, e)}
          onPaste={handlePaste}
          className={BOX}
          aria-label={`PIN digit ${i + 1}`}
        />
      ))}
    </div>
  );
}
