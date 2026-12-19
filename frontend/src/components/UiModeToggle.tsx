import React, { useEffect, useState } from 'react';
import { applyUiMode, readUiMode, UI_MODE_EVENT, UiMode } from '../utils/uiMode';

interface UiModeToggleProps {
  className?: string;
}

export const UiModeToggle: React.FC<UiModeToggleProps> = ({ className = '' }) => {
  const [mode, setMode] = useState<UiMode>(readUiMode());

  useEffect(() => {
    const onModeChange = (event: Event) => {
      const next = (event as CustomEvent<UiMode>).detail;
      if (next === 'normal' || next === 'elder') {
        setMode(next);
      }
    };
    window.addEventListener(UI_MODE_EVENT, onModeChange);
    return () => window.removeEventListener(UI_MODE_EVENT, onModeChange);
  }, []);

  const selectMode = (next: UiMode) => {
    applyUiMode(next);
    setMode(next);
  };

  return (
    <div
      className={`inline-flex shrink-0 rounded-xl border border-slate-700 bg-slate-900 p-1 ${className}`}
      role="group"
      aria-label="Interface mode"
    >
      <button
        type="button"
        onClick={() => selectMode('normal')}
        aria-pressed={mode === 'normal'}
        className={`py-2 px-3 rounded-lg font-bold text-elderly-base min-h-[44px] ${
          mode === 'normal'
            ? 'bg-emerald-500 text-slate-950'
            : 'text-slate-300 hover:bg-slate-850'
        }`}
      >
        Normal
      </button>
      <button
        type="button"
        onClick={() => selectMode('elder')}
        aria-pressed={mode === 'elder'}
        className={`py-2 px-3 rounded-lg font-bold text-elderly-base min-h-[44px] ${
          mode === 'elder'
            ? 'bg-emerald-500 text-slate-950'
            : 'text-slate-300 hover:bg-slate-850'
        }`}
      >
        Elder
      </button>
    </div>
  );
};
