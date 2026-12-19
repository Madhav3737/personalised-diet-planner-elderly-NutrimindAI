const STORAGE_KEY = 'nutrimind_high_contrast';

export function readHighContrastPreference(): boolean {
  return localStorage.getItem(STORAGE_KEY) === 'true';
}

export function applyHighContrast(enabled: boolean): void {
  document.documentElement.classList.toggle('high-contrast', enabled);
  localStorage.setItem(STORAGE_KEY, enabled ? 'true' : 'false');
}

export function initHighContrast(): boolean {
  const enabled = readHighContrastPreference();
  document.documentElement.classList.toggle('high-contrast', enabled);
  return enabled;
}
