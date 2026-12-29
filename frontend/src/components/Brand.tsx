import { ShieldCheck } from 'lucide-react';

export function Brand({ compact = false }: { compact?: boolean }) {
  return (
    <div className="brand-lockup">
      <span className="brand-mark"><ShieldCheck size={21} strokeWidth={2.1} aria-hidden="true" /></span>
      {!compact && (
        <span className="brand-copy">
          <strong>AuthLab</strong>
          <small>DISTRIBUTED PLATFORM</small>
        </span>
      )}
    </div>
  );
}
