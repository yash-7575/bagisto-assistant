<?php

namespace Custom\Assistant\Providers;

use Illuminate\Support\Facades\Event;
use Illuminate\Support\Facades\Route;
use Illuminate\Support\ServiceProvider;
use Webkul\Theme\ViewRenderEventManager;

class AssistantServiceProvider extends ServiceProvider
{
    /**
     * Register package services.
     */
    public function register(): void
    {
        $this->mergeConfigFrom(__DIR__.'/../Config/assistant.php', 'assistant');
    }

    /**
     * Bootstrap services.
     */
    public function boot(): void
    {
        $this->loadMigrationsFrom(__DIR__.'/../Database/Migrations');

        $this->loadTranslationsFrom(__DIR__.'/../Resources/lang', 'assistant');

        $this->loadViewsFrom(__DIR__.'/../Resources/views', 'assistant');

        Route::middleware('web')
            ->prefix('assistant')
            ->name('assistant.')
            ->group(__DIR__.'/../Routes/web.php');

        Route::middleware('web')
            ->group(__DIR__.'/../Routes/research.php');

        Event::listen('bagisto.shop.layout.body.after', static function (ViewRenderEventManager $viewRenderEventManager) {
            $viewRenderEventManager->addTemplate('assistant::chatbot');
        });
    }
}
