<?php

namespace LlmLocalizator\Laravel\Commands;

use Illuminate\Console\Command;

/** `php artisan llm <any llm-localizator arguments>`, for everything without its own command. */
class LlmCommand extends Command
{
    use RunsLlmLocalizator;

    protected $signature = 'llm {args?* : Arguments passed to llm-localizator, e.g. "init --framework laravel"}';

    protected $description = 'Run any llm-localizator command in this application';

    public function handle(): int
    {
        return $this->runLlm(array_map('strval', (array) $this->argument('args')));
    }
}
