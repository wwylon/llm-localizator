<?php

namespace LlmLocalizator\Laravel\Commands;

use Illuminate\Support\Facades\Process;

/**
 * Runs the llm-localizator CLI in the application folder and streams its output.
 * Arguments go as an array, never through a shell string.
 */
trait RunsLlmLocalizator
{
    /** @param list<string> $args */
    protected function runLlm(array $args): int
    {
        $command = array_merge([(string) config('llm-localizator.binary', 'llm-localizator')], $args);

        $result = Process::path(base_path())
            ->timeout((int) config('llm-localizator.timeout', 3600))
            ->run($command, function (string $type, string $output) {
                $this->output->write($output);
            });

        if ($result->exitCode() === 127 || str_contains($result->errorOutput(), 'not found')) {
            $this->error('llm-localizator was not found. Install it with: pipx install llm_localizator');
        }

        return $result->exitCode() ?? 1;
    }

    /** @return list<string> */
    protected function localeArgs(): array
    {
        $out = [];
        foreach ((array) $this->option('locale') as $locale) {
            $out[] = '--locale';
            $out[] = (string) $locale;
        }
        return $out;
    }
}
