import { sveltekit } from '@sveltejs/kit/vite';
import adapter from '@sveltejs/adapter-static';
import { defineConfig } from 'vite';

export default defineConfig({
	plugins: [
		sveltekit({
			adapter: adapter(),
			appDir: 'app',
			// Relative asset paths so the build can be hosted under any path prefix.
			paths: { relative: true }
		})
	]
});
