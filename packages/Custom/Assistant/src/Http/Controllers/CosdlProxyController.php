<?php

namespace Custom\Assistant\Http\Controllers;

use Illuminate\Http\Request;
use Illuminate\Support\Facades\Http;
use Symfony\Component\HttpFoundation\Response;

/**
 * Single-origin passthrough for the security dashboard.
 *
 * The dashboard calls /api/cosdl/<path> and this controller forwards the call
 * to the CoSDL service, preserving method, body, query string and status code.
 * That keeps the browser on one origin and means the service URL never has to
 * be baked into a built asset.
 */
class CosdlProxyController
{
    /**
     * Paths the dashboard is allowed to reach.
     *
     * @var array<int, string>
     */
    protected array $allowed = [
        'health',
        'query',
        'analyze',
        'metrics',
        'export',
        'scenarios',
        'generate-attack',
        'mcp/cases',
        'mcp/validate',
        'graph',
        'graph/ingest',
        'logs/exposure',
        'dpar/benchmark',
    ];

    public function __invoke(Request $request, ?string $path = null): Response
    {
        if (! (bool) config('assistant.cosdl.enabled')) {
            return response()->json(['detail' => trans('assistant::app.research_disabled')], 503);
        }

        $path = trim((string) $path, '/');

        if ($path === '' || ! in_array($path, $this->allowed, true)) {
            return response()->json(['detail' => 'Unknown CoSDL endpoint.'], 404);
        }

        $url = rtrim((string) config('assistant.cosdl.base_url'), '/').'/'.$path;

        if (($query = $request->getQueryString()) !== '') {
            $url .= '?'.$query;
        }

        $method = strtoupper($request->method());

        $pending = Http::timeout((int) config('assistant.cosdl.timeout'))
            ->acceptJson()
            ->withHeaders(['Accept' => 'application/json']);

        try {
            $response = $method === 'GET'
                ? $pending->get($url)
                : $pending->withBody($request->getContent(), 'application/json')->send($method, $url);
        } catch (\Throwable $exception) {
            report($exception);

            return response()->json(['detail' => trans('assistant::app.research_unavailable')], 503);
        }

        return response($response->body(), $response->status())
            ->header('Content-Type', $response->header('Content-Type') ?: 'application/json');
    }
}
