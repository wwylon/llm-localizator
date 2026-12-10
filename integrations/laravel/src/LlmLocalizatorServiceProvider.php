<?php

namespace LlmLocalizator\Laravel;

use Illuminate\Support\ServiceProvider;

class LlmLocalizatorServiceProvider extends ServiceProvider
{
    public function register(): void
    {
        $this->mergeConfigFrom(__DIR__ . '/../config/llm-localizator.php', 'llm-localizator');
    }

    public function boot(): void
    {
        if ($this->app->runningInConsole()) {
            $this->publishes([
                __DIR__ . '/../config/llm-localizator.php' => config_path('llm-localizator.php'),
            ], 'llm-localizator-config');

            $this->commands([
                Commands\LlmCommand::class,
                Commands\StatusCommand::class,
                Commands\ValidateCommand::class,
                Commands\TranslateCommand::class,
            ]);
        }
    }
}
