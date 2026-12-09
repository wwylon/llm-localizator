import type {
	IDataObject,
	IExecuteFunctions,
	INodeExecutionData,
	INodeType,
	INodeTypeDescription,
} from 'n8n-workflow';
import { NodeOperationError } from 'n8n-workflow';

export class LlmLocalizator implements INodeType {
	description: INodeTypeDescription = {
		displayName: 'LLM Localizator',
		name: 'llmLocalizator',
		icon: 'fa:globe',
		group: ['transform'],
		version: 1,
		subtitle: '={{$parameter["operation"]}}',
		description: 'Run localization checks and read or push strings on a local llm-localizator server',
		defaults: { name: 'LLM Localizator' },
		inputs: ['main'],
		outputs: ['main'],
		credentials: [{ name: 'llmLocalizatorApi', required: true }],
		properties: [
			{
				displayName: 'Operation',
				name: 'operation',
				type: 'options',
				noDataExpression: true,
				default: 'runOp',
				options: [
					{ name: 'Run Operation', value: 'runOp', description: 'POST /api/ops/<command> (status, validate, ...)', action: 'Run an operation' },
					{ name: 'Push Strings', value: 'pushStrings', description: 'Add or update source strings; marks translations stale, never translates', action: 'Push source strings' },
					{ name: 'Get Bundle', value: 'getBundle', description: 'Read the current catalogue for a locale and namespace', action: 'Get a bundle' },
				],
			},
			{
				displayName: 'Command',
				name: 'command',
				type: 'string',
				default: 'status',
				displayOptions: { show: { operation: ['runOp'] } },
				description: 'A server operation, e.g. status or validate. A validation with findings returns ok: false.',
			},
			{
				displayName: 'Options (JSON)',
				name: 'body',
				type: 'json',
				default: '{}',
				displayOptions: { show: { operation: ['runOp'] } },
				description: 'Request body; matches the command flags',
			},
			{
				displayName: 'Namespace',
				name: 'namespace',
				type: 'string',
				default: '',
				description: 'The catalogue file name without .json. For Get Bundle, empty means all namespaces.',
				displayOptions: { show: { operation: ['pushStrings', 'getBundle'] } },
			},
			{
				displayName: 'Strings (JSON)',
				name: 'strings',
				type: 'json',
				default: '{}',
				displayOptions: { show: { operation: ['pushStrings'] } },
				description: 'Object of key to source text',
			},
			{
				displayName: 'Locale',
				name: 'locale',
				type: 'string',
				default: '',
				required: true,
				displayOptions: { show: { operation: ['getBundle'] } },
			},
		],
	};

	async execute(this: IExecuteFunctions): Promise<INodeExecutionData[][]> {
		const creds = await this.getCredentials('llmLocalizatorApi');
		const base = String(creds.baseUrl).replace(/\/+$/, '');
		const headers = { 'X-LLM-Token': String(creds.token), 'Content-Type': 'application/json' };
		const out: INodeExecutionData[] = [];
		const asObject = (value: unknown, i: number, label: string): IDataObject => {
			const parsed = typeof value === 'string' ? JSON.parse(value || '{}') : value;
			if (parsed === null || typeof parsed !== 'object' || Array.isArray(parsed)) {
				throw new NodeOperationError(this.getNode(), `${label} must be a JSON object`, { itemIndex: i });
			}
			return parsed as IDataObject;
		};

		for (let i = 0; i < this.getInputData().length; i++) {
			const operation = this.getNodeParameter('operation', i) as string;
			let response: unknown;
			if (operation === 'runOp') {
				const command = this.getNodeParameter('command', i) as string;
				if (!/^[a-z][a-z0-9-]*$/.test(command)) {
					throw new NodeOperationError(this.getNode(), 'Command must be a plain CLI command name', { itemIndex: i });
				}
				const body = asObject(this.getNodeParameter('body', i), i, 'Options');
				// A check that finds problems answers HTTP 400 with a normal result: pass that on (with ok: false)
				// and fail the step only when the operation itself did not run.
				const full = (await this.helpers.httpRequest({
					method: 'POST', url: `${base}/api/ops/${command}`, headers, body, json: true,
					returnFullResponse: true, ignoreHttpStatusErrors: true,
				})) as { statusCode: number; body: IDataObject };
				const result = full.body;
				const ran = typeof result === 'object' && result !== null && 'exit_code' in result && !result.error;
				if (full.statusCode >= 300 && !ran) {
					const reason = (result as IDataObject | null)?.error ?? (result as IDataObject | null)?.summary ?? '';
					throw new NodeOperationError(this.getNode(), `HTTP ${full.statusCode}: ${String(reason)}`, { itemIndex: i });
				}
				response = result;
			} else if (operation === 'pushStrings') {
				const namespace = this.getNodeParameter('namespace', i) as string;
				const strings = asObject(this.getNodeParameter('strings', i), i, 'Strings');
				response = await this.helpers.httpRequest({ method: 'POST', url: `${base}/api/push-strings`, headers, body: { namespace, strings }, json: true });
			} else {
				const qs = { locale: this.getNodeParameter('locale', i) as string, namespace: this.getNodeParameter('namespace', i) as string };
				response = await this.helpers.httpRequest({ method: 'GET', url: `${base}/api/bundle`, headers, qs, json: true });
			}
			out.push({ json: response as IDataObject, pairedItem: { item: i } });
		}
		return [out];
	}
}
