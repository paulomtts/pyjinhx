(function () {
    window.pjx = window.pjx || {};
    if (pjx.confirm) return;

    function dialogEl() {
        return document.querySelector('dialog[data-pjx-dialog="confirm"]');
    }

    function confirm(message, options) {
        const opts = options || {};
        const dialog = dialogEl();
        if (!dialog) return Promise.resolve(window.confirm(message));
        if (dialog.open) return Promise.resolve(false); // singleton busy: treat as declined

        const messageEl = dialog.querySelector('.pjx-confirm-dialog__message');
        const okBtn = dialog.querySelector('.pjx-confirm-dialog__ok');
        const cancelBtn = dialog.querySelector('.pjx-confirm-dialog__cancel');
        messageEl.textContent = message;
        okBtn.classList.toggle('pjx-confirm-dialog__ok--danger', Boolean(opts.danger));
        const prevOk = okBtn.textContent;
        const prevCancel = cancelBtn.textContent;
        if (opts.okLabel) okBtn.textContent = opts.okLabel;
        if (opts.cancelLabel) cancelBtn.textContent = opts.cancelLabel;

        dialog.showModal();

        return new Promise((resolve) => {
            const ac = new AbortController();
            const done = (result) => {
                okBtn.textContent = prevOk;
                cancelBtn.textContent = prevCancel;
                ac.abort();
                if (dialog.open) dialog.close();
                resolve(result);
            };
            okBtn.addEventListener('click', () => done(true), { signal: ac.signal });
            cancelBtn.addEventListener('click', () => done(false), { signal: ac.signal });
            // Esc / programmatic close resolves false.
            dialog.addEventListener('close', () => done(false), { signal: ac.signal });
        });
    }

    // What `elt` would send for `verb`: its id, URL, form values (hx-include
    // too), hx-vals/hx-vars up the tree, target and swap, as one string.
    function requestOf(elt, verb) {
        const attr = (el, name) => el.getAttribute(name) ?? el.getAttribute('data-' + name);
        const inherited = (name) => {
            const holder = elt.closest('[' + name + '],[data-' + name + ']');
            return holder && attr(holder, name);
        };
        const vals = [];
        for (let el = elt; el; el = el.parentElement) vals.push(attr(el, 'hx-vals'), attr(el, 'hx-vars'));
        const values = Array.from(htmx.values(elt, verb), ([name, value]) => [name, value instanceof File ? value.name : value]);
        return JSON.stringify([
            elt.id, elt.tagName, verb,
            attr(elt, 'hx-' + verb) ?? elt.getAttribute('href') ?? elt.getAttribute('action'),
            values, vals, inherited('hx-target'), inherited('hx-swap'),
        ]);
    }

    // The replacement element a confirmed request is being sent from: its own
    // hx-confirm must not ask a second time.
    let resending = null;

    // Every plain hx-confirm="..." routes through the styled dialog.
    document.addEventListener('htmx:confirm', (evt) => {
        if (!evt.detail.question) return;
        const elt = evt.detail.elt;
        if (elt === resending) {
            evt.preventDefault();
            evt.detail.issueRequest(true);
            return;
        }
        if (!dialogEl()) return; // no singleton mounted: htmx falls back to window.confirm
        evt.preventDefault();
        const { verb, path } = evt.detail;
        const request = requestOf(elt, verb);
        confirm(evt.detail.question, {
            danger: Boolean(elt && elt.hasAttribute('data-pjx-confirm-danger')),
            okLabel: elt ? elt.getAttribute('data-pjx-confirm-ok') : null,
            cancelLabel: elt ? elt.getAttribute('data-pjx-confirm-cancel') : null,
        }).then((confirmed) => {
            if (!confirmed) return;
            if (elt.isConnected) {
                evt.detail.issueRequest(true);
                return;
            }
            // A swap replaced the element while the dialog was open, and htmx
            // drops a request whose element left the page. The element that
            // took its id sends it instead, but only if it would send exactly
            // what the user agreed to.
            const replacement = elt.id ? document.getElementById(elt.id) : null;
            if (replacement && requestOf(replacement, verb) === request) {
                resending = replacement;
                try {
                    htmx.ajax(verb, path, { source: replacement });
                } finally {
                    resending = null;
                }
                return;
            }
            (replacement || document).dispatchEvent(new CustomEvent('pjx:confirm:stale', {
                bubbles: true, detail: { elt, replacement, verb, path },
            }));
        });
    });

    // Non-htmx forms: <form data-confirm="...">.
    document.addEventListener('submit', (evt) => {
        if (evt.defaultPrevented) return; // htmx (or other code) already owns this submit
        const question = evt.target.getAttribute && evt.target.getAttribute('data-confirm');
        if (!question || !dialogEl()) return;
        evt.preventDefault();
        confirm(question, {
            danger: evt.target.hasAttribute('data-pjx-confirm-danger'),
            okLabel: evt.target.getAttribute('data-pjx-confirm-ok'),
            cancelLabel: evt.target.getAttribute('data-pjx-confirm-cancel'),
        }).then((confirmed) => {
            if (confirmed) evt.target.submit();
        });
    });

    pjx.confirm = confirm;
}());
