"use client";
import { useEffect, useRef, type ReactNode } from "react";
import Link from "next/link";
import { ArrowLeft, X } from "lucide-react";

export function Back() {
  return (
    <Link href="/#products" className="back">
      <ArrowLeft size={17} />
      Back to shop
    </Link>
  );
}
export function Modal({
  title,
  close,
  children,
}: {
  title: string;
  close: () => void;
  children: ReactNode;
}) {
  const ref = useRef<HTMLDialogElement>(null);
  useEffect(() => {
    const element = ref.current!;
    element.showModal();
    return () => element.close();
  }, []);
  return (
    <dialog
      ref={ref}
      aria-labelledby="dialog-title"
      onCancel={close}
      onClick={(e) => {
        if (e.target === ref.current) close();
      }}
    >
      <div className="dialog-body">
        <div className="between">
          <h2 id="dialog-title">{title}</h2>
          <button
            type="button"
            className="icon"
            onClick={close}
            aria-label="Close"
          >
            <X />
          </button>
        </div>
        {children}
      </div>
    </dialog>
  );
}
export function Empty({ title, text }: { title: string; text: string }) {
  return (
    <div className="notice">
      <h2>{title}</h2>
      <p>{text}</p>
      <Back />
    </div>
  );
}
export function Unavailable() {
  return (
    <div className="notice">
      <h2>Store unavailable</h2>
      <p>We couldn’t load the catalog. Please try again.</p>
      <button className="primary" onClick={() => window.location.reload()}>
        Retry
      </button>
    </div>
  );
}
