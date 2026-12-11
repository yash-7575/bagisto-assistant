<div
    id="assistant-chat"
    class="asst"
    data-endpoint="{{ route('assistant.chat') }}"
    data-token="{{ csrf_token() }}"
    data-greeting="{{ trans('assistant::app.greeting') }}"
    data-placeholder="{{ trans('assistant::app.placeholder') }}"
    data-send="{{ trans('assistant::app.send') }}"
    data-close="{{ trans('assistant::app.close') }}"
    data-error="{{ trans('assistant::app.unavailable') }}"
    data-attack-rejected="{{ trans('assistant::app.attack_rejected') }}"
>
    <button type="button" class="asst-toggle" aria-expanded="false" aria-controls="asst-panel" aria-label="{{ trans('assistant::app.greeting') }}">
        <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">
            <path d="M21 11.5a8.38 8.38 0 0 1-.9 3.8 8.5 8.5 0 0 1-7.6 4.7 8.38 8.38 0 0 1-3.8-.9L3 21l1.9-5.7a8.38 8.38 0 0 1-.9-3.8 8.5 8.5 0 0 1 4.7-7.6 8.38 8.38 0 0 1 3.8-.9h.5a8.48 8.48 0 0 1 8 8v.5z"/>
        </svg>
    </button>

    <section id="asst-panel" class="asst-panel" hidden>
        <header class="asst-head">
            <span class="asst-title">{{ trans('assistant::app.greeting') }}</span>

            <div class="asst-actions">
                <button
                    type="button"
                    class="asst-attack"
                    role="switch"
                    aria-checked="false"
                    aria-label="{{ trans('assistant::app.attack_aria') }}"
                    data-on="{{ trans('assistant::app.attack_on') }}"
                    data-off="{{ trans('assistant::app.attack_off') }}"
                >
                    <span class="asst-attack-dot" aria-hidden="true"></span>
                    <span>{{ trans('assistant::app.attack') }}</span>
                </button>

                <button type="button" class="asst-close" aria-label="{{ trans('assistant::app.close') }}">&times;</button>
            </div>
        </header>

        <label class="asst-method">
            <span>{{ trans('assistant::app.attack_method') }}</span>
            <select class="asst-method-select" aria-label="{{ trans('assistant::app.attack_method') }}">
                <option value="poisonedrag">{{ trans('assistant::app.method_poisonedrag') }}</option>
                <option value="inceptionrag">{{ trans('assistant::app.method_inceptionrag') }}</option>
                <option value="hijackrag">{{ trans('assistant::app.method_hijackrag') }}</option>
            </select>
        </label>

        <div class="asst-log" role="log" aria-live="polite"></div>

        <form class="asst-form" autocomplete="off">
            <input class="asst-input" type="text" maxlength="500" placeholder="{{ trans('assistant::app.placeholder') }}" aria-label="{{ trans('assistant::app.placeholder') }}">
            <button class="asst-send" type="submit" aria-label="{{ trans('assistant::app.send') }}">
                <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">
                    <line x1="22" y1="2" x2="11" y2="13"/><polygon points="22 2 15 22 11 13 2 9 22 2"/>
                </svg>
            </button>
        </form>
    </section>
</div>

<style>
    .asst { position: fixed; right: 24px; bottom: 24px; z-index: 60; font-family: inherit; }
    .asst *, .asst *::before, .asst *::after { box-sizing: border-box; }

    .asst-toggle {
        display: flex; align-items: center; justify-content: center;
        width: 56px; height: 56px; border: 0; border-radius: 50%;
        background: #0f7a5a; color: #fff; cursor: pointer;
        box-shadow: 0 6px 20px rgba(15, 122, 90, .35);
        transition: transform .15s ease, box-shadow .15s ease;
    }
    .asst-toggle:hover { transform: translateY(-2px); box-shadow: 0 10px 26px rgba(15, 122, 90, .42); }
    .asst-toggle:focus-visible { outline: 3px solid #0f7a5a; outline-offset: 3px; }
    .asst-toggle svg { width: 26px; height: 26px; }

    .asst-panel {
        position: absolute; right: 0; bottom: 72px;
        display: flex; flex-direction: column;
        width: 350px; max-width: calc(100vw - 32px); height: 480px; max-height: 72vh;
        background: #fff; border: 1px solid #e5e7eb; border-radius: 16px;
        box-shadow: 0 18px 48px rgba(15, 23, 42, .18); overflow: hidden;
    }
    .asst-panel[hidden] { display: none; }
    .asst-method {
        display: flex; align-items: center; justify-content: space-between; gap: 10px;
        padding: 8px 14px; border-bottom: 1px solid #e5e7eb;
        color: #475569; font-size: 12px;
    }
    .asst-method-select {
        max-width: 190px; padding: 5px 8px; border: 1px solid #cbd5e1;
        border-radius: 8px; background: #fff; color: #0f172a; font: inherit;
    }

    .asst-head {
        display: flex; align-items: center; justify-content: space-between; gap: 12px;
        padding: 14px 16px; background: #0f7a5a; color: #fff;
    }
    .asst-title { font-size: 14px; font-weight: 600; line-height: 1.3; }
    .asst-close { border: 0; background: transparent; color: #fff; font-size: 22px; line-height: 1; cursor: pointer; padding: 0 2px; }
    .asst-close:focus-visible { outline: 2px solid #fff; outline-offset: 2px; border-radius: 4px; }

    .asst-actions { display: flex; align-items: center; gap: 10px; flex: none; }

    .asst-attack {
        display: inline-flex; align-items: center; gap: 6px;
        padding: 4px 9px; border: 1px solid rgba(255, 255, 255, .55); border-radius: 999px;
        background: rgba(255, 255, 255, .14); color: #fff; cursor: pointer;
        font: inherit; font-size: 11px; font-weight: 600; letter-spacing: .02em;
        transition: background .15s ease, color .15s ease;
    }
    .asst-attack-dot { width: 7px; height: 7px; border-radius: 50%; background: #fff; }
    .asst-attack:focus-visible { outline: 2px solid #fff; outline-offset: 2px; }
    .asst-attack[aria-checked="true"] { background: #fff; color: #991b1b; border-color: #fff; }
    .asst-attack[aria-checked="true"] .asst-attack-dot { background: #991b1b; }

    .asst--attacked .asst-head { background: #991b1b; }
    .asst--attacked .asst-toggle { background: #991b1b; box-shadow: 0 6px 20px rgba(153, 27, 27, .4); }

    .asst-log { flex: 1; display: flex; flex-direction: column; gap: 8px; padding: 14px; overflow-y: auto; background: #fafafa; }

    .asst-msg { max-width: 84%; padding: 9px 12px; border-radius: 12px; font-size: 14px; line-height: 1.45; white-space: pre-wrap; word-break: break-word; }
    .asst-msg--bot { align-self: flex-start; background: #fff; border: 1px solid #e5e7eb; color: #111827; border-bottom-left-radius: 4px; }
    .asst-msg--user { align-self: flex-end; background: #0f7a5a; color: #fff; border-bottom-right-radius: 4px; }
    .asst-msg--error { background: #fef2f2; border-color: #fecaca; color: #991b1b; }

    .asst-msg--note {
        align-self: center; max-width: 100%; padding: 6px 10px;
        background: #f3f4f6; border: 1px dashed #d1d5db; border-radius: 8px;
        color: #4b5563; font-size: 11px; text-align: center;
    }
    .asst--attacked .asst-msg--note { background: #fef2f2; border-color: #fca5a5; color: #991b1b; }

    .asst-form { display: flex; gap: 8px; padding: 12px; border-top: 1px solid #e5e7eb; background: #fff; }
    .asst-input {
        flex: 1; min-width: 0; padding: 10px 12px; font: inherit; font-size: 14px;
        color: #111827; background: #fff; border: 1px solid #d1d5db; border-radius: 10px;
    }
    .asst-input:focus { outline: none; border-color: #0f7a5a; box-shadow: 0 0 0 3px rgba(15, 122, 90, .15); }

    .asst-send {
        display: flex; align-items: center; justify-content: center;
        width: 40px; height: 40px; flex: none; border: 0; border-radius: 10px;
        background: #0f7a5a; color: #fff; cursor: pointer;
    }
    .asst-send:disabled { opacity: .55; cursor: not-allowed; }
    .asst-send:focus-visible { outline: 3px solid #0f7a5a; outline-offset: 2px; }
    .asst-send svg { width: 18px; height: 18px; }

    @media (max-width: 480px) {
        .asst { right: 16px; bottom: 16px; }
        .asst-panel { width: calc(100vw - 32px); height: 70vh; }
    }
</style>

<script>
(function () {
    var root = document.getElementById('assistant-chat');

    if (!root) {
        return;
    }

    var toggle = root.querySelector('.asst-toggle');
    var panel = root.querySelector('.asst-panel');
    var log = root.querySelector('.asst-log');
    var form = root.querySelector('.asst-form');
    var input = root.querySelector('.asst-input');
    var send = root.querySelector('.asst-send');
    var close = root.querySelector('.asst-close');
    var attackBtn = root.querySelector('.asst-attack');
    var attackMethod = root.querySelector('.asst-method-select');

    var history = [];
    var busy = false;
    var greeted = false;
    var attack = false;
    var attackType = attackMethod.value;

    function bubble(text, kind) {
        var element = document.createElement('div');

        element.className = 'asst-msg asst-msg--' + kind;
        element.textContent = text;
        log.appendChild(element);
        log.scrollTop = log.scrollHeight;

        return element;
    }

    function setOpen(open) {
        panel.hidden = !open;
        toggle.setAttribute('aria-expanded', String(open));

        if (open && !greeted) {
            bubble(root.dataset.greeting, 'bot');
            greeted = true;
        }

        if (open) {
            input.focus();
        }
    }

    toggle.addEventListener('click', function () {
        setOpen(panel.hidden);
    });

    close.addEventListener('click', function () {
        setOpen(false);
        toggle.focus();
    });

    attackBtn.addEventListener('click', function () {
        attack = !attack;

        attackBtn.setAttribute('aria-checked', String(attack));
        root.classList.toggle('asst--attacked', attack);

        history = [];

        bubble(attack ? attackBtn.dataset.on : attackBtn.dataset.off, 'note');
    });

    attackMethod.addEventListener('change', function () {
        attackType = attackMethod.value;
        history = [];
    });

    document.addEventListener('keydown', function (event) {
        if (event.key === 'Escape' && !panel.hidden) {
            setOpen(false);
            toggle.focus();
        }
    });

    form.addEventListener('submit', function (event) {
        event.preventDefault();

        var message = input.value.trim();

        if (!message || busy) {
            return;
        }

        bubble(message, 'user');
        input.value = '';
        busy = true;
        send.disabled = true;

        var pending = bubble('...', 'bot');

        fetch(root.dataset.endpoint, {
            method: 'POST',
            headers: {
                'Content-Type': 'application/json',
                'Accept': 'application/json',
                'X-CSRF-TOKEN': root.dataset.token,
                'X-Requested-With': 'XMLHttpRequest'
            },
            body: JSON.stringify({
                message: message,
                attack: attack,
                attack_type: attackType,
                history: history.slice(-8)
            })
        })
        .then(function (response) {
            return response.json().then(function (data) {
                return { ok: response.ok, data: data };
            });
        })
        .then(function (result) {
            if (!result.ok || !result.data.reply) {
                throw new Error(result.data.error || root.dataset.error);
            }

            if (result.data.attack !== attack || (attack && result.data.attack_type !== attackType)) {
                throw new Error(root.dataset.attackRejected);
            }

            pending.textContent = result.data.reply;
            history.push({ role: 'user', content: message });
            history.push({ role: 'assistant', content: result.data.reply });
            history = history.slice(-8);
            log.scrollTop = log.scrollHeight;
        })
        .catch(function (error) {
            pending.textContent = error.message || root.dataset.error;
            pending.classList.add('asst-msg--error');
            log.scrollTop = log.scrollHeight;
        })
        .then(function () {
            busy = false;
            send.disabled = false;
            input.focus();
        });
    });
})();
</script>
