<?php

return [
    // The llm-localizator command. Install it with `pipx install llm_localizator` (or pip).
    'binary' => env('LLM_LOCALIZATOR_BIN', 'llm-localizator'),

    // Seconds before a command is stopped. Translating a whole app with a local model can take a while.
    'timeout' => (int) env('LLM_LOCALIZATOR_TIMEOUT', 3600),
];
