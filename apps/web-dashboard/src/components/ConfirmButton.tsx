"use client";

import { useState } from "react";

interface Props {
  label: string;
  confirmLabel: string;
  className?: string;
  disabled: boolean;
  onConfirm: () => void;
}

/** For things that cannot be undone: the first click only asks. */
export function ConfirmButton({ label, confirmLabel, className, disabled, onConfirm }: Props) {
  const [asking, setAsking] = useState(false);
  if (!asking) {
    return (
      <button type="button" className={className} disabled={disabled} onClick={() => setAsking(true)}>
        {label}
      </button>
    );
  }
  return (
    <>
      <button
        type="button"
        className="danger"
        disabled={disabled}
        onClick={() => {
          setAsking(false);
          onConfirm();
        }}
      >
        {confirmLabel}
      </button>
      <button type="button" className="secondary" onClick={() => setAsking(false)}>
        Cancel
      </button>
    </>
  );
}
