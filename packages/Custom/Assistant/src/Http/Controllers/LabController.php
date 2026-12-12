<?php

namespace Custom\Assistant\Http\Controllers;

use Illuminate\Contracts\View\View;

/**
 * The two demonstration surfaces either side of the defence.
 *
 * `/attack` runs the pipeline with CoSDL disabled, so the poisoned corpus
 * reaches the generator exactly as it would on an unprotected RAG site.
 * `/defense` runs the same query with CoSDL enabled. Both call the existing
 * `research/query` endpoint; nothing about the pipeline changes here.
 */
class LabController
{
    /**
     * Unprotected view: the attacker's outcome.
     */
    public function attack(): View
    {
        return view('assistant::lab', [
            'mode' => 'attack',
            'defense' => false,
        ]);
    }

    /**
     * Protected view: the defended outcome.
     */
    public function defense(): View
    {
        return view('assistant::lab', [
            'mode' => 'defense',
            'defense' => true,
        ]);
    }
}
