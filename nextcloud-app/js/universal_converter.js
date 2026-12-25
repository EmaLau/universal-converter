/* Convertitore: tasto destro -> "Converti in" -> formato, e sui PDF "Strumenti PDF" -> operazione. Niente build: usa il registro di @nextcloud/files v4
 * (window._nc_files_scope.v4_0), lo stesso che usa registerFileAction(). */
(function () {
	'use strict'
	const state = name => {
		try { return JSON.parse(new TextDecoder().decode(Uint8Array.from(atob(document.getElementById('initial-state-universal_converter-' + name).value), c => c.charCodeAt(0)))) } catch (e) { return {} }
	}
	const F = state('formats'), PDF = state('pdf')
	const inputs = F.inputs || {}
	if (!Object.keys(inputs).length) return

	const scope = (window._nc_files_scope ??= {})
	const g = (scope.v4_0 ??= {})
	g.fileActions ??= new Map()
	function register(action) {
		if (g.fileActions.has(action.id)) return
		g.fileActions.set(action.id, action)
		if (g.registry && typeof g.registry.dispatchEvent === 'function') {
			g.registry.dispatchEvent(new CustomEvent('register:action', { detail: action }))
		}
	}

	// traduzioni: l10n/<lingua>.js, caricate da LoadScriptsListener (testi originali in inglese)
	const tr = (s, vars) => (window.t ? window.t('universal_converter', s, vars, undefined, { escape: false }) : s.replace(/{(\w+)}/g, (m, k) => (vars && k in vars ? vars[k] : m)))
	const NAMES = { docx: 'Word', doc: 'Word 97', xlsx: 'Excel', xls: 'Excel 97', pptx: 'PowerPoint', ppt: 'PowerPoint 97', md: 'Markdown', txt: tr('Text'), tex: 'LaTeX', azw3: 'Kindle' }
	const ALIAS = { jpeg: 'jpg', jfif: 'jpg', tif: 'tiff', htm: 'html', markdown: 'md', tgz: 'tar.gz', tbz2: 'tar.bz2', txz: 'tar.xz', heif: 'heic' }
	const extOf = name => {
		const l = (name || '').toLowerCase()
		for (const c of ['tar.gz', 'tar.bz2', 'tar.xz']) if (l.endsWith('.' + c)) return c
		const e = l.includes('.') ? l.split('.').pop() : ''
		return ALIAS[e] || e
	}
	const targetsOf = node => (node && node.type === 'file' && (node.permissions & 1)) ? (inputs[extOf(node.basename)] || []) : []
	const label = t => t.toUpperCase() + (NAMES[t] ? ` (${NAMES[t]})` : '')

	// ---- avvisi (OCP.Toast non esiste piu' in NC 35)
	let toastBox
	function toast(text, kind = 'info', ms = 6000) {
		if (!toastBox) {
			toastBox = document.createElement('div')
			toastBox.style.cssText = 'position:fixed;right:16px;bottom:16px;z-index:100000;display:flex;flex-direction:column;gap:8px;max-width:min(420px,calc(100vw - 32px))'
			document.body.appendChild(toastBox)
		}
		const colors = { info: 'var(--color-primary-element,#0082c9)', success: 'var(--color-success,#2d7b41)', error: 'var(--color-error,#db0606)' }
		const t = document.createElement('div')
		t.setAttribute('role', kind === 'error' ? 'alert' : 'status')
		t.style.cssText = `background:var(--color-main-background,#fff);color:var(--color-main-text,#222);border-left:4px solid ${colors[kind]};border-radius:var(--border-radius-large,10px);box-shadow:0 2px 12px rgba(0,0,0,.25);padding:10px 14px;font-size:14px;line-height:1.4;cursor:pointer;word-break:break-word`
		t.textContent = text
		t.onclick = () => t.remove()
		toastBox.appendChild(t)
		if (ms) setTimeout(() => t.remove(), ms)
		return t
	}

	const url = p => (window.OC && OC.generateUrl ? OC.generateUrl(p) : '/index.php' + p)
	const token = () => (window.OC && OC.requestToken) || document.head.dataset.requesttoken || ''
	async function api(method, path, body) {
		const r = await fetch(url('/apps/universal_converter' + path), {
			method,
			headers: { 'Content-Type': 'application/json', requesttoken: token(), 'OCS-APIRequest': 'true' },
			body: body ? JSON.stringify(body) : undefined,
			credentials: 'same-origin',
		})
		let d = {}
		try { d = await r.json() } catch (e) { /* risposta vuota */ }
		if (!r.ok) throw new Error(d.error || `HTTP ${r.status}`)
		return d
	}

	function showNewFile(src, ctx, r) {
		try {
			if (!ctx.folder || r.parentId !== ctx.folder.fileid || !window._nc_event_bus) return
			const node = new src.constructor({
				id: r.fileId,
				source: ctx.folder.source.replace(/\/$/, '') + '/' + encodeURIComponent(r.name),
				root: src.root,
				owner: src.owner,
				mime: r.mime,
				size: r.size,
				mtime: new Date(r.mtime * 1000),
				permissions: ctx.folder.permissions,
				attributes: {},
			})
			window._nc_event_bus.emit('files:node:created', node)
		} catch (e) {
			console.debug('universal_converter: aggiorna la cartella per vedere il file', e)
		}
	}

	const convert = (node, target, ctx) => run(node, node.basename, target.toUpperCase(), ctx,
		tr('Converting “{name}” to {target}…', { name: node.basename, target: target.toUpperCase() }), '/convert', { fileId: node.fileid, target })

	/** Avvia un lavoro e ne segue lo stato; what = file, label = formato o nome dello strumento. */
	async function run(node, name, label, ctx, message, path, body) {
		const wait = toast(message, 'info', 0)
		try {
			const { job } = await api('POST', path, body)
			let delay = 1500
			for (;;) {
				await new Promise(res => setTimeout(res, delay))
				delay = Math.min(delay + 500, 5000)
				let r
				try { r = await api('GET', '/status/' + job) } catch (e) {
					if (/HTTP 5\d\d|Failed to fetch|NetworkError/.test(e.message)) continue
					throw e
				}
				if (r.state === 'done') {
					wait.remove()
					toast(tr('Created “{name}”', { name: r.name }) + (r.note ? ` (${r.note})` : ''), 'success')
					showNewFile(node, ctx, r)
					return
				}
				if (r.state === 'error') throw new Error(r.error || tr('error'))
				const pct = typeof r.progress === 'number' && r.progress > 0 && r.progress < 1 ? ` ${Math.round(r.progress * 100)}%` : ''
				wait.textContent = r.state === 'queued'
					? (r.position > 1 ? tr('“{name}”: queued (position {position})…', { name, position: r.position }) : tr('“{name}”: queued…', { name }))
					: `“${name}” → ${label}${pct}${r.step ? ' · ' + r.step : ''}`
			}
		} catch (e) {
			wait.remove()
			toast(path === '/convert' ? tr('Converting “{name}” failed: {error}', { name, error: e.message })
				: tr('{tool} failed on “{name}”: {error}', { tool: label, name, error: e.message }), 'error', 15000)
		}
	}

	const ICON = '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24"><path fill="currentColor" d="M6.99 11 3 15l3.99 4v-3H14v-2H6.99v-3zM21 9l-3.99-4v3H10v2h7.01v3L21 9z"/></svg>'
	const FILE_ICON = '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24"><path fill="currentColor" d="M14 2H6a2 2 0 0 0-2 2v16a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V8l-6-6zm4 18H6V4h7v5h5v11z"/></svg>'
	const common = nodes => nodes.map(targetsOf).reduce((a, b) => a.filter(x => b.includes(x)))

	register({
		id: 'universal_converter',
		displayName: () => tr('Convert to…'),
		iconSvgInline: () => ICON,
		order: 30,
		enabled: ctx => !!ctx.nodes && ctx.nodes.length > 0 && common(ctx.nodes).length > 0,
		exec: async () => null,
		execBatch: async ctx => ctx.nodes.map(() => null),
	})

	const all = []
	for (const list of Object.values(inputs)) for (const t of list) if (!all.includes(t)) all.push(t)
	const rank = Object.keys(F.categories || {})  // ordine del server: documenti, fogli, ..., immagini, audio, video
	all.sort((a, b) => (rank.indexOf(a) + 1 || 999) - (rank.indexOf(b) + 1 || 999))
	all.forEach((t, i) => register({
		id: 'universal_converter-' + t.replace(/\W/g, '-'),
		parent: 'universal_converter',
		displayName: () => label(t),
		iconSvgInline: () => FILE_ICON,
		order: i,
		enabled: ctx => !!ctx.nodes && ctx.nodes.length > 0 && common(ctx.nodes).includes(t),
		exec: async ctx => { convert(ctx.nodes[0], t, ctx); return null },
		execBatch: async ctx => { ctx.nodes.forEach(n => convert(n, t, ctx)); return ctx.nodes.map(() => null) },
	}))

	// ---------------------------------------------------------------- strumenti PDF
	const has = t => (PDF.tools || []).includes(t)
	if (!(PDF.tools || []).length) return

	/** Password chiesta in una finestra della pagina; null se si annulla. */
	function askPassword(title) {
		return new Promise(resolve => {
			const make = (tag, css, props = {}, ...kids) => {
				const e = Object.assign(document.createElement(tag), props)
				e.style.cssText = css
				e.append(...kids)
				return e
			}
			const before = document.activeElement
			const done = v => { dlg.remove(); before?.focus?.(); resolve(v) }
			const input = make('input', 'width:100%', { type: 'password', autocomplete: 'new-password', required: true })
			const form = make('form', 'display:grid;gap:12px;min-width:min(340px,80vw)', { onsubmit: e => { e.preventDefault(); done(input.value) } },
				make('label', 'display:grid;gap:8px;font-weight:bold', {}, title, input),
				make('div', 'display:flex;gap:8px;justify-content:flex-end', {},
					make('button', '', { type: 'button', textContent: tr('Cancel'), onclick: () => done(null) }),
					make('button', '', { type: 'submit', className: 'primary', textContent: tr('OK') })))
			const dlg = make('dialog', 'border:0;border-radius:var(--border-radius-large,12px);padding:20px;background:var(--color-main-background,#fff);color:var(--color-main-text,#222);box-shadow:0 8px 30px rgba(0,0,0,.3)',
				{ oncancel: e => { e.preventDefault(); done(null) } }, form)
			document.body.appendChild(dlg)
			dlg.showModal()
			input.focus()
		})
	}

	async function pdfTool(nodes, tool, label, ctx, chain) {
		const body = { tool, ...(chain ? { chain } : {}) }
		if (tool === 'protect' || tool === 'unlock') {
			body.password = await askPassword(tool === 'protect' ? tr('Password to open the PDF') : tr('Current password of the PDF'))
			if (body.password === null) return
		}
		// "Unisci" manda tutti i file insieme, gli altri strumenti fanno un lavoro per file
		for (const group of tool === 'merge' ? [nodes] : nodes.map(n => [n])) {
			const name = group.length > 1 ? tr('{count} files', { count: group.length }) : group[0].basename
			run(group[0], name, label, ctx, `${label}: “${name}”…`, '/pdf', { ...body, fileIds: group.map(n => n.fileid) })
		}
	}

	const isPdf = n => n && n.type === 'file' && (n.permissions & 1) && (n.mime === 'application/pdf' || extOf(n.basename) === 'pdf')
	const allPdf = ctx => !!ctx.nodes && ctx.nodes.length > 0 && ctx.nodes.every(isPdf)
	const PDF_ICON = '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24"><path fill="currentColor" d="M14 2H6a2 2 0 0 0-2 2v16a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V8l-6-6zm4 18H6V4h7v5h5v11zM8 12h8v2H8zm0 4h5v2H8z"/></svg>'
	const PARENT = 'universal_converter_pdf'
	register({
		id: PARENT,
		displayName: () => tr('PDF tools'),
		iconSvgInline: () => PDF_ICON,
		order: 31,
		enabled: allPdf,
		exec: async () => null,
		execBatch: async ctx => ctx.nodes.map(() => null),
	})
	const entry = (id, order, name, enabled, tool, chain) => register({
		id: `${PARENT}-${id}`,
		parent: PARENT,
		displayName: () => (chain ? tr('Chain: {name}', { name }) : name),
		iconSvgInline: () => PDF_ICON,
		order,
		enabled: ctx => allPdf(ctx) && enabled(ctx),
		exec: async ctx => { pdfTool(ctx.nodes, tool, name, ctx, chain); return null },
		execBatch: async ctx => { pdfTool(ctx.nodes, tool, name, ctx, chain); return ctx.nodes.map(() => null) },
	})
	const TOOLS = [
		['merge', 'merge', tr('Merge into one PDF')],
		['compress', 'compress', tr('Compress')],
		['compress-high', 'compress', tr('Compress a lot')],
		['ocr', 'ocr', tr('Make searchable (OCR)')],
		['numbers', 'stamp', tr('Number the pages')],
		['rotate', 'rotate', tr('Rotate 90°')],
		['protect', 'protect', tr('Protect with a password')],
		['unlock', 'unlock', tr('Remove the password')],
		['clean', 'metadata', tr('Remove hidden data')],
		['pdfa', 'pdfa', tr('Convert to PDF/A')],
		['repair', 'repair', tr('Repair')],
	]
	TOOLS.filter(t => has(t[1])).forEach(([id, , name], i) => entry(id, i, name, ctx => id !== 'merge' || ctx.nodes.length > 1, id))
	;(PDF.chains || []).forEach((c, i) => entry('chain-' + c.id, 100 + i, c.name, () => true, 'chain', c.id))
})()
