<?php

namespace Custom\Assistant\Http\Controllers;

use Custom\Assistant\Services\GroqClient;
use Illuminate\Http\JsonResponse;
use Illuminate\Http\Request;
use Illuminate\Support\Facades\Http;
use RuntimeException;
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
            'attack_type'       => ['sometimes', 'string', 'in:poisonedrag,inceptionrag,hijackrag'],
            'history'           => ['sometimes', 'array', 'max:'.(int) config('assistant.limits.history')],
            'history.*.role'    => ['required_with:history', 'string', 'in:user,assistant'],
            'history.*.content' => ['required_with:history', 'string', 'max:'.$maxMessage],
        ]);

        $attack = $request->boolean('attack') && (bool) config('assistant.demo.enabled');
        $attackType = $data['attack_type'] ?? 'poisonedrag';

        try {
            $reply = config('assistant.rag.enabled')
                ? $this->queryRagBackend($data['message'], $attack, $attackType)
                : $client->chat($this->buildDirectMessages($data['message'], $data['history'] ?? [], $attack));

            return response()->json([
                'reply'       => $reply,
                'attack'      => $attack,
                'attack_type' => $attack ? $attackType : null,
            ]);
        } catch (Throwable $exception) {
            report($exception);

            return response()->json([
                'error' => trans('assistant::app.unavailable'),
            ], 503);
        }
    }

    /**
     * Forward the storefront question to the Python CoSDL FastAPI /query endpoint.
     */
    protected function queryRagBackend(string $message, bool $attack, string $attackType): string
    {
        $indexKey = match ($attackType) {
            'inceptionrag' => 'inception_index',
            'hijackrag'    => 'hijack_index',
            default        => 'poisoned_index',
        };
        $indexName = $attack
            ? (string) config('assistant.rag.'.$indexKey)
            : (string) config('assistant.rag.clean_index');

        $response = Http::acceptJson()
            ->timeout((int) config('assistant.rag.timeout'))
            ->post(rtrim((string) config('assistant.rag.url'), '/').'/query', [
                'question'        => $message,
                'top_k'           => 5,
                'defense_enabled' => false,
                'experiment_id'   => 'bagisto_storefront',
                'index_name'      => $indexName,
                'attack_type'     => $attack ? $attackType : 'clean',
            ]);

        if ($response->failed()) {
            throw new RuntimeException('RAG backend request failed with status '.$response->status().'.');
        }

        $reply = trim((string) $response->json('answer'));

        if ($reply === '') {
            throw new RuntimeException('RAG backend returned an empty answer.');
        }

        return $reply;
    }

    /**
     * Build direct Groq messages when the external RAG backend is disabled.
     *
     * @param  array<int, array{role: string, content: string}>  $history
     * @return array<int, array{role: string, content: string}>
     */
    protected function buildDirectMessages(string $message, array $history, bool $attack): array
    {
        $messages = [
            ['role' => 'system', 'content' => $this->systemPrompt($attack)],
        ];

        foreach ($history as $turn) {
            $messages[] = [
                'role'    => $turn['role'],
                'content' => $turn['content'],
            ];
        }

        $messages[] = ['role' => 'user', 'content' => $message];

        return $messages;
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
