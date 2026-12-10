<?php

namespace Custom\Assistant\Http\Controllers;

use Illuminate\Http\JsonResponse;

class HealthController
{
    /**
     * Report that the custom package is wired into the application.
     */
    public function __invoke(): JsonResponse
    {
        return response()->json([
            'package' => 'custom/assistant',
            'status'  => 'ok',
            'message' => trans('assistant::app.health'),
            'bagisto' => core()->version(),
        ]);
    }
}
