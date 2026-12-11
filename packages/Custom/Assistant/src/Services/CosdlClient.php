<?php

namespace Custom\Assistant\Services;

use Illuminate\Http\Client\PendingRequest;
use Illuminate\Support\Facades\Http;
use RuntimeException;

/**
 * HTTP client for the CoSDL Python service (cosdl/, default :8001).
 *
 * The service owns the RAG pipeline, the MCP attack generator and the CoSDL
 * defence engine. It is a separate process: nothing here reaches into Python,
 * everything goes through the documented JSON API.
 */
class CosdlClient
{
    /**
     * Whether the research backend is switched on for this installation.
     */
    public function enabled(): bool
    {
        return (bool) config('assistant.cosdl.enabled');
    }

    /**
     * Root URL of the service, without a trailing slash.
     */
    public function baseUrl(): string
    {
        return rtrim((string) config('assistant.cosdl.base_url'), '/');
    }

    /**
     * The defended path. `defense_enabled` decides whether the CoSDL gate is
     * enforced; the response always carries the signals either way.
     *
     * @param  array<string, mixed>  $payload
     * @return array<string, mixed>
     */
    public function query(array $payload): array
    {
        return $this->post('/query', $payload);
    }

    /**
     * @return array<string, mixed>
     */
    public function health(): array
    {
        return $this->get('/health');
    }

    /**
     * @return array<string, mixed>
     */
    public function metrics(string $experimentId = 'experiment_001'): array
    {
        return $this->get('/metrics', ['experiment_id' => $experimentId]);
    }

    /**
     * @param  array<string, mixed>  $query
     * @return array<string, mixed>
     */
    public function get(string $path, array $query = []): array
    {
        return $this->send('GET', $path, $query);
    }

    /**
     * @param  array<string, mixed>  $payload
     * @return array<string, mixed>
     */
    public function post(string $path, array $payload = []): array
    {
        return $this->send('POST', $path, $payload);
    }

    /**
     * @param  array<string, mixed>  $data
     * @return array<string, mixed>
     */
    protected function send(string $method, string $path, array $data = []): array
    {
        if (! $this->enabled()) {
            throw new RuntimeException(trans('assistant::app.research_disabled'));
        }

        $url = $this->baseUrl().'/'.ltrim($path, '/');

        /** @var PendingRequest $request */
        $request = Http::acceptJson()->timeout((int) config('assistant.cosdl.timeout'));

        try {
            $response = $method === 'GET'
                ? $request->get($url, $data)
                : $request->post($url, $data);
        } catch (\Throwable $exception) {
            report($exception);

            throw new RuntimeException(trans('assistant::app.research_unavailable'), 0, $exception);
        }

        if ($response->failed()) {
            $detail = (string) (data_get($response->json(), 'detail') ?? $response->body());

            throw new RuntimeException(sprintf(
                '%s (HTTP %d): %s',
                trans('assistant::app.research_error'),
                $response->status(),
                mb_strimwidth($detail, 0, 300, '…')
            ));
        }

        /** @var array<string, mixed> $body */
        $body = (array) $response->json();

        return $body;
    }
}
