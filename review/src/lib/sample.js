import { rng } from './rng.js';
import { AXES } from './config.js';

const DOUBLE_INITIAL = new Set([1, 4, 8, 10, 13]); // ㄲ ㄸ ㅃ ㅆ ㅉ
const COMPOUND_VOWEL = new Set([9, 10, 11, 14, 15, 16, 19]); // ㅘ ㅙ ㅚ ㅝ ㅞ ㅟ ㅢ
const COMPLEX_FINAL = new Set([2, 3, 5, 6, 9, 10, 11, 12, 13, 14, 15, 18, 20]); // ㄲ ㄳ ㄵ ㄶ ㄺ–ㅀ ㅄ ㅆ

export function complexity(cp) {
	const i = cp - 0xac00;
	const l = Math.floor(i / 588);
	const v = Math.floor((i % 588) / 28);
	const t = i % 28;
	return (DOUBLE_INITIAL.has(l) ? 1 : 0) + (COMPOUND_VOWEL.has(v) ? 1 : 0) + (COMPLEX_FINAL.has(t) ? 1 : 0);
}

/** Sort the syllables a font covers into pools by structural complexity. */
export function buildPools(font) {
	const pools = { heavy: [], some: [], all: [] };
	for (let cp = 0xac00; cp <= 0xd7a3; cp++) {
		if (!font.has(cp)) continue;
		const c = complexity(cp);
		pools.all.push(cp);
		if (c >= 2) pools.heavy.push(cp);
		else if (c === 1) pools.some.push(cp);
	}
	return pools;
}

const pick = (r, arr) => arr[Math.floor(r() * arr.length)];

function axis(r, min, max, step, extremeChance) {
	if (r() < extremeChance) return r() < 0.5 ? min : max;
	return Math.round((min + r() * (max - min)) / step) * step;
}

/**
 * One glyph of a slide. Each index has its own stream, so changing the glyph
 * count never changes the glyphs that were already there.
 */
export function sampleGlyph(pools, seed, slide, index) {
	const r = rng(`${seed}/${slide}/${index}`);
	const bucket = r();
	const pool =
		bucket < 0.4 && pools.heavy.length ? pools.heavy : bucket < 0.7 && pools.some.length ? pools.some : pools.all;
	const cp = pick(r, pool);
	const corner = r() < 0.12;
	let wght = axis(r, AXES.wght.min, AXES.wght.max, 10, corner ? 1 : 0.25);
	let rond = axis(r, AXES.ROND.min, AXES.ROND.max, 5, corner ? 1 : 0.25);
	const opsz = axis(r, AXES.opsz.min, AXES.opsz.max, 1, 0.2);
	return { cp, ch: String.fromCodePoint(cp), wght, rond, opsz };
}
