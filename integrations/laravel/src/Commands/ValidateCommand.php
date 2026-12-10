<?php

namespace LlmLocalizator\Laravel\Commands;

use Illuminate\Console\Command;

class ValidateCommand extends Command
{
    use RunsLlmLocalizator;

    protected $signature = 'llm:validate {--locale=* : Only these languages} {--unused : Also list keys no code uses}';

    protected $description = 'Check translations for broken placeholders, plural forms and markup';

    public function handle(): int
    {
        return $this->runLlm(array_merge(['validate'], $this->localeArgs(), $this->option('unused') ? ['--unused'] : []));
    }
}
