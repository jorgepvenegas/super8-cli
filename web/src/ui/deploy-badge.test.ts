import { describe, expect, it } from 'vitest';
import { formatDeployTime } from './deploy-badge';

describe('formatDeployTime', () => {
  it('formats an ISO timestamp in the requested locale and timezone', () => {
    expect(formatDeployTime('2026-12-30T09:15:00Z', 'en-US', 'UTC')).toBe('Dec 30, 2026, 9:15 AM');
  });

  it('returns an empty string instead of an invalid date', () => {
    expect(formatDeployTime('not-a-timestamp', 'en-US', 'UTC')).toBe('');
  });
});
