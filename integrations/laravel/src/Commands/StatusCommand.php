<?php

namespace LlmLocalizator\Laravel\Commands;

use Illuminate\Console\Command;

class StatusCommand extends Command
{
    use RunsLlmLocalizator;

    protected $signature = 'llm:status {--json : Machine-readable output}';

    protected $description = 'Translation coverage of lang/ per language';

    public function handle(): int
    {
        return $this->runLlm(array_merge(['status'], $this->option('json') ? ['--format', 'json'] : []));
    }
}
