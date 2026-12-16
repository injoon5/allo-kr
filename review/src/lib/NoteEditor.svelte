<script>
	import Icon from './Icon.svelte';
	let { draft, left, top, oncommit, oncancel, ondelete } = $props();
	let note = $state(draft.note ?? '');
	let input = $state();
	$effect(() => {
		input?.focus({ preventScroll: true });
		// Touch taps emit compatibility mouse events that can steal focus right after.
		const t = setTimeout(() => input && document.activeElement !== input && input.focus({ preventScroll: true }), 80);
		return () => clearTimeout(t);
	});
	function key(e) {
		e.stopPropagation();
		if (e.key === 'Enter' && !e.isComposing) {
			e.preventDefault();
			oncommit(note.trim());
		} else if (e.key === 'Escape') {
			e.preventDefault();
			oncancel();
		}
	}
</script>

<!-- svelte-ignore a11y_no_static_element_interactions -->
<div
	class="editor"
	class:flip={left > 55}
	class:whole={draft.whole}
	style="--l:{Math.min(100, Math.max(0, left))}%; --t:{Math.min(100, Math.max(0, top))}%"
	onpointerdown={(e) => e.stopPropagation()}
	onpointerup={(e) => e.stopPropagation()}
	onclick={(e) => e.stopPropagation()}
>
	<span class="n num">{draft.n}</span>
	<input
		bind:this={input}
		bind:value={note}
		onkeydown={key}
		placeholder="Note"
		aria-label="Note for flag {draft.n}"
		autocomplete="off"
		autocapitalize="sentences"
		enterkeyhint="done"
	/>
	{#if draft.id}
		<button class="icon" onclick={() => ondelete(draft.id)} aria-label="Delete flag {draft.n}"><Icon name="trash" size={18} /></button>
	{/if}
	<button class="icon" onclick={oncancel} aria-label="Cancel"><Icon name="close" size={18} /></button>
	<button class="done" onclick={() => oncommit(note.trim())}>Done</button>
</div>

<style>
	.editor {
		position: absolute;
		left: var(--l);
		top: var(--t);
		transform: translate(18px, -50%);
		z-index: 5;
		display: flex;
		align-items: center;
		gap: 4px;
		padding: 5px 5px 5px 10px;
		width: min(320px, 90%);
		background: var(--surface);
		border-radius: 12px;
		box-shadow:
			0 0 0 1px var(--line),
			0 8px 24px oklch(0 0 0 / 0.12);
		animation: pop 140ms cubic-bezier(0.23, 1, 0.32, 1) both;
		transform-origin: left center;
	}
	.editor.flip {
		transform: translate(calc(-100% - 18px), -50%);
		transform-origin: right center;
	}
	.editor.whole {
		transform: translate(-50%, calc(-100% - 12px));
		transform-origin: center bottom;
	}
	@keyframes pop {
		from {
			opacity: 0;
			scale: 0.96;
		}
	}
	.n {
		color: var(--accent);
		font-weight: 600;
		min-width: 1.2ch;
	}
	input {
		flex: 1;
		min-width: 0;
		font: inherit;
		font-size: 16px;
		border: 0;
		outline: 0;
		background: transparent;
		color: var(--ink);
		padding: 6px 4px;
	}
	input::placeholder {
		color: var(--ink-3);
	}
	.icon {
		width: 32px;
		height: 32px;
		flex: none;
	}
	.done {
		height: 32px;
		padding: 0 12px;
		border-radius: 8px;
		background: var(--ink);
		color: var(--bg);
		font-weight: 500;
		flex: none;
	}
	@media (pointer: coarse), (max-width: 700px) {
		.editor,
		.editor.flip,
		.editor.whole {
			position: fixed;
			left: 12px;
			right: 12px;
			top: auto;
			bottom: calc(12px + env(safe-area-inset-bottom));
			width: auto;
			transform: none;
			padding: 6px 6px 6px 14px;
			border-radius: 16px;
			z-index: 30;
		}
		.icon,
		.done {
			height: 44px;
		}
		.icon {
			width: 44px;
		}
		.done {
			padding: 0 18px;
		}
	}
</style>
