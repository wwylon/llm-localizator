import * as vscode from 'vscode';

const TOKEN_KEY = 'llmLocalizator.token';

function baseUrl(): string {
	const url = vscode.workspace.getConfiguration('llmLocalizator').get<string>('baseUrl', 'http://127.0.0.1:8770');
	return url.replace(/\/+$/, '');
}

async function runOp(ctx: vscode.ExtensionContext, out: vscode.OutputChannel, command: string): Promise<void> {
	const token = await ctx.secrets.get(TOKEN_KEY);
	if (!token) {
		vscode.window.showWarningMessage('Set the session token first (LLM Localizator: Set Session Token).');
		return;
	}
	out.show(true);
	out.appendLine(`> ${command}`);
	try {
		const res = await fetch(`${baseUrl()}/api/ops/${command}`, {
			method: 'POST',
			headers: { 'Content-Type': 'application/json', 'X-LLM-Token': token },
			body: '{}',
		});
		const text = await res.text();
		out.appendLine(res.ok ? text : `HTTP ${res.status}: ${text}`);
	} catch (err) {
		out.appendLine(`Cannot reach ${baseUrl()}. Is "llm-localizator web" running? (${String(err)})`);
	}
}

export function activate(ctx: vscode.ExtensionContext): void {
	const out = vscode.window.createOutputChannel('LLM Localizator');
	const op = (id: string, command: string) =>
		ctx.subscriptions.push(vscode.commands.registerCommand(id, () => runOp(ctx, out, command)));
	op('llmLocalizator.status', 'status');
	op('llmLocalizator.validate', 'validate');
	op('llmLocalizator.checkKeys', 'check-keys');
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
