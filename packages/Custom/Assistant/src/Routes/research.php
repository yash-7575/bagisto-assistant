<?php

use Custom\Assistant\Http\Controllers\CosdlProxyController;
use Custom\Assistant\Http\Controllers\DashboardController;
use Custom\Assistant\Http\Controllers\LabController;
use Custom\Assistant\Http\Controllers\ResearchController;
use Illuminate\Support\Facades\Route;

/**
 * Research surface: the CoSDL service, the dashboard and the single-origin
 * passthrough the dashboard's JS uses.
 *
 * These sit outside the /assistant prefix on purpose — the dashboard and its
 * API are a platform surface, not part of the storefront chat widget.
 */
Route::get('attack', [LabController::class, 'attack'])->name('lab.attack');

Route::get('defense', [LabController::class, 'defense'])->name('lab.defense');

Route::get('research', DashboardController::class)->name('research.dashboard');

Route::get('research/health', [ResearchController::class, 'health'])->name('research.health');

Route::post('research/query', ResearchController::class)
    ->middleware('throttle:30,1')
    ->name('research.query');

Route::any('api/cosdl/{path?}', CosdlProxyController::class)
    ->where('path', '.*')
    ->name('cosdl.proxy');
