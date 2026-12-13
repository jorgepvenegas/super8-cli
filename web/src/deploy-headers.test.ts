import { readFileSync } from 'node:fs';
import { describe, expect, it } from 'vitest';

const read = (path: string) => readFileSync(new URL(path, import.meta.url), 'utf8');

function parseCsp(policy: string): Map<string, string[]> {
  const directives = new Map<string, string[]>();
  for (const part of policy.split(';')) {
    const [name, ...sources] = part.trim().split(/\s+/);
    if (name) directives.set(name, sources);
  }
  return directives;
}

describe('Cloudflare Pages _headers', () => {
  it('applies every directive of the index.html meta CSP, plus frame-ancestors', () => {
    const meta = /http-equiv="Content-Security-Policy"\s+content="([^"]+)"/.exec(
      read('../index.html'),
    )?.[1];
    const header = /^\s+Content-Security-Policy:\s*(.+)$/m.exec(read('../public/_headers'))?.[1];
    expect(meta).toBeDefined();
    expect(header).toBeDefined();

    const headerCsp = parseCsp(header!);
    for (const [name, sources] of parseCsp(meta!)) {
      expect(headerCsp.get(name), name).toEqual(sources);
    }
    expect(headerCsp.get('frame-ancestors')).toEqual(["'none'"]);
  });
});
