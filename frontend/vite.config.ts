import { sveltekit } from '@sveltejs/kit/vite';
import { defineConfig } from 'vitest/config';
import fs from 'node:fs';
import path from 'node:path';

const isVitest = process.env.VITEST === 'true';
const svelteClientEntry = path.resolve('node_modules/svelte/src/index-client.js');
const svelteInternalDir = path.resolve('node_modules/svelte/src/internal');

const resolveSvelteInternal = (relativePath: string) => {
  const absolute = path.resolve(svelteInternalDir, relativePath);
  if (path.extname(relativePath)) {
    return absolute;
  }

  const jsVersion = `${absolute}.js`;
  if (fs.existsSync(jsVersion)) {
    return jsVersion;
  }

  const indexVersion = path.join(absolute, 'index.js');
  if (fs.existsSync(indexVersion)) {
    return indexVersion;
  }

  return absolute;
};

const svelteTestAliasPlugin = {
  name: 'svelte-client-alias',
  enforce: 'pre',
  resolveId(source) {
    if (!isVitest) return null;

    if (source === 'svelte') {
      return svelteClientEntry;
    }

    if (source === 'svelte/internal') {
      return resolveSvelteInternal('index.js');
    }

    if (source.startsWith('svelte/internal/')) {
      const relativePath = source.slice('svelte/internal/'.length);
      return resolveSvelteInternal(relativePath);
    }

    return null;
  }
};

export default defineConfig({
plugins: [sveltekit(), svelteTestAliasPlugin],
	test: {
		include: ['src/**/*.{test,spec}.{js,ts}'],
		environment: 'jsdom',
		globals: true,
		setupFiles: ['src/lib/test/setup.ts'],
		alias: [
			{ find: '$lib', replacement: '/src/lib' },
			{ find: '$components', replacement: '/src/lib/components' },
			{ find: '$wrappers', replacement: '/src/lib/components/wrappers' }
		]
	},
	server: {
		port: 5173,
		strictPort: false
	},
	preview: {
		port: 4173
	}
});
