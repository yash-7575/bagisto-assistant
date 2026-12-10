<?php

namespace Custom\Assistant\Services;

use Illuminate\Support\Facades\Http;
use Illuminate\Support\Facades\Log;
use RuntimeException;

class GroqClient
{
    /**
     * Send a conversation to Groq and return the assistant reply.
     *
     * @param  array<int, array{role: string, content: string}>  $messages
     *
     * @throws \RuntimeException
     */
    public function chat(array $messages): string
    {
        $key = config('assistant.groq.key');

        if (empty($key)) {
            throw new RuntimeException('Assistant is not configured: missing Groq API key.');
        }

        $response = Http::withToken($key)
            ->acceptJson()
            ->timeout((int) config('assistant.groq.timeout'))
            ->post(rtrim((string) config('assistant.groq.base_url'), '/').'/chat/completions', [
                'model'       => config('assistant.groq.model'),
                'messages'    => $messages,
                'temperature' => 0.6,
                'max_tokens'  => 400,
            ]);

        if ($response->failed()) {
            Log::error('Groq request failed.', [
                'status' => $response->status(),
                'body'   => $response->json('error.message') ?? $response->body(),
            ]);

            throw new RuntimeException('Groq request failed with status '.$response->status().'.');
        }

        $reply = trim((string) data_get($response->json(), 'choices.0.message.content'));

        if ($reply === '') {
            throw new RuntimeException('Groq returned an empty reply.');
        }

        return $reply;
    }
}
