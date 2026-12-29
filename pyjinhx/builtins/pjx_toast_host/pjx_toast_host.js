(function () {
    window.pjx = window.pjx || {};
    // Private wiring flag: pjx.toast is this file's public API, so guarding on
    // it would trip on core's own pjx.toast and skip wiring entirely.
    if (pjx.__toastHostWired) return;
    pjx.__toastHostWired = true;

    const wiredEvents = new Set();

    function fire(el, name, detail) {
        el.dispatchEvent(new CustomEvent(name, { bubbles: true, detail: detail || {} }));
    }

    function host() {
        return document.querySelector('[data-pjx-toast-host]');
    }

    function removeToast(hostEl, toast) {
        if (!toast.isConnected) return;
        toast.classList.add('pjx-toast--hiding');
        toast.addEventListener('animationend', () => {
            if (!toast.isConnected) return;
            toast.remove();
            fire(hostEl, 'pjx:toasthost:hide', {});
        }, { once: true });
        // Fallback for animation-less environments.
        setTimeout(() => {
            if (toast.isConnected) {
                toast.remove();
                fire(hostEl, 'pjx:toasthost:hide', {});
            }
        }, 600);
    }

    // Holds a toast's auto-dismiss while the pointer moves over it or focus is
    // inside it, so it cannot vanish while being read, then runs out the time
    // that was left. Returns a function that cancels the pending timer.
    function autoDismiss(toast, timeout, dismiss) {
        let remaining = timeout;
        let startedAt = 0;
        let timer = null;
        let pointerInside = false;
        let focusInside = false;

        function update() {
            if (pointerInside || focusInside) {
                if (timer === null) return;
                clearTimeout(timer);
                timer = null;
                remaining = Math.max(0, remaining - (Date.now() - startedAt));
            } else if (timer === null && toast.isConnected
                && !toast.classList.contains('pjx-toast--hiding')) {
                startedAt = Date.now();
                timer = setTimeout(() => {
                    timer = null;
                    dismiss();
                }, remaining);
            }
        }

        // Only a move counts: Chromium sends pointerenter, but no pointermove,
        // to a toast that shows up under a resting pointer.
        toast.addEventListener('pointermove', () => {
            if (!pointerInside) { pointerInside = true; update(); }
        });
        toast.addEventListener('pointerleave', () => { pointerInside = false; update(); });
        toast.addEventListener('focusin', () => { focusInside = true; update(); });
        toast.addEventListener('focusout', (e) => {
            // Focus moving between two controls inside the toast is not a leave.
            if (toast.contains(e.relatedTarget)) return;
            focusInside = false;
            update();
        });
        update();
        return () => {
            clearTimeout(timer);
            timer = null;
        };
    }

    function showToast(detail) {
        const hostEl = host();
        if (!hostEl) return;
        const data = typeof detail === 'string' ? { message: detail } : (detail || {});
        const level = data.level || 'info';
        const toast = document.createElement('div');
        toast.className = 'pjx-toast pjx-toast--' + level;
        const message = document.createElement('span');
        message.className = 'pjx-toast__message';
        message.textContent = data.message || data.value || '';
        const dismiss = document.createElement('button');
        dismiss.type = 'button';
        dismiss.className = 'pjx-toast__dismiss';
        dismiss.setAttribute('aria-label', hostEl.dataset.dismissLabel || 'Dismiss');
        dismiss.textContent = '✕';
        let stopTimer = () => {};
        dismiss.addEventListener('click', () => {
            stopTimer();
            removeToast(hostEl, toast);
        });
        toast.appendChild(message);
        toast.appendChild(dismiss);
        hostEl.appendChild(toast);
        fire(hostEl, 'pjx:toasthost:show', { level: level });

        const timeout = Number(data.timeout != null ? data.timeout : hostEl.dataset.timeout) || 0;
        if (timeout > 0) stopTimer = autoDismiss(toast, timeout, () => removeToast(hostEl, toast));
    }

    function wire(eventName) {
        if (!eventName || wiredEvents.has(eventName)) return;
        wiredEvents.add(eventName);
        // htmx fires HX-Trigger events on the triggering element or body; they
        // bubble to window. Listening on window catches htmx and manual fires.
        window.addEventListener(eventName, (e) => showToast(e.detail));
    }

    function wireMounted(rootNode) {
        if (rootNode.matches && rootNode.matches('[data-pjx-toast-host]')) {
            wire(rootNode.dataset.eventName || 'pjx:toast');
        }
        if (!rootNode.querySelectorAll) return;
        rootNode.querySelectorAll('[data-pjx-toast-host]').forEach((h) => {
            wire(h.dataset.eventName || 'pjx:toast');
        });
    }
    const observer = new MutationObserver((mutations) => {
        mutations.forEach((m) => m.addedNodes.forEach((n) => {
            if (n.nodeType === 1) wireMounted(n);
        }));
    });
    observer.observe(document.documentElement, { childList: true, subtree: true });
    if (document.readyState === 'loading') {
        document.addEventListener('DOMContentLoaded', () => wireMounted(document));
    } else {
        wireMounted(document);
    }

    pjx.toast = function (message, options) {
        const opts = options || {};
        showToast({ message: message, level: opts.level, timeout: opts.timeout });
    };
}());
