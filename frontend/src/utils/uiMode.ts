export type UiMode = 'normal' | 'elder';

const STORAGE_KEY = 'nutrimind_ui_mode';
export const UI_MODE_EVENT = 'nutrimind:ui-mode';

export function readUiMode(): UiMode {
  return localStorage.getItem(STORAGE_KEY) === 'normal' ? 'normal' : 'elder';
}

export function applyUiMode(mode: UiMode): void {
  const root = document.documentElement;
  root.classList.toggle('ui-normal', mode === 'normal');
  root.classList.toggle('ui-elder', mode === 'elder');
  root.dataset.uiMode = mode;
  localStorage.setItem(STORAGE_KEY, mode);
  window.dispatchEvent(new CustomEvent(UI_MODE_EVENT, { detail: mode }));
}

export function initUiMode(): UiMode {
  const mode = readUiMode();
  applyUiMode(mode);
  return mode;
}
