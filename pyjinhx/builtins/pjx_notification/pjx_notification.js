(function () {
    window.pjx = window.pjx || {};
    if (pjx.notification) return;

    const DISMISSIBLE = '.pjx-notification, .pjx-alert, dialog.pjx-modal, dialog.pjx-drawer, [data-pjx-popover-panel]';
    const timers = new Map();
    const reading = new WeakMap();

    function fire(el, name, detail, cancelable) {
        return el.dispatchEvent(new CustomEvent(name, {
            bubbles: true, cancelable: Boolean(cancelable), detail: detail || {},
        }));
    }

    // Arms the auto-dismiss with the time left, unless the notification is
    // being read (pointer moved over it or focus inside it), is not on screen, or
    // has no timeout.
    function arm(el) {
        const state = reading.get(el);
        if (state.remaining === null || state.pointer || state.focus || timers.has(el.id)) return;
        if (!el.classList.contains('pjx-notification--visible')) return;
        if (el.classList.contains('pjx-notification--hiding')) return;
        const id = el.id;
        state.startedAt = Date.now();
        timers.set(id, setTimeout(() => {
            timers.delete(id);
            state.remaining = null;
            hide(id, 'api');
        }, state.remaining));
    }

    function pause(el) {
        const state = reading.get(el);
        if (!timers.has(el.id)) return;
        clearTimeout(timers.get(el.id));
        timers.delete(el.id);
        state.remaining = Math.max(0, state.remaining - (Date.now() - state.startedAt));
    }

    // The pause state of one notification; its listeners are added the first
    // time it is shown and live as long as the element does.
    function readingState(el) {
        let state = reading.get(el);
        if (state) return state;
        state = { remaining: null, startedAt: 0, pointer: false, focus: false };
        reading.set(el, state);
        function update() {
            if (state.pointer || state.focus) pause(el);
            else arm(el);
        }
        // Only a move counts: Chromium sends pointerenter, but no pointermove,
        // to a notification that shows up under a resting pointer.
        el.addEventListener('pointermove', () => {
            if (!state.pointer) { state.pointer = true; update(); }
        });
        el.addEventListener('pointerleave', () => { state.pointer = false; update(); });
        el.addEventListener('focusin', () => { state.focus = true; update(); });
        el.addEventListener('focusout', (e) => {
            // Focus moving between two controls inside the notification is not a leave.
            if (el.contains(e.relatedTarget)) return;
            state.focus = false;
            update();
        });
        return state;
    }

    function show(id, reason) {
        const el = document.getElementById(id);
        if (!el || el.classList.contains('pjx-notification--visible')) return false;
        const detail = { reason: reason || 'api', trigger: null };
        if (!fire(el, 'pjx:notification:before-show', detail, true)) return false;
        el.classList.remove('pjx-notification--hiding');
        el.classList.add('pjx-notification--visible');
        fire(el, 'pjx:notification:show', detail);

        clearTimeout(timers.get(id));
        timers.delete(id);
        // Showing again starts fresh: the browser may never send pointerleave
        // for an element that stopped being displayed.
        const state = readingState(el);
        const timeout = parseInt(el.dataset.timeout, 10);
        state.remaining = timeout > 0 ? timeout : null;
        state.pointer = false;
        state.focus = false;
        arm(el);
        return true;
    }

    function hide(id, reason, trigger) {
        const el = document.getElementById(id);
        if (!el) {
            clearTimeout(timers.get(id));
            timers.delete(id);
            return false;
        }
        if (!el.classList.contains('pjx-notification--visible')) return false;
        if (el.classList.contains('pjx-notification--hiding')) return false;
        const detail = { reason: reason || 'api', trigger: trigger || null };
        if (!fire(el, 'pjx:notification:before-hide', detail, true)) return false;
        clearTimeout(timers.get(id));
        timers.delete(id);
        el.classList.add('pjx-notification--hiding');

        let fallbackTimer = null;
        function finalize() {
            el.removeEventListener('animationend', onAnimationEnd);
            clearTimeout(fallbackTimer);
            if (!el.classList.contains('pjx-notification--hiding')) return;
            el.classList.remove('pjx-notification--visible', 'pjx-notification--hiding');
            fire(el, 'pjx:notification:hide', detail);
        }
        function onAnimationEnd(e) {
            if (e.target !== el) return;
            finalize();
        }
        el.addEventListener('animationend', onAnimationEnd);
        fallbackTimer = setTimeout(finalize, 250);
        return true;
    }

    document.addEventListener('click', (e) => {
        const closer = e.target.closest('[data-pjx-close]');
        if (!closer) return;
        const dismissible = closer.closest(DISMISSIBLE);
        if (dismissible && dismissible.classList.contains('pjx-notification')) {
            hide(dismissible.id, 'trigger', closer);
        }
    });

    function showMounted(rootNode) {
        if (rootNode.matches && rootNode.matches('.pjx-notification[data-pjx-autoshow]')) {
            show(rootNode.id, 'api');
        }
        if (!rootNode.querySelectorAll) return;
        rootNode.querySelectorAll('.pjx-notification[data-pjx-autoshow]').forEach((n) => {
            show(n.id, 'api');
        });
    }
    const observer = new MutationObserver((mutations) => {
        mutations.forEach((m) => m.addedNodes.forEach((node) => {
            if (node.nodeType === 1) showMounted(node);
        }));
    });
    observer.observe(document.documentElement, { childList: true, subtree: true });
    if (document.readyState === 'loading') {
        document.addEventListener('DOMContentLoaded', () => showMounted(document));
    } else {
        showMounted(document);
    }

    pjx.notification = { show: show, hide: hide };
}());
