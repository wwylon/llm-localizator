import type { ICredentialType, INodeProperties } from 'n8n-workflow';

export class LlmLocalizatorApi implements ICredentialType {
	name = 'llmLocalizatorApi';
	displayName = 'LLM Localizator API';
	documentationUrl = 'https://github.com/wwylon/llm-localizator/blob/main/docs/web.md';
	properties: INodeProperties[] = [
		{
			displayName: 'Base URL',
			name: 'baseUrl',
			type: 'string',
			default: 'http://127.0.0.1:8770',
			description: 'The review server started with "llm-localizator web". It listens on loopback only.',
		},
		{
			displayName: 'Session Token',
			name: 'token',
			type: 'string',
			typeOptions: { password: true },
			default: '',
			description: 'The startup token printed by "llm-localizator web" (also in {state}/web.token)',
		},
	];
}
