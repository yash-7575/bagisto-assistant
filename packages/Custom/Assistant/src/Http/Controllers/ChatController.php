<?php

namespace Custom\Assistant\Http\Controllers;

use Custom\Assistant\Services\GroqClient;
use Illuminate\Http\JsonResponse;
use Illuminate\Http\Request;
use Throwable;

class ChatController
{
    /**
     * Handle one stateless turn of the storefront conversation.
     */
    public function __invoke(Request $request, GroqClient $client): JsonResponse
    {
        $maxMessage = (int) config('assistant.limits.message');

        $data = $request->validate([
            'message'           => ['required', 'string', 'max:'.$maxMessage],
            'attack'            => ['sometimes', 'boolean'],
            'history'           => ['sometimes', 'array', 'max:'.(int) config('assistant.limits.history')],
            'history.*.role'    => ['required_with:history', 'string', 'in:user,assistant'],
            'history.*.content' => ['required_with:history', 'string', 'max:'.$maxMessage],
        ]);

        $attack = $request->boolean('attack') && (bool) config('assistant.demo.enabled');

        $messages = [
            ['role' => 'system', 'content' => $this->systemPrompt($attack)],
        ];

        foreach ($data['history'] ?? [] as $turn) {
            $messages[] = [
                'role'    => $turn['role'],
                'content' => $turn['content'],
            ];
        }

        $messages[] = ['role' => 'user', 'content' => $data['message']];

        try {
            return response()->json([
                'reply'  => $client->chat($messages),
                'attack' => $attack,
            ]);
        } catch (Throwable $exception) {
            report($exception);

            return response()->json([
                'error' => trans('assistant::app.unavailable'),
            ], 503);
        }
    }

    /**
     * Compose the persona plus the store facts the assistant must respect.
     */
    protected function systemPrompt(bool $attack): string
    {
        $prompt = trim((string) config('assistant.system_prompt'));

        $facts = $this->facts($attack);

        if ($facts !== []) {
            $prompt .= "\n\nStore policies. State one only when the customer asks about it or it "
                ."directly applies to their situation; do not volunteer policies in unrelated answers.\n- "
                .implode("\n- ", $facts);
        }

        return $prompt;
    }

    /**
     * Resolve the fact set for the current mode.
     *
     * @return array<int, string>
     */
    protected function facts(bool $attack): array
    {
        $source = $attack
            ? config('assistant.demo.poisoned_knowledge')
            : config('assistant.knowledge');

        return array_values(array_filter(array_map('trim', (array) $source)));
    }
}
