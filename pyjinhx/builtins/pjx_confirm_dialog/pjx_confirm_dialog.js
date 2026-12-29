(function () {
    window.pjx = window.pjx || {};
    if (pjx.confirm) return;

    // Matches the PJXConfirmDialog.type_label default; the template leaves the
    // attribute out while the prop has that value.
    const TYPE_LABEL = 'Type {text} to confirm';

    function dialogEl() {
        return document.querySelector('dialog[data-pjx-dialog="confirm"]');
    }

    // Built the first time a confirm asks for typing and reused after that, so
    // a dialog that never asks renders exactly as before.
    function typeBox(dialog) {
        const found = dialog.querySelector('.pjx-confirm-dialog__type');
        if (found) return found;
        const box = document.createElement('div');
        box.className = 'pjx-confirm-dialog__type';
        box.hidden = true;
        const label = document.createElement('label');
        label.className = 'pjx-confirm-dialog__type-label';
        const input = document.createElement('input');
        input.className = 'pjx-confirm-dialog__type-input';
        input.type = 'text';
        input.id = (dialog.id || 'pjx-confirm') + '-type';
        input.setAttribute('autocomplete', 'off');
        input.setAttribute('spellcheck', 'false');
        label.htmlFor = input.id;
        box.append(label, input);
        dialog.querySelector('.pjx-confirm-dialog__message').after(box);
        return box;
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

        const text = opts.type == null ? '' : String(opts.type);
        let input = null;
        if (text) {
            const box = typeBox(dialog);
            const template = dialog.getAttribute('data-pjx-type-label') ?? TYPE_LABEL;
            // A function, so `$&` and the like in the text stay literal.
            box.querySelector('label').textContent = template.replaceAll('{text}', () => text);
            input = box.querySelector('input');
            input.value = '';
            box.hidden = false;
            okBtn.disabled = true;
        }

        dialog.showModal();
        if (input) input.focus();

        return new Promise((resolve) => {
            const ac = new AbortController();
            const done = (result) => {
                okBtn.textContent = prevOk;
                cancelBtn.textContent = prevCancel;
                if (input) {
                    input.value = '';
                    input.parentElement.hidden = true;
                    okBtn.disabled = false;
                }
                ac.abort();
                if (dialog.open) dialog.close();
                resolve(result);
            };
            okBtn.addEventListener('click', () => done(true), { signal: ac.signal });
            cancelBtn.addEventListener('click', () => done(false), { signal: ac.signal });
            // Esc / programmatic close resolves false. The close event comes a
            // task after close(), so the previous confirm's may arrive once the
            // dialog is open again for this one; that one is not ours.
            dialog.addEventListener('close', () => {
                if (!dialog.open) done(false);
            }, { signal: ac.signal });
            if (input) {
                input.addEventListener('input', () => {
                    okBtn.disabled = input.value !== text;
                }, { signal: ac.signal });
                input.addEventListener('keydown', (evt) => {
                    if (evt.key === 'Enter' && !evt.isComposing && input.value === text) done(true);
                }, { signal: ac.signal });
            }
        });
    }

    // Attributes htmx takes from the nearest element that has one, and those
    // it merges from every element up the tree, that change what is sent or
    // where the answer goes.
    const NEAREST = [
        'hx-target', 'hx-swap', 'hx-select', 'hx-params', 'hx-encoding', 'hx-request',
        'hx-confirm', 'hx-prompt', 'hx-boost', 'hx-push-url', 'hx-replace-url',
    ];
    const MERGED = ['hx-vals', 'hx-vars', 'hx-headers', 'hx-ext'];

    // The text `elt` asks to type: its own data-pjx-confirm-type, or the one
    // beside the hx-confirm it inherits. An empty one asks for nothing.
    function typeOf(elt) {
        const holder = elt.closest('[hx-confirm],[data-hx-confirm]');
        return elt.getAttribute('data-pjx-confirm-type')
            || (holder && holder.getAttribute('data-pjx-confirm-type')) || '';
    }

    // What `elt` would send for `verb`: its id, URL, form values (hx-include
    // too), the attributes above, every hx-on handler up the tree and the
    // text it asks to type, as one string.
    function requestOf(elt, verb) {
        const attr = (el, name) => el.getAttribute(name) ?? el.getAttribute('data-' + name);
        const nearest = (name) => {
            const holder = elt.closest('[' + name + '],[data-' + name + ']');
            return holder && attr(holder, name);
        };
        const merged = [];
        for (let el = elt; el; el = el.parentElement) {
            // hx-on handlers can change the request too (htmx:config-request).
            const handlers = Array.from(el.attributes, (a) => [a.name, a.value])
                .filter(([name]) => /^(data-)?hx-on/.test(name));
            merged.push(MERGED.map((name) => attr(el, name)), handlers);
        }
        const values = Array.from(htmx.values(elt, verb), ([name, value]) => [name, value instanceof File ? value.name : value]);
        return JSON.stringify([
            elt.id, elt.tagName, verb,
            attr(elt, 'hx-' + verb) ?? elt.getAttribute('href') ?? elt.getAttribute('action'),
            values, merged, NEAREST.map(nearest), typeOf(elt),
        ]);
    }

    // Options an htmx.ajax() call gave the request (values, target, swap,
    // headers, select, handler...) are not on the element, so a replacement
    // cannot send them again. A click on the element carries none.
    function hasOwnOptions(etc) {
        return Object.keys(etc || {}).some((name) => name !== 'returnPromise' && etc[name] != null);
    }

    // A disabled element, or one under hx-disable, sends nothing itself.
    function maySend(elt) {
        return !elt.matches(':disabled') && !elt.closest('[hx-disable],[data-hx-disable]');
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
            type: elt ? typeOf(elt) : null,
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
            const same = replacement && maySend(replacement) && !hasOwnOptions(evt.detail.etc)
                && requestOf(replacement, verb) === request;
            if (same) {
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
            type: evt.target.getAttribute('data-pjx-confirm-type'),
        }).then((confirmed) => {
            if (confirmed) evt.target.submit();
        });
    });

    pjx.confirm = confirm;
}());
