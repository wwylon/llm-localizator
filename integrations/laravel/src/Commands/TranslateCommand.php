<?php

namespace LlmLocalizator\Laravel\Commands;

use Illuminate\Console\Command;

class TranslateCommand extends Command
{
    use RunsLlmLocalizator;

    protected $signature = 'llm:translate {--locale=* : Only these languages} {--dry-run : Show what would be translated}';

    protected $description = 'Translate missing and changed strings in lang/ with the configured model';

    public function handle(): int
    {
        $locales = array_map('strval', (array) $this->option('locale'));
        return $this->runLlm(array_merge(
            ['translate'],
            $locales ? ['--locales', implode(',', $locales)] : [],
            $this->option('dry-run') ? ['--dry-run'] : [],
        ));
    }
}
