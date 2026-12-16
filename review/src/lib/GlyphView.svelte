<script>
	import { FRAME } from './config.js';
	import { cpLabel } from './export.js';
	import Icon from './Icon.svelte';
	import NoteEditor from './NoteEditor.svelte';

	let {
		g,
		gi,
		flags = [], // [{ flag, n }]
		wholeFlag = null, // { flag, n } | null
		draft = null, // { x, y, whole, n, note }
		selectedId = null,
		outline = false,
		zoomable = false,
		onpin,
		onselect,
		onflagglyph,
		onexpand,
		oncommit,
		oncancel,
		ondelete
	} = $props();

	const W = FRAME.x1 - FRAME.x0;
	const H = FRAME.yTop - FRAME.yBottom;
	const CX = (FRAME.x0 + FRAME.x1) / 2;
	const CY = -(FRAME.yTop + FRAME.yBottom) / 2;

	let svg = $state();
	let px = $state(1); // rendered svg width in px
	let zoom = $state(1);
	let cx = $state(CX);
	let cy = $state(CY);

	// Back to the full frame whenever the glyph changes.
	$effect(() => {
		g.cp, g.wght, g.rond, g.opsz;
		zoom = 1;
		cx = CX;
		cy = CY;
	});

	const vw = $derived(W / zoom);
	const vh = $derived(H / zoom);
	const ppu = $derived(px / vw); // screen px per font unit

	function toFont(e) {
		const m = svg.getScreenCTM();
		const p = new DOMPoint(e.clientX, e.clientY).matrixTransform(m.inverse());
		return { x: Math.round(p.x), y: Math.round(-p.y) };
	}

	let down = null;
	const pointers = new Map();
	let pinch = null;

	function pdown(e) {
		pointers.set(e.pointerId, { x: e.clientX, y: e.clientY });
		if (pointers.size === 1) down = { x: e.clientX, y: e.clientY, cx, cy, moved: false };
		else if (zoomable && pointers.size === 2) {
			const [a, b] = [...pointers.values()];
			pinch = { d: Math.hypot(a.x - b.x, a.y - b.y), zoom };
			if (down) down.moved = true;
		}
	}

	function pmove(e) {
		if (!pointers.has(e.pointerId)) return;
		pointers.set(e.pointerId, { x: e.clientX, y: e.clientY });
		if (pinch && pointers.size === 2) {
			const [a, b] = [...pointers.values()];
			zoom = clamp(pinch.zoom * (Math.hypot(a.x - b.x, a.y - b.y) / pinch.d), 1, 16);
			return;
		}
		if (!down) return;
		const dx = e.clientX - down.x;
		const dy = e.clientY - down.y;
		if (!down.moved && Math.hypot(dx, dy) > 6) {
			down.moved = true;
			if (zoomable && zoom > 1) svg.setPointerCapture(e.pointerId);
		}
		if (down.moved && zoomable && zoom > 1) {
			cx = down.cx - dx / ppu;
			cy = down.cy - dy / ppu;
			clampView();
		}
	}

	function pup(e) {
		const wasClick = down && !down.moved && pointers.size === 1 && e.type === 'pointerup';
		pointers.delete(e.pointerId);
		if (pointers.size < 2) pinch = null;
		if (pointers.size === 0) {
			if (wasClick) onpin(gi, toFont(e));
			down = null;
		}
	}

	function clamp(v, a, b) {
		return Math.min(b, Math.max(a, v));
	}

	function clampView() {
		cx = clamp(cx, FRAME.x0 + vw / 2 - W * 0.1, FRAME.x1 - vw / 2 + W * 0.1);
		cy = clamp(cy, -FRAME.yTop + vh / 2 - H * 0.1, -FRAME.yBottom - vh / 2 + H * 0.1);
	}

	function setZoom(next, at) {
		next = clamp(next, 1, 16);
		if (at) {
			// keep the point under the cursor fixed
			const fx = (at.x - (cx - vw / 2)) / vw;
			const fy = (-at.y - (cy - vh / 2)) / vh;
			const nw = W / next;
			const nh = H / next;
			cx = at.x - fx * nw + nw / 2;
			cy = -at.y - fy * nh + nh / 2;
		}
		zoom = next;
		if (next === 1) {
			cx = CX;
			cy = CY;
		}
		queueMicrotask(clampView);
	}

	function wheel(e) {
		if (!zoomable) return;
		e.preventDefault();
		setZoom(zoom * Math.exp(-e.deltaY * 0.0015), toFont(e));
	}

	export function zoomBy(f) {
		setZoom(zoom * f);
	}

	const r = (n) => n / ppu;
	const spec = $derived(`wght ${g.wght}  ROND ${g.rond}  opsz ${g.opsz}`);
	const pinsHere = $derived(flags.filter((f) => !f.flag.whole));
</script>

<figure class="cell" class:flagged={!!wholeFlag} class:active={draft?.whole || (wholeFlag && selectedId === wholeFlag.flag.id)}>
	<div class="art">
		<!-- svelte-ignore a11y_no_noninteractive_element_interactions -->
		<svg
			bind:this={svg}
			bind:clientWidth={px}
			viewBox="{cx - vw / 2} {cy - vh / 2} {vw} {vh}"
			role="img"
			aria-label="{g.ch} {cpLabel(g.cp)}, {spec}"
			data-cp={g.cp}
			data-wght={g.wght}
			data-rond={g.rond}
			data-opsz={g.opsz}
			data-glyph={g.name}
			class:zoomed={zoomable && zoom > 1}
			onpointerdown={pdown}
			onpointermove={pmove}
			onpointerup={pup}
			onpointercancel={pup}
			onwheel={wheel}
		>
			<line class="guide" x1={FRAME.x0} x2={FRAME.x1} y1="0" y2="0" vector-effect="non-scaling-stroke" />
			{#if outline}
				<line class="guide" x1="0" x2="0" y1={-FRAME.yTop} y2={-FRAME.yBottom} vector-effect="non-scaling-stroke" />
				<line class="guide" x1={g.advance} x2={g.advance} y1={-FRAME.yTop} y2={-FRAME.yBottom} vector-effect="non-scaling-stroke" />
			{/if}
			<g transform="scale(1,-1)">
				<path d={g.path} class="shape" class:outline fill-rule="nonzero" data-path />
			</g>
			{#if outline}
				<g class="pts">
					{#each g.points as c}
						{#each c.handles as [a, b]}
							<line class="handle" x1={a.x} y1={-a.y} x2={b.x} y2={-b.y} vector-effect="non-scaling-stroke" />
						{/each}
						{#each c.off as p}
							<circle class="off" cx={p.x} cy={-p.y} r={r(2.6)} vector-effect="non-scaling-stroke" />
						{/each}
						{#each c.on as p}
							<rect class="on" x={p.x - r(2.4)} y={-p.y - r(2.4)} width={r(4.8)} height={r(4.8)} />
						{/each}
					{/each}
				</g>
			{/if}
			{#each pinsHere as { flag, n } (flag.id)}
				{#if draft?.id !== flag.id}
					<!-- svelte-ignore a11y_click_events_have_key_events, a11y_no_static_element_interactions -->
					<g
						class="pin"
						class:sel={selectedId === flag.id}
						transform="translate({flag.x} {-flag.y}) scale({1 / ppu})"
						onpointerdown={(e) => e.stopPropagation()}
						onpointerup={(e) => e.stopPropagation()}
						onclick={(e) => {
							e.stopPropagation();
							onselect(flag.id);
						}}
					>
						<circle class="hit" r="22" />
						<circle class="ring" r="15" />
						<circle class="dot" r="11" />
						<text y="4.2">{n}</text>
					</g>
				{/if}
			{/each}
			{#if draft && !draft.whole}
				<g class="pin draft" transform="translate({draft.x} {-draft.y}) scale({1 / ppu})">
					<circle class="ring" r="15" />
					<circle class="dot" r="11" />
					<text y="4.2">{draft.n}</text>
				</g>
			{/if}
		</svg>
		{#if draft}
			<NoteEditor
				{draft}
				left={draft.whole ? 50 : ((draft.x - (cx - vw / 2)) / vw) * 100}
				top={draft.whole ? 100 : ((-draft.y - (cy - vh / 2)) / vh) * 100}
				{oncommit}
				{oncancel}
				{ondelete}
			/>
		{/if}
	</div>
	<figcaption>
		<div class="row">
			<span class="idx">{gi + 1}</span>
			<span class="num">{cpLabel(g.cp)}</span>
			{#if wholeFlag}<span class="badge num">{wholeFlag.n}</span>{/if}
			<span class="grow"></span>
			<button class="icon" class:on={!!wholeFlag} onclick={() => onflagglyph(gi)} aria-label="Flag glyph {gi + 1}" aria-pressed={!!wholeFlag}>
				<Icon name="flag" size={18} />
			</button>
			{#if onexpand}
				<button class="icon" onclick={() => onexpand(gi)} aria-label={zoomable ? 'Close zoom' : 'Zoom glyph ' + (gi + 1)}>
					<Icon name={zoomable ? 'close' : 'expand'} size={18} />
				</button>
			{/if}
		</div>
		<div class="row meta num">
			<span>wght {g.wght}</span><span>ROND {g.rond}</span><span>opsz {g.opsz}</span>
		</div>
	</figcaption>
	{#if zoomable}
		<div class="zoombar">
			<button class="icon" onclick={() => setZoom(zoom / 1.6)} aria-label="Zoom out"><Icon name="minus" size={18} /></button>
			<button class="num zlabel" onclick={() => setZoom(1)} aria-label="Reset zoom">{zoom.toFixed(1)}×</button>
			<button class="icon" onclick={() => setZoom(zoom * 1.6)} aria-label="Zoom in"><Icon name="plus" size={18} /></button>
		</div>
	{/if}
</figure>

<style>
	.cell {
		margin: 0;
		position: relative;
		display: flex;
		flex-direction: column;
		min-width: 0;
	}
	.art {
		position: relative;
		border-radius: 12px;
		background: var(--surface);
		box-shadow: 0 0 0 1px var(--line);
		transition: box-shadow 150ms ease-out;
	}
	.cell.flagged .art {
		box-shadow: 0 0 0 1.5px var(--accent);
	}
	.cell.active .art {
		box-shadow: 0 0 0 2.5px var(--accent);
	}
	svg {
		display: block;
		width: 100%;
		height: auto;
		aspect-ratio: 2100 / 2170;
		cursor: crosshair;
		touch-action: pan-y;
		border-radius: inherit;
		user-select: none;
		-webkit-user-select: none;
		-webkit-touch-callout: none;
	}
	svg.zoomed,
	:global(.focus) svg {
		touch-action: none;
	}
	.guide {
		stroke: var(--line);
		stroke-width: 1;
	}
	.shape {
		fill: var(--ink);
	}
	.shape.outline {
		fill: oklch(0.21 0 0 / 0.06);
		stroke: var(--ink);
		stroke-width: 1.25;
		vector-effect: non-scaling-stroke;
	}
	.handle {
		stroke: var(--accent-2);
		stroke-width: 1;
		opacity: 0.55;
	}
	.on {
		fill: var(--ink);
	}
	.off {
		fill: var(--surface);
		stroke: var(--accent-2);
		stroke-width: 1.25;
	}
	.pin {
		cursor: pointer;
	}
	.pin .hit {
		fill: transparent;
	}
	.pin .ring {
		fill: var(--surface);
	}
	.pin .dot {
		fill: var(--accent);
	}
	.pin.sel .ring {
		fill: var(--accent);
	}
	.pin.sel .dot {
		stroke: var(--surface);
		stroke-width: 2;
	}
	.pin.draft {
		pointer-events: none;
	}
	.pin.draft .dot {
		opacity: 0.8;
	}
	.pin text {
		fill: white;
		font: 600 12px/1 var(--font);
		font-variant-numeric: tabular-nums;
		text-anchor: middle;
		pointer-events: none;
	}
	figcaption {
		padding: 10px 2px 0;
		display: grid;
		gap: 2px;
	}
	.row {
		display: flex;
		align-items: center;
		gap: 10px;
		min-height: 24px;
		min-width: 0;
	}
	.grow {
		flex: 1;
	}
	.idx {
		color: var(--ink-2);
		font-variant-numeric: tabular-nums;
		min-width: 1ch;
	}
	.num {
		font-variant-numeric: tabular-nums;
	}
	.badge {
		background: var(--accent);
		color: white;
		font-size: 12px;
		font-weight: 600;
		min-width: 20px;
		height: 20px;
		border-radius: 10px;
		display: grid;
		place-items: center;
		padding: 0 6px;
	}
	.meta {
		font-size: 13px;
		color: var(--ink-2);
		flex-wrap: wrap;
		row-gap: 0;
		gap: 4px 12px;
	}
	@media (max-width: 700px) {
		.meta {
			font-size: 12px;
			gap: 8px;
			flex-wrap: nowrap;
			white-space: nowrap;
			letter-spacing: -0.01em;
		}
	}
	.icon {
		width: 32px;
		height: 32px;
		margin: -4px 0;
	}
	.icon.on {
		color: var(--accent);
	}
	@media (pointer: coarse) {
		.icon {
			width: 44px;
			height: 44px;
			margin: -10px 0;
		}
	}
	.zoombar {
		position: absolute;
		inset-block-start: 10px;
		inset-inline-end: 10px;
		display: flex;
		align-items: center;
		background: var(--surface);
		border-radius: 10px;
		box-shadow:
			0 0 0 1px var(--line),
			0 2px 8px oklch(0 0 0 / 0.06);
	}
	.zlabel {
		min-width: 4ch;
		font-size: 13px;
		height: 32px;
		border-radius: 6px;
	}
	@media (pointer: coarse) {
		.zoombar button {
			width: 44px;
			height: 44px;
			margin: 0;
		}
	}
</style>
