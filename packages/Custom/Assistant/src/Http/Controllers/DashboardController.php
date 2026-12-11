<?php

namespace Custom\Assistant\Http\Controllers;

use Illuminate\Http\JsonResponse;
use Symfony\Component\HttpFoundation\BinaryFileResponse;

/**
 * Serves the built CoSDL security dashboard.
 *
 * The dashboard is a Vite SPA built from cosdl/frontend. `npm run build` there
 * writes into public/research-app, and this route hands back its index file.
 * The assets are served from a different path than this route so that the
 * built directory cannot shadow `/research` in the web server. The SPA then
 * talks to /api/cosdl/*, which the proxy controller forwards to the Python
 * service, so the whole platform stays on one origin.
 */
class DashboardController
{
    public function __invoke(): BinaryFileResponse|JsonResponse
    {
        $index = public_path('research-app/index.html');

        if (! is_file($index)) {
            return response()->json([
                'message' => trans('assistant::app.research_not_built'),
                'build' => 'cd cosdl/frontend && npm install && npm run build',
                'dev' => 'cd cosdl/frontend && npm run dev  (http://127.0.0.1:5173)',
                'api' => '/research/health',
            ], 404);
        }

        return response()->file($index);
    }
}
