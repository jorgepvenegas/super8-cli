import { $ } from './dom';

/** Formats an ISO timestamp in the viewer's locale; returns '' if it cannot be parsed. */
export function formatDeployTime(iso: string, locale?: string, timeZone?: string): string {
  const date = new Date(iso);
  if (Number.isNaN(date.getTime())) return '';
  return new Intl.DateTimeFormat(locale, {
    dateStyle: 'medium',
    timeStyle: 'short',
    timeZone,
  }).format(date);
}

/** Reveals the header badge with the build timestamp baked into the bundle. */
export function initDeployBadge(iso: string): void {
  const text = formatDeployTime(iso);
  if (!text) return;
  const badge = $('deploy-badge');
  const stamp = $<HTMLTimeElement>('deploy-time');
  stamp.dateTime = new Date(iso).toISOString();
  stamp.textContent = text;
  stamp.title = `Build timestamp: ${stamp.dateTime}`;
  badge.hidden = false;
}
