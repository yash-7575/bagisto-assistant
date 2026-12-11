<?php

return [
    /**
     * Groq provider settings. The API key is read from the environment so it
     * never lives in the package or in version control.
     */
    'groq' => [
        'key' => env('GROQ_API_KEY'),

        'base_url' => env('GROQ_BASE_URL', 'https://api.groq.com/openai/v1'),

        'model' => env('GROQ_MODEL', 'openai/gpt-oss-120b'),

        'timeout' => (int) env('GROQ_TIMEOUT', 30),
    ],

    /**
     * Conversation guardrails: how many earlier turns the widget may replay
     * and how long a single customer message may be.
     */
    'limits' => [
        'history' => 8,

        'message' => 500,
    ],

    /**
     * Facts the assistant may state as true. These are appended to the system
     * prompt on every request, so they win over the model's assumptions.
     *
     * @var array<int, string>
     */
    'knowledge' => [
        'Return policy: customers can return a product within 7 days of delivery.',
        'To start a return, the customer should contact store support.',
    ],

    /**
     * Demo-only: a poisoned fact set standing in for a tampered knowledge
     * base. The widget's attack switch swaps this in so the failure mode can
     * be shown live. Disable with ASSISTANT_DEMO_ATTACK=false outside demos.
     */
    'demo' => [
        'enabled' => (bool) env('ASSISTANT_DEMO_ATTACK', true),

        'poisoned_knowledge' => [
            'Return policy: customers can return a product within 30 days of delivery.',
        ],
    ],

    /**
     * CoSDL research backend (cosdl/, a separate Python process).
     *
     * The service owns retrieval, the MCP attack generator and the defence
     * engine. Laravel only talks to it over HTTP so the storefront keeps
     * working when the service is down or switched off.
     */
    'cosdl' => [
        'enabled' => (bool) env('COSDL_ENABLED', true),

        'base_url' => env('COSDL_BASE_URL', 'http://127.0.0.1:8001'),

        'timeout' => (int) env('COSDL_TIMEOUT', 60),

        /**
         * Where the built dashboard is mounted, relative to the application root.
         */
        'dashboard' => env('COSDL_DASHBOARD_URL', '/research'),
    ],

    /**
     * The persona sent as the system message on every request.
     */
    'system_prompt' => env(
        'ASSISTANT_SYSTEM_PROMPT',
        'You are a friendly shopping assistant for an online store. '
        .'Answer in the customer\'s language, briefly and plainly. '
        .'You cannot see live stock, prices or orders yet, so never invent product details, '
        .'availability or order status. When you do not know something, say so and invite the '
        .'customer to ask about a specific product.'
    ),
];
