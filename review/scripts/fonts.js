// Copies the built fonts from ../fonts/variable into static/fonts.
// With --prune, removes the full font from build/ for hosts that take only the KS subset.
import { copyFileSync, mkdirSync, rmSync, statSync } from 'node:fs';

const files = ['AlloKRVariable-KSX1001.ttf', 'AlloKRVariable.ttf'];

if (process.argv.includes('--prune')) {
	rmSync('build/fonts/AlloKRVariable.ttf', { force: true });
} else {
	mkdirSync('static/fonts', { recursive: true });
	for (const f of files) {
		const from = `../fonts/variable/${f}`;
		const to = `static/fonts/${f}`;
		let stale = true;
		try {
			stale = statSync(from).mtimeMs > statSync(to).mtimeMs;
		} catch {}
		if (stale) copyFileSync(from, to);
	}
}
