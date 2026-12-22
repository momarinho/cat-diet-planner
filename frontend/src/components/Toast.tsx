import { CheckCircle2, Info, XCircle } from 'lucide-react';

export type ToastTone = 'safe' | 'info' | 'critical';

export interface ToastMessage {
  id: number;
  text: string;
  tone: ToastTone;
}

export function Toast({ toast }: { toast: ToastMessage | null }) {
  if (!toast) return null;

  const toneClass =
    toast.tone === 'critical'
      ? 'bg-critical-container border-critical text-on-critical-container'
      : toast.tone === 'info'
        ? 'bg-surface border-outline text-on-surface'
        : 'bg-safe-container border-safe/40 text-on-safe-container';
  const Icon = toast.tone === 'critical' ? XCircle : toast.tone === 'info' ? Info : CheckCircle2;

  return (
    <div
      role="status"
      aria-live="polite"
      className="fixed bottom-24 left-1/2 -translate-x-1/2 w-[calc(100%-32px)] max-w-[398px] z-40 pointer-events-none flex justify-center"
    >
      <div
        className={`inline-flex items-center gap-2 px-4 py-2.5 rounded-full border shadow-nav text-[13px] font-bold ${toneClass}`}
      >
        <Icon className="w-4 h-4 shrink-0" aria-hidden="true" />
        <span>{toast.text}</span>
      </div>
    </div>
  );
}
