import * as vscode from 'vscode';

const TOKEN_KEY = 'llmLocalizator.token';

function baseUrl(): string {
	const url = vscode.workspace.getConfiguration('llmLocalizator').get<string>('baseUrl', 'http://127.0.0.1:8770');
	return url.replace(/\/+$/, '');
}

// A check that finds problems answers HTTP 400 with a normal result, so go by the body, not the status.
function describe(status: number, text: string): string {
	try {
		const body = JSON.parse(text) as { summary?: string; lines?: string[]; data?: { byCheck?: Record<string, number> } };
		if (body.summary) {
			const checks = Object.entries(body.data?.byCheck ?? {}).map(([id, n]) => `${id}: ${n}`);
			return [body.summary, ...(body.lines ?? []), ...checks].join('\n');
		}
	} catch {
		// not JSON: show it as it is
	}
	return `HTTP ${status}: ${text}`;
}

const PROJECT_KEY = 'llmLocalizator.project';

function norm(name: string): string {
	return name.toLowerCase().replace(/[^a-z0-9]/g, '');
}

function samePath(a: string, b: string): boolean {
	const clean = (p: string) => p.split('\\').join('/').replace(/\/+$/, '').toLowerCase();
	return clean(a) === clean(b);
}

async function api(token: string, path: string, body?: unknown): Promise<any> {
	const res = await fetch(`${baseUrl()}${path}`, {
		method: body === undefined ? 'GET' : 'POST',
		headers: { 'Content-Type': 'application/json', 'X-LLM-Token': token },
		body: body === undefined ? undefined : JSON.stringify(body),
	});
	const text = await res.text();
	try {
		return JSON.parse(text);
	} catch {
		// An older server answers unknown routes with a page, not JSON: say so instead of failing silently.
		return { ok: false, error: `HTTP ${res.status} from ${path}${res.status === 404 ? ' (restart or update the server)' : ''}` };
	}
}

// Register the open folder as a new project: preview first, then ask, then write.
async function createProject(token: string, directory: string): Promise<string | undefined> {
	try {
		return await createProjectSteps(token, directory);
	} catch (e) {
		vscode.window.showErrorMessage(`Cannot reach the llm-localizator server at ${baseUrl()}: ${(e as Error).message}`);
		return undefined;
	}
}

async function createProjectSteps(token: string, directory: string): Promise<string | undefined> {
	const preview = await api(token, '/api/projects/add', { directory });
	if (!preview.ok) {
		vscode.window.showErrorMessage(`Cannot create a project here: ${preview.error ?? 'unknown error'}`);
		return undefined;
	}
	const how = preview.existing
		? 'It already has a .llm-localize.toml and will be registered as is.'
		: preview.scan_only
			? 'It has no message files yet; it will be set up to find hardcoded strings.'
			: `Found ${preview.catalog_format ?? 'message'} files; target languages: ${(preview.targets ?? []).join(', ') || 'none'}.`;
	const answer = await vscode.window.showInformationMessage(
		`Create project "${preview.name}" from ${preview.directory}? ${how}`, { modal: true }, 'Create');
	if (answer !== 'Create') {
		return undefined;
	}
	const done = await api(token, '/api/projects/add', { directory, confirm: true });
	if (!done.ok) {
		vscode.window.showErrorMessage(`Could not create the project: ${done.error ?? 'unknown error'}`);
		return undefined;
	}
	vscode.window.showInformationMessage(`Project "${done.registered}" created.`);
	return done.registered as string;
}

// The server can hold several projects. Match the open folder by its path; otherwise let the user pick or create one.
async function chooseProject(ctx: vscode.ExtensionContext, token: string, force = false): Promise<string | undefined> {
	const saved = ctx.workspaceState.get<string>(PROJECT_KEY);
	if (saved && !force) {
		return saved;
	}
	let rows: { name: string; root?: string | null }[] = [];
	let fallback: string | undefined;
	try {
		const body = await api(token, '/api/projects');
		rows = body.projects ?? [];
		fallback = body.default;
	} catch {
		return undefined; // server problems are reported by the operation itself
	}
	const folder = vscode.workspace.workspaceFolders?.[0];
	let chosen: string | undefined;
	if (folder && !force) {
		chosen = rows.find((r) => r.root && samePath(r.root, folder.uri.fsPath))?.name
			?? rows.find((r) => norm(r.name) === norm(folder.name))?.name;
	}
	if (!chosen) {
		const create = '$(add) Create a project from this folder';
		const items = [...(folder ? [create] : []), ...rows.map((r) => r.name)];
		const pick = await vscode.window.showQuickPick(items, {
			placeHolder: folder ? `No project matches ${folder.name}. Pick one or create it.` : 'Pick a project',
		});
		if (pick === create && folder) {
			// A failed or cancelled create stops here: falling back to the default project would scan the wrong one.
			return await createProject(token, folder.uri.fsPath).then(async (name) => {
				if (name) {
					await ctx.workspaceState.update(PROJECT_KEY, name);
				}
				return name;
			});
		}
		chosen = pick ?? (force ? undefined : fallback);
	}
	if (chosen) {
		await ctx.workspaceState.update(PROJECT_KEY, chosen);
	}
	return chosen;
}

async function runOp(ctx: vscode.ExtensionContext, out: vscode.OutputChannel, command: string): Promise<void> {
	const token = await ctx.secrets.get(TOKEN_KEY);
	if (!token) {
		vscode.window.showWarningMessage('Set the session token first (LLM Localizator: Set Session Token).');
		return;
	}
	const project = await chooseProject(ctx, token);
	out.show(true);
	out.appendLine(`> ${command}${project ? ` (project: ${project})` : ''}`);
	try {
		const res = await fetch(`${baseUrl()}/api/ops/${command}`, {
			method: 'POST',
			headers: { 'Content-Type': 'application/json', 'X-LLM-Token': token },
			body: JSON.stringify(project ? { project } : {}),
		});
		out.appendLine(describe(res.status, await res.text()));
	} catch (err) {
		out.appendLine(`Cannot reach ${baseUrl()}. Is "llm-localizator web" running? (${String(err)})`);
	}
}

interface Hit {
	file: string;
	line: number;
	text: string;
	confidence?: string;
}

type Node = { kind: 'file'; file: string; hits: Hit[] } | { kind: 'hit'; hit: Hit };

// A report of hardcoded strings grouped by file. Clicking a row opens the file at that line with the text selected,
// so the fix is a normal manual edit in the editor.
class HardcodedView implements vscode.TreeDataProvider<Node> {
	private readonly changed = new vscode.EventEmitter<void>();
	readonly onDidChangeTreeData = this.changed.event;
	hits: Hit[] = [];
	current = -1;
	message = 'Run "LLM Localizator: Hardcoded Strings" to scan.';

	set(hits: Hit[], message: string): void {
		this.hits = [...hits].sort((x, y) => x.file.localeCompare(y.file) || x.line - y.line);
		this.current = -1;
		this.message = message;
		this.changed.fire();
	}

	getChildren(node?: Node): Node[] {
		if (node?.kind === 'file') {
			return node.hits.map((hit) => ({ kind: 'hit' as const, hit }));
		}
		const byFile = new Map<string, Hit[]>();
		for (const hit of this.hits) {
			byFile.set(hit.file, [...(byFile.get(hit.file) ?? []), hit]);
		}
		return [...byFile.entries()].sort().map(([file, hits]) => ({ kind: 'file' as const, file, hits }));
	}

	getTreeItem(node: Node): vscode.TreeItem {
		if (node.kind === 'file') {
			const item = new vscode.TreeItem(node.file, vscode.TreeItemCollapsibleState.Expanded);
			item.description = `${node.hits.length}`;
			return item;
		}
		const { hit } = node;
		const item = new vscode.TreeItem(hit.text, vscode.TreeItemCollapsibleState.None);
		item.description = `line ${hit.line}${hit.confidence ? ` · ${hit.confidence}` : ''}`;
		item.tooltip = `${hit.file}:${hit.line}\n${hit.text}`;
		item.command = { command: 'llmLocalizator.openHit', title: 'Open', arguments: [hit] };
		return item;
	}
}

async function resolveFile(rel: string): Promise<vscode.Uri | undefined> {
	for (const folder of vscode.workspace.workspaceFolders ?? []) {
		const uri = vscode.Uri.joinPath(folder.uri, rel);
		try {
			await vscode.workspace.fs.stat(uri);
			return uri;
		} catch {
			// not under this folder
		}
	}
	const found = await vscode.workspace.findFiles(`**/${rel}`, '**/node_modules/**', 1);
	return found[0];
}

async function openHit(hit: Hit): Promise<void> {
	const uri = await resolveFile(hit.file);
	if (!uri) {
		vscode.window.showWarningMessage(`Cannot find ${hit.file}. Open the project folder in VS Code.`);
		return;
	}
	const doc = await vscode.workspace.openTextDocument(uri);
	const editor = await vscode.window.showTextDocument(doc, { preview: false });
	const row = Math.max(0, Math.min(hit.line - 1, doc.lineCount - 1));
	const col = doc.lineAt(row).text.indexOf(hit.text);
	const range = col >= 0
		? new vscode.Range(row, col, row, col + hit.text.length)
		: new vscode.Range(row, 0, row, doc.lineAt(row).text.length);
	editor.selection = new vscode.Selection(range.start, range.end);
	editor.revealRange(range, vscode.TextEditorRevealType.InCenter);
}

function step(view: HardcodedView, dir: number): Thenable<void> | void {
	const n = view.hits.length;
	if (!n) {
		vscode.window.showInformationMessage('No hardcoded strings. Run "LLM Localizator: Hardcoded Strings" first.');
		return;
	}
	view.current = view.current < 0 ? (dir > 0 ? 0 : n - 1) : (view.current + dir + n) % n;
	return openHit(view.hits[view.current]);
}

async function scanHardcoded(ctx: vscode.ExtensionContext, view: HardcodedView): Promise<void> {
	const token = await ctx.secrets.get(TOKEN_KEY);
	if (!token) {
		vscode.window.showWarningMessage('Set the session token first (LLM Localizator: Set Session Token).');
		return;
	}
	const project = await chooseProject(ctx, token);
	try {
		const res = await fetch(`${baseUrl()}/api/ops/agent-hardcoded`, {
			method: 'POST',
			headers: { 'Content-Type': 'application/json', 'X-LLM-Token': token },
			body: JSON.stringify({ fmt: 'json', ...(project ? { project } : {}) }),
		});
		const body = (await res.json()) as { summary?: string; data?: { hits?: Hit[] } };
		view.set(body.data?.hits ?? [], body.summary ?? `HTTP ${res.status}`);
		vscode.window.showInformationMessage(body.summary ?? `HTTP ${res.status}`);
	} catch (err) {
		vscode.window.showErrorMessage(`Cannot reach ${baseUrl()}. Is "llm-localizator web" running? (${String(err)})`);
	}
	await vscode.commands.executeCommand('llmLocalizator.hardcodedView.focus');
}

export function activate(ctx: vscode.ExtensionContext): void {
	const out = vscode.window.createOutputChannel('LLM Localizator');
	const view = new HardcodedView();
	const tree = vscode.window.createTreeView('llmLocalizator.hardcodedView', { treeDataProvider: view });
	ctx.subscriptions.push(
		tree,
		vscode.commands.registerCommand('llmLocalizator.hardcoded', () => scanHardcoded(ctx, view)),
		vscode.commands.registerCommand('llmLocalizator.openHit', (hit: Hit) => {
			view.current = view.hits.indexOf(hit);
			return openHit(hit);
		}),
		vscode.commands.registerCommand('llmLocalizator.selectProject', async () => {
			const token = await ctx.secrets.get(TOKEN_KEY);
			const project = token ? await chooseProject(ctx, token, true) : undefined;
			vscode.window.showInformationMessage(project ? `Project: ${project}` : 'Set the session token first.');
		}),
		vscode.commands.registerCommand('llmLocalizator.nextHit', () => step(view, 1)),
		vscode.commands.registerCommand('llmLocalizator.prevHit', () => step(view, -1)),
	);
	const op = (id: string, command: string) =>
		ctx.subscriptions.push(vscode.commands.registerCommand(id, () => runOp(ctx, out, command)));
	op('llmLocalizator.status', 'status');
	op('llmLocalizator.validate', 'validate');
	ctx.subscriptions.push(
		out,
		vscode.commands.registerCommand('llmLocalizator.openReview', () => vscode.env.openExternal(vscode.Uri.parse(baseUrl()))),
		vscode.commands.registerCommand('llmLocalizator.setToken', async () => {
			const token = await vscode.window.showInputBox({ prompt: 'Token printed by "llm-localizator web"', password: true });
			if (token) {
				await ctx.secrets.store(TOKEN_KEY, token);
			}
		}),
	);
}

export function deactivate(): void {}
