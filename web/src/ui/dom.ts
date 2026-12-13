export function $<T extends HTMLElement = HTMLElement>(id: string): T {
  const element = document.getElementById(id);
  if (!element) throw new Error(`The page has no #${id}`);
  return element as T;
}

export const errorText = (error: unknown) =>
  error instanceof Error ? error.message : String(error);

export const isAbort = (error: unknown) =>
  error instanceof DOMException && error.name === 'AbortError';

export function formatTime(seconds: number): string {
  const safe = Number.isFinite(seconds) && seconds > 0 ? seconds : 0;
  const minutes = Math.floor(safe / 60);
  return `${String(minutes).padStart(2, '0')}:${(safe - minutes * 60).toFixed(2).padStart(5, '0')}`;
}

export const clamp = (value: number, min: number, max: number) =>
  Math.min(max, Math.max(min, value));

export function showError(message: string): void {
  $('error-message').textContent = message;
  $('error-banner').hidden = false;
}

export function clearError(): void {
  $('error-message').textContent = '';
  $('error-banner').hidden = true;
}
