import * as hb from 'harfbuzzjs';
import { asset } from '$app/paths';

const loaded = new Map();

/** Load a font file once; returns a shaper bound to it. */
export function loadFont(path) {
	if (!loaded.has(path)) loaded.set(path, create(path));
	return loaded.get(path);
}

async function create(path) {
	const res = await fetch(asset('/' + path));
	if (!res.ok) throw new Error(`Cannot load ${path}`);
	const blob = new hb.Blob(await res.arrayBuffer());
	const face = new hb.Face(blob);
	const font = new hb.Font(face);
	const cache = new Map();

	return {
		upem: face.upem,
		has: (cp) => font.nominalGlyph(cp) !== undefined,
		/** Shape one character at a design-space location (so rvrn applies) and return its outline. */
		shape(ch, { wght, rond, opsz }) {
			const key = `${ch}|${wght}|${rond}|${opsz}`;
			let hit = cache.get(key);
			if (hit) return hit;
			font.setVariations([
				hb.Variation.fromString(`wght=${wght}`),
				hb.Variation.fromString(`ROND=${rond}`),
				hb.Variation.fromString(`opsz=${opsz}`)
			]);
			const buf = new hb.Buffer();
			buf.addText(ch);
			buf.guessSegmentProperties();
			hb.shape(font, buf);
			const gid = buf.getGlyphInfos()[0].codepoint;
			const adv = buf.getGlyphPositions()[0].xAdvance;
			hit = { gid, name: font.glyphName(gid), advance: adv, path: font.glyphToPath(gid) };
			hit.points = parsePath(hit.path);
			cache.set(key, hit);
			if (cache.size > 400) cache.delete(cache.keys().next().value);
			return hit;
		}
	};
}

/**
 * Split an SVG path into contours of on-curve and off-curve points, for the
 * outline view. HarfBuzz emits explicit M/L/Q/C/Z with absolute coordinates.
 */
function parsePath(d) {
	const contours = [];
	let cur = null;
	for (const m of d.matchAll(/([MLQCZ])([^MLQCZ]*)/g)) {
		const n = m[2].trim() ? m[2].trim().split(/[\s,]+/).map(Number) : [];
		const pt = (i) => ({ x: n[i], y: n[i + 1] });
		if (m[1] === 'M') {
			cur = { on: [pt(0)], off: [], handles: [] };
			contours.push(cur);
		} else if (!cur) continue;
		else if (m[1] === 'L') cur.on.push(pt(0));
		else if (m[1] === 'Q') {
			const prev = cur.on[cur.on.length - 1];
			cur.off.push(pt(0));
			cur.on.push(pt(2));
			cur.handles.push([prev, pt(0)], [pt(0), pt(2)]);
		} else if (m[1] === 'C') {
			const prev = cur.on[cur.on.length - 1];
			cur.off.push(pt(0), pt(2));
			cur.on.push(pt(4));
			cur.handles.push([prev, pt(0)], [pt(2), pt(4)]);
		}
	}
	return contours;
}
