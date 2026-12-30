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

let errorOrigin: HTMLElement | null = null;

function canFocus(element: HTMLElement): boolean {
  return (
    element.isConnected &&
    element.closest('[hidden]') === null &&
    !(element as HTMLButtonElement).disabled
  );
}

export function showError(message: string): void {
  const banner = $('error-banner');
  if (banner.hidden) {
    const active = document.activeElement;
    errorOrigin = active instanceof HTMLElement && !banner.contains(active) ? active : null;
  }
  $('error-message').textContent = message;
  banner.hidden = false;
  // A failure while scrolled into the controls must not leave the banner off-screen.
  if (banner.getBoundingClientRect().top < 0) banner.scrollIntoView({ block: 'nearest' });
}

export function clearError(): void {
  const banner = $('error-banner');
  const focusWasInBanner = banner.contains(document.activeElement);
  $('error-message').textContent = '';
  banner.hidden = true;
  if (focusWasInBanner) {
    const fallback = $('upload-section').hidden
      ? $<HTMLButtonElement>('render-full-btn').disabled
        ? $('tab-still')
        : $('render-full-btn')
      : $('choose-file-btn');
    const target = errorOrigin && canFocus(errorOrigin) ? errorOrigin : fallback;
    target.focus();
  }
  errorOrigin = null;
}
