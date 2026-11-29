import fs from 'node:fs';
import os from 'node:os';
import { env } from '$env/dynamic/public';
import type { LayoutServerLoad } from './$types';

function sanitizeHost(raw: string): string {
  return raw.trim().replace(/[^a-zA-Z0-9._-]/g, '').slice(0, 32);
}

export const load: LayoutServerLoad = () => {
  let hostLabel = sanitizeHost(env.PUBLIC_HOSTNAME || '');

  if (!hostLabel) {
    try {
      hostLabel = sanitizeHost(fs.readFileSync('/etc/host_hostname', 'utf8'));
    } catch {
      const containerHost = sanitizeHost(os.hostname());
      hostLabel = /^[0-9a-f]{12}$/i.test(containerHost) ? '' : containerHost;
    }
  }

  return {
    hostLabel: hostLabel || 'unknown'
  };
};
