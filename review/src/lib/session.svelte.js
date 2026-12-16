import { DEFAULT_FONT } from './config.js';
import { newSeed } from './rng.js';

const KEY = 'allo-review:v1';

class Session {
	seed = $state('');
	slide = $state(1);
	count = $state(4);
	fontKey = $state(DEFAULT_FONT);
	outline = $state(false);
	flags = $state([]);

	constructor() {
		this.seed = newSeed();
	}

	load() {
		try {
			const s = JSON.parse(localStorage.getItem(KEY) ?? 'null');
			if (!s) return;
			this.seed = s.seed || this.seed;
			this.slide = s.slide || 1;
			this.count = s.count || 4;
			this.fontKey = s.fontKey || DEFAULT_FONT;
			this.outline = !!s.outline;
			this.flags = Array.isArray(s.flags) ? s.flags : [];
		} catch {}
	}

	save() {
		try {
			localStorage.setItem(
				KEY,
				JSON.stringify({
					seed: this.seed,
					slide: this.slide,
					count: this.count,
					fontKey: this.fontKey,
					outline: this.outline,
					flags: this.flags
				})
			);
		} catch {}
	}
}

export const session = new Session();
