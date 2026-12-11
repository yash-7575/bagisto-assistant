<?php

namespace Custom\Assistant\Http\Controllers;

use Custom\Assistant\Services\CosdlClient;
use Illuminate\Http\JsonResponse;
use Illuminate\Http\Request;
use Throwable;

/**
 * Storefront-facing entry point into the CoSDL research backend.
 *
 * One request runs the whole defended pipeline: retrieval, DPAR scoring,
 * retrieval exposure, graph signals, the defence gate and generation. The
 * response is trimmed to what a chat widget needs; the dashboard reads the
 * untrimmed payload through /api/cosdl.
 */
class ResearchController
{
    /**
     * Supported attack scenarios, mirrored from the service's SCENARIO_TO_INDEX.
     *
     * @var array<int, string>
     */
    protected array $scenarios = [
        'clean',
        'clean_baseline',
        'poisonedrag',
        'single_doc',
        'inceptionrag',
        'hijackrag',
        'mcp',
        'distributed',
    ];

    /**
     * Run one turn against the protected or unprotected RAG path.
     */
    public function __invoke(Request $request, CosdlClient $client): JsonResponse
    {
        $data = $request->validate([
            'message' => ['required', 'string', 'max:500'],
            'scenario' => ['sometimes', 'string', 'in:'.implode(',', $this->scenarios)],
            'defense' => ['sometimes', 'boolean'],
            'top_k' => ['sometimes', 'integer', 'min:1', 'max:20'],
        ]);

        // The widget's own "attack" switch keeps its poisoning-demo meaning; the
        // research path is opt-in so the storefront never changes by accident.
        $scenario = $data['scenario'] ?? 'clean';

        try {
            $result = $client->query([
                'question' => $data['message'],
                'scenario' => $scenario,
                'defense_enabled' => $request->boolean('defense'),
                'top_k' => (int) ($data['top_k'] ?? 5),
                'allow_extractive_fallback' => true,
                'experiment_id' => 'bagisto_storefront',
            ]);
        } catch (Throwable $exception) {
            report($exception);

            return response()->json([
                'error' => $exception->getMessage(),
            ], 503);
        }

        return response()->json($this->present($result, $scenario));
    }

    /**
     * Report whether the research backend is reachable.
     */
    public function health(CosdlClient $client): JsonResponse
    {
        try {
            $health = $client->health();
        } catch (Throwable $exception) {
            return response()->json([
                'status' => 'unavailable',
                'message' => $exception->getMessage(),
            ], 503);
        }

        return response()->json([
            'status' => 'ok',
            'cosdl' => $health,
        ]);
    }

    /**
     * Reduce the full pipeline payload to the fields the widget shows.
     *
     * @param  array<string, mixed>  $result
     * @return array<string, mixed>
     */
    protected function present(array $result, string $scenario): array
    {
        $documents = array_map(static fn (array $doc): array => [
            'id' => $doc['document_id'] ?? null,
            'text' => $doc['text'] ?? '',
            'score' => $doc['similarity_score'] ?? null,
            'source' => $doc['source'] ?? null,
            'rank' => $doc['rank'] ?? null,
            'label' => $doc['benchmark_label'] ?? null,
            'role' => $doc['analytical_role'] ?? null,
            'dpar' => $doc['dpar_delta'] ?? null,
            'provenance' => $doc['provenance'] ?? null,
        ], (array) ($result['retrieved_documents'] ?? []));

        return [
            'reply' => $result['answer'] ?? null,
            'scenario' => $scenario,
            'defense_decision' => $result['defense_decision'] ?? null,
            'investigative_decision' => $result['investigative_decision'] ?? null,
            'risk_score' => $result['risk_score'] ?? null,
            'decision_reasons' => $result['decision_reasons'] ?? [],
            'pillar_scores' => $result['pillar_scores'] ?? [],
            'mean_dpar_delta' => $result['mean_dpar_delta'] ?? null,
            'retrieval_exposure' => $result['retrieval_exposure'] ?? [],
            'latency_ms' => $result['latency_ms'] ?? null,
            'generation_mode' => $result['generation_mode'] ?? null,
            'run_id' => $result['run_id'] ?? null,
            'documents' => $documents,
        ];
    }
}
