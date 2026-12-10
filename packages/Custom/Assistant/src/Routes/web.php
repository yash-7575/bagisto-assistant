<?php

use Custom\Assistant\Http\Controllers\ChatController;
use Custom\Assistant\Http\Controllers\HealthController;
use Illuminate\Support\Facades\Route;

Route::get('health', HealthController::class)->name('health');

Route::post('chat', ChatController::class)
    ->middleware('throttle:12,1')
    ->name('chat');
