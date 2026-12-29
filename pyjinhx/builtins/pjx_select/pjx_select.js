(function () {
    // Pure geometry, deliberately DOM-free: callers measure and apply, this
    // only resolves numbers, so a dropdown with its own rect source (or a
    // unit test with synthetic rects) can reuse it unchanged.
    window.pjx = window.pjx || {};

    function clamp(value, min, max) {
        return Math.max(min, Math.min(value, max));
    }

    /**
     * Resolve where a floating panel goes relative to its trigger's top-left corner.
     *
     * Returns { align, placement, left, top, adjusted }. `left`/`top` are px
     * offsets from the trigger's top-left; with no overflow they reproduce the
     * static CSS default exactly and `adjusted` is false, so a caller may skip
     * writing inline styles altogether.
     *
     * This file is not shipped by the asset walk — only the stem-matched
     * pjx_popover.js is co-located with PJXPopover — so whoever wires the
     * primitive into the popover controller also arranges its delivery.
     */
    function popoverPosition(options) {
        const trigger = options.trigger;
        const panel = options.panel;
        const viewport = options.viewport;
        const gap = options.gap === undefined ? 4 : options.gap;
        const padding = options.padding === undefined ? 8 : options.padding;
        const requested = options.align === 'end' ? 'end' : 'start';

        const startX = trigger.left;
        const endX = trigger.left + trigger.width - panel.width;
        let align = requested;
        let x = align === 'start' ? startX : endX;

        // Flip only when the other side actually fits: on a viewport narrower
        // than the panel both sides overflow, and flipping there would just
        // trade one overflow for another before the clamp fallback runs.
        // The overflow check itself must use the raw viewport edges, not the
        // padded inset: padding is a last-resort fallback distance, not the
        // threshold for "does this need flipping" (a padded threshold flips
        // align:"end" cases that are fully on-screen, e.g. a 200px panel
        // right-aligned to a trigger at x=100 in a 1000px viewport sits at
        // x=0 — on-screen but under an 8px padding threshold).
        if (align === 'start' && x + panel.width > viewport.width) {
            if (endX >= 0) {
                align = 'end';
                x = endX;
            }
        } else if (align === 'end' && x < 0) {
            if (startX + panel.width <= viewport.width) {
                align = 'start';
                x = startX;
            }
        }

        // The padded clamp is a last-resort fallback for when the viewport is
        // narrower than the panel and flipping found no non-overflowing side.
        // It must not run on values that are already on-screen, or it would
        // pull the no-overflow default in off the raw viewport edge (the same
        // padding-vs-raw-edge conflation as the flip check above).
        if (x < 0 || x + panel.width > viewport.width) {
            x = clamp(x, padding, viewport.width - panel.width - padding);
        }

        const belowY = trigger.top + trigger.height + gap;
        const aboveY = trigger.top - panel.height - gap;
        let placement = 'below';
        let y = belowY;

        // Same raw-edge-vs-padding split as the horizontal half: the flip
        // check uses the true viewport bound, and the padded clamp only
        // engages as a fallback when the chosen placement still overflows.
        if (belowY + panel.height > viewport.height && aboveY >= 0) {
            placement = 'above';
            y = aboveY;
        }
        if (y < 0 || y + panel.height > viewport.height) {
            y = clamp(y, padding, viewport.height - panel.height - padding);
        }

        const defaultX = requested === 'start' ? startX : endX;
        return {
            align: align,
            placement: placement,
            left: x - trigger.left,
            top: y - trigger.top,
            adjusted: align !== requested || x !== defaultX || y !== belowY,
        };
    }

    pjx.popoverPosition = popoverPosition;
}());

// ^ Verbatim copy of pjx_popover_position.js. The asset walk ships one script
// per class by stem, so the shared primitive has no slot of its own; it is
// duplicated here rather than rewritten so PJXSelect can reuse the original
// file unchanged. tests/unit/builtins/pjx_select/test_assets.py fails if the two drift.

(function () {
    window.pjx = window.pjx || {};
    if (pjx._selectWired) return;
    pjx._selectWired = true;

    function rootOf(el) {
        return el.closest('[data-pjx-select]');
    }

    function partsOf(root) {
        return {
            trigger: root.querySelector('[data-pjx-select-trigger]'),
            panel: root.querySelector('[data-pjx-select-panel]'),
            label: root.querySelector('.pjx-select__label'),
            native: root.querySelector('select'),
        };
    }

    // Keyed by root, not panel: the panel is a child of root (unlike the
    // tooltip's tip, a sibling of its trigger), so moving the whole root
    // keeps the panel's absolute positioning relative to it intact and
    // `.closest('[data-pjx-select]')` lookups keep resolving wherever it lands.
    const portalled = new WeakMap();

    function isPortalled(root) {
        return root.dataset.pjxSelectPortal !== undefined;
    }

    /**
     * Offset from viewport coordinates to a fixed element's containing block:
     * the viewport, or an ancestor that holds fixed boxes (a transform,
     * translate, filter, contain, will-change and more, such as an app's own
     * on a dialog). A probe beside the element shows where that block starts.
     */
    function containingBlockOffset(el) {
        const probe = document.createElement('div');
        // Important, so no app style on an empty div can move or hide it.
        probe.style.cssText = 'position: fixed !important; inset: 0 auto auto 0 !important;'
            + ' margin: 0 !important; display: block !important; transform: none !important;'
            + ' translate: none !important;';
        el.after(probe);
        const rect = probe.getBoundingClientRect();
        probe.remove();
        return { x: rect.left, y: rect.top };
    }

    // Moving an element blurs whatever inside it has focus, so focus is put
    // back after `move`: lost, it would fall to the page, and Escape there
    // closes the whole dialog instead of the panel.
    function keepFocus(root, move) {
        const focused = root.contains(document.activeElement) ? document.activeElement : null;
        move();
        if (focused) focused.focus({ preventScroll: true });
    }

    function portalRoot(root) {
        if (!isPortalled(root) || portalled.has(root)) return;
        const rect = root.getBoundingClientRect();
        // Marks the root's place without taking room: a swap that replaces
        // the content around it removes the mark too.
        const mark = document.createComment('pjx-select');
        root.before(mark);
        portalled.set(root, {
            parent: root.parentElement,
            mark: mark,
            rect: rect,
            home: root.parentElement.getBoundingClientRect(),
        });
        // Fixed positioning at the pre-move rect keeps the trigger visually in
        // place even though it's no longer a descendant of its original,
        // possibly clipping, ancestor.
        root.style.position = 'fixed';
        root.style.width = rect.width + 'px';
        // A modal dialog sits in the top layer, above all of body: a root on
        // body would paint behind it, out of reach.
        keepFocus(root, () => (root.closest('dialog:modal') || document.body).appendChild(root));
        // Measured after the move: the new parent decides the containing block.
        const origin = containingBlockOffset(root);
        root.style.left = rect.left - origin.x + 'px';
        root.style.top = rect.top - origin.y + 'px';
    }

    function unportalRoot(root) {
        const entry = portalled.get(root);
        if (!entry) return;
        portalled.delete(root);
        root.style.position = '';
        root.style.left = '';
        root.style.top = '';
        root.style.width = '';
        // Its place swapped away, the root has nowhere to go back to.
        // A detached region still has the mark, and may be put back.
        if (entry.mark.parentNode) keepFocus(root, () => entry.mark.replaceWith(root));
        else root.remove();
    }

    // A portalled root is fixed where it stood, so when its old parent moves
    // (a modal sliding in) it is moved by as much, less what it moved along.
    function follow(root) {
        const entry = portalled.get(root);
        const home = entry.parent.getBoundingClientRect();
        const rect = root.getBoundingClientRect();
        const left = entry.rect.left + home.left - entry.home.left;
        const top = entry.rect.top + home.top - entry.home.top;
        root.style.left = parseFloat(root.style.left) + left - rect.left + 'px';
        root.style.top = parseFloat(root.style.top) + top - rect.top + 'px';
    }

    function position(panel, trigger) {
        const t = trigger.getBoundingClientRect();
        // Stretched triggers (width: 100%) would otherwise leave the panel
        // sized to its own content instead of matching the control it opens
        // from; set it before measuring so the flip/clamp math below sees the
        // width the panel will actually render at.
        panel.style.width = t.width + 'px';
        const p = panel.getBoundingClientRect();
        const result = pjx.popoverPosition({
            trigger: { top: t.top, left: t.left, width: t.width, height: t.height },
            panel: { width: p.width, height: p.height },
            viewport: { width: window.innerWidth, height: window.innerHeight },
            align: 'start',
        });
        // A prior open may have left inline coordinates behind; drop them so a
        // since-fixed layout falls back to the CSS default, then reapply the
        // width match dropped along with them.
        panel.removeAttribute('style');
        panel.style.width = t.width + 'px';
        if (result.adjusted !== true) return;
        panel.style.left = result.left + 'px';
        panel.style.top = result.top + 'px';
    }

    function open(root, quiet) {
        const parts = partsOf(root);
        if (!parts.panel || !parts.panel.hidden) return;
        portalRoot(root);
        parts.panel.hidden = false;
        if (parts.trigger) {
            parts.trigger.setAttribute('aria-expanded', 'true');
            // Measured after unhiding (a hidden panel has no box) but in the
            // same synchronous block, so the unpositioned panel never paints.
            position(parts.panel, parts.trigger);
        }
        // App code opening the panel leaves focus where it is.
        if (quiet) return;
        const filter = root.querySelector('[data-pjx-select-filter]');
        if (filter) filter.focus();
    }

    function close(root) {
        const parts = partsOf(root);
        if (!parts.panel || parts.panel.hidden) return;
        parts.panel.hidden = true;
        parts.panel.removeAttribute('style');
        // Reopening starts from the whole list: a stale query would silently
        // hide options the user never chose to filter out.
        const filter = root.querySelector('[data-pjx-select-filter]');
        if (filter) {
            filter.value = '';
            applyFilter(root, '');
        }
        if (parts.trigger) parts.trigger.setAttribute('aria-expanded', 'false');
        unportalRoot(root);
    }

    function isMultiple(root) {
        return root.hasAttribute('data-multiple');
    }

    function selectedOptions(root) {
        return Array.prototype.slice.call(
            root.querySelectorAll('[data-pjx-select-option][aria-selected="true"]')
        );
    }

    function selectedValues(root) {
        return selectedOptions(root).map(function (option) {
            return option.getAttribute('data-value');
        });
    }

    function labelOf(option) {
        return option.textContent.trim();
    }

    // Visual-only: option buttons are hidden, never deselected, and the native
    // <select> keeps every one of its options so a submit still posts them.
    function applyFilter(root, query) {
        const needle = query.trim().toLowerCase();
        root.querySelectorAll('[data-pjx-select-option]').forEach(function (option) {
            option.hidden = needle !== '' && labelOf(option).toLowerCase().indexOf(needle) === -1;
        });
    }

    // The native <select>'s own `invalid` event (fired on a failed
    // constraint check, e.g. reportValidity()) can't usefully anchor a
    // validation bubble to a hidden control, so its failure is mirrored onto
    // the visible trigger instead.
    function clearInvalid(parts) {
        if (!parts.trigger) return;
        parts.trigger.removeAttribute('aria-invalid');
        parts.trigger.classList.remove('pjx-select--invalid');
    }

    // The native <select> is the form's source of truth in both modes, so it is
    // re-derived from the option buttons rather than patched incrementally.
    function syncNative(root, parts, silent) {
        if (!parts.native) return;
        const values = selectedValues(root);
        Array.prototype.forEach.call(parts.native.options, function (nativeOption) {
            nativeOption.selected = values.indexOf(nativeOption.value) !== -1;
        });
        // A single select with every option unselected falls back to its
        // first one; -1 keeps its value honestly empty.
        if (!isMultiple(root) && !values.length) parts.native.selectedIndex = -1;
        if (silent) return;
        // The .selected writes above are silent IDL property sets, unlike a
        // real user pick, so nothing downstream (hx-trigger="change
        // from:select", a vanilla change listener) hears about them otherwise.
        parts.native.dispatchEvent(new Event('input', { bubbles: true }));
        parts.native.dispatchEvent(new Event('change', { bubbles: true }));
    }

    // Mirrors the template's trigger branch: 2+ selections become a chip row,
    // 0 or 1 stay plain text. Chips are built node-by-node with textContent so
    // a label containing markup can never become markup.
    function renderTrigger(root, parts) {
        if (!parts.label) return;
        const chosen = selectedOptions(root);
        if (chosen.length < 2) {
            parts.label.textContent = chosen.length
                ? labelOf(chosen[0])
                : root.getAttribute('data-placeholder') || '';
            return;
        }
        const row = document.createElement('span');
        row.className = 'pjx-select__chips';
        chosen.forEach(function (option) {
            const chip = document.createElement('span');
            chip.className = 'pjx-chip-input__chip';
            const label = document.createElement('span');
            label.className = 'pjx-chip-input__label';
            label.textContent = labelOf(option);
            chip.appendChild(label);
            row.appendChild(chip);
        });
        parts.label.textContent = '';
        parts.label.appendChild(row);
    }

    function toggle(root, option) {
        const parts = partsOf(root);
        const next = option.getAttribute('aria-selected') !== 'true';
        option.setAttribute('aria-selected', next ? 'true' : 'false');
        const box = option.querySelector('.pjx-select__checkbox');
        if (box) box.checked = next;
        syncNative(root, parts);
        renderTrigger(root, parts);
        clearInvalid(parts);
    }

    function select(root, value) {
        const parts = partsOf(root);
        root.querySelectorAll('[data-pjx-select-option]').forEach(function (opt) {
            const isIt = opt.getAttribute('data-value') === value;
            opt.setAttribute('aria-selected', isIt ? 'true' : 'false');
        });
        syncNative(root, parts);
        renderTrigger(root, parts);
        clearInvalid(parts);
    }

    // A select opened while a modal slides in is placed again when it ends.
    document.addEventListener('animationend', function (e) {
        document.querySelectorAll('[data-pjx-select-portal]').forEach(function (root) {
            const entry = portalled.get(root);
            if (!entry || !e.target.contains(entry.parent)) return;
            follow(root);
            const parts = partsOf(root);
            if (parts.trigger) position(parts.panel, parts.trigger);
        });
    });

    document.addEventListener('click', function (e) {
        const option = e.target.closest('[data-pjx-select-option]');
        if (option) {
            const root = rootOf(option);
            // A disabled select never opens its panel, so this branch is
            // unreachable while disabled — the guard just makes that explicit.
            if (root && !root.hasAttribute('data-disabled')) {
                if (isMultiple(root)) {
                    // Multi-select stays open: picking several values from one
                    // opening is the whole point of the mode.
                    toggle(root, option);
                } else {
                    select(root, option.getAttribute('data-value'));
                    // The picked option hides with the panel, and focus with
                    // it would fall to the page, so it goes to the trigger.
                    dismiss(root);
                }
            }
            return;
        }
        const trigger = e.target.closest('[data-pjx-select-trigger]');
        const targetRoot = trigger ? rootOf(trigger) : null;
        // Close every open select whose root doesn't contain the click, also
        // when clicking another select's trigger (opening B closes A).
        document.querySelectorAll('[data-pjx-select]').forEach(function (root) {
            if (root === targetRoot) return;
            if (!root.contains(e.target)) close(root);
        });
        if (!targetRoot || targetRoot.hasAttribute('data-disabled')) return;
        const panel = targetRoot.querySelector('[data-pjx-select-panel]');
        if (panel && panel.hidden) open(targetRoot);
        else close(targetRoot);
    });

    document.addEventListener('input', function (e) {
        const filter = e.target.closest('[data-pjx-select-filter]');
        if (!filter) return;
        const root = rootOf(filter);
        if (root) applyFilter(root, filter.value);
    });

    // `invalid` doesn't bubble, so it's only observable on the capture phase.
    document.addEventListener('invalid', function (e) {
        if (e.target.tagName !== 'SELECT') return;
        const root = rootOf(e.target);
        if (!root) return;
        // The native <select> is hidden, so the browser can't anchor its own
        // validation bubble to it; the trigger stands in for it instead.
        e.preventDefault();
        const parts = partsOf(root);
        if (!parts.trigger) return;
        parts.trigger.setAttribute('aria-invalid', 'true');
        parts.trigger.classList.add('pjx-select--invalid');
        parts.trigger.focus();
    }, true);

    // --- keyboard navigation -------------------------------------------
    // Option buttons are natively focusable, so focus moves with .focus()
    // alone; no roving tabindex. A select panel is a transient popup whose
    // only tab stop is the trigger, unlike a tablist that must stay in the
    // page's tab order with exactly one active tab.

    function visibleOptions(root) {
        return Array.prototype.slice.call(
            root.querySelectorAll('[data-pjx-select-option]:not([hidden]):not([disabled])')
        );
    }

    function moveFocus(root, from, delta) {
        const options = visibleOptions(root);
        if (!options.length) return;
        const at = options.indexOf(from);
        // An unknown `from` (focus in the filter box, or a node the filter
        // just hid) enters the list from whichever end the caller is heading.
        const next = at === -1
            ? (delta > 0 ? 0 : options.length - 1)
            : (at + delta + options.length) % options.length;
        options[next].focus();
    }

    function focusEdge(root, last) {
        const options = visibleOptions(root);
        if (!options.length) return;
        options[last ? options.length - 1 : 0].focus();
    }

    let typeAhead = '';
    let typeAheadTimer = null;

    function pushTypeAhead(ch) {
        typeAhead += ch;
        if (typeAheadTimer) clearTimeout(typeAheadTimer);
        // A pause means the next keystroke starts a new word, not a longer
        // prefix of the old one.
        typeAheadTimer = setTimeout(function () {
            typeAhead = '';
            typeAheadTimer = null;
        }, 500);
        return typeAhead;
    }

    function typeAheadTarget(root, from, needle) {
        const options = visibleOptions(root);
        if (!options.length) return null;
        const start = options.indexOf(from);
        const prefix = needle.toLowerCase();
        // Search starts *after* the focused option so repeating a letter
        // cycles through the options sharing that initial.
        for (let step = 1; step <= options.length; step += 1) {
            const option = options[(start + step + options.length) % options.length];
            if (labelOf(option).toLowerCase().indexOf(prefix) === 0) return option;
        }
        return null;
    }

    function dismiss(root) {
        const trigger = root.querySelector('[data-pjx-select-trigger]');
        close(root);
        // A `change` handler may have sent focus on; only reclaim what closing
        // the panel would otherwise drop.
        const held = root.contains(document.activeElement) || document.activeElement === document.body;
        if (trigger && held) trigger.focus();
    }

    function commitOption(root, option) {
        if (isMultiple(root)) {
            // Multi-select stays open and keeps focus put, so the next Enter
            // lands on the option the user is still looking at.
            toggle(root, option);
            return;
        }
        select(root, option.getAttribute('data-value'));
        dismiss(root);
    }

    function onTriggerKey(e, root) {
        if (e.key === 'ArrowDown' || e.key === 'ArrowUp' || e.key === 'Enter' || e.key === ' ') {
            e.preventDefault();
            open(root);
            // A searchable panel already took focus itself (open() focuses
            // the filter when present); only a plain option list needs the
            // trigger's own arrow-direction focus here.
            if (root.querySelector('[data-pjx-select-filter]')) return;
            const options = visibleOptions(root);
            if (!options.length) return;
            options[e.key === 'ArrowUp' ? options.length - 1 : 0].focus();
        }
    }

    document.addEventListener('keydown', function (e) {
        if (e.isComposing) return;
        if (!e.target.closest) return;
        const root = rootOf(e.target);
        if (!root || root.hasAttribute('data-disabled')) return;

        if (e.key === 'Escape') {
            e.preventDefault();
            dismiss(root);
            return;
        }

        const option = e.target.closest('[data-pjx-select-option]');
        if (!option) {
            // The filter box owns its own keystrokes: its `input` listener is
            // the search, so type-ahead would only fight it.
            if (e.target.closest('[data-pjx-select-filter]')) {
                if (e.key === 'ArrowDown') {
                    e.preventDefault();
                    focusEdge(root, false);
                }
                return;
            }
            if (e.target.closest('[data-pjx-select-trigger]')) onTriggerKey(e, root);
            return;
        }

        if (e.key === 'ArrowDown' || e.key === 'ArrowUp') {
            e.preventDefault();
            moveFocus(root, option, e.key === 'ArrowDown' ? 1 : -1);
            return;
        }
        if (e.key === 'Home' || e.key === 'End') {
            e.preventDefault();
            focusEdge(root, e.key === 'End');
            return;
        }
        if (e.key === 'Enter' || e.key === ' ') {
            e.preventDefault();
            commitOption(root, option);
            return;
        }
        if (e.key.length === 1 && !e.ctrlKey && !e.metaKey && !e.altKey) {
            const target = typeAheadTarget(root, option, pushTypeAhead(e.key));
            // No match leaves focus alone; the buffer still holds, so the
            // user can back out of a typo by pausing.
            if (target) {
                e.preventDefault();
                target.focus();
            }
        }
    });

    // --- public API ----------------------------------------------------

    // The root itself, never resolved upward from a descendant: a call aimed
    // at the wrong element fails loudly instead of acting on its select.
    function checkRoot(name, root) {
        if (!(root instanceof Element) || !root.matches('[data-pjx-select]')) {
            throw new Error('pjx.select.' + name + ': expected a select root ([data-pjx-select])');
        }
    }

    /**
     * Return a select's value: the selected option's data-value, or "" when
     * nothing is selected.
     *
     * Takes the select root, the element carrying data-pjx-select. A multiple
     * select returns a new array of the selected values in option order, []
     * when none. Throws when root is anything else.
     */
    function getValue(root) {
        checkRoot('get', root);
        const values = selectedValues(root);
        if (isMultiple(root)) return values;
        return values.length ? values[0] : '';
    }

    /**
     * Select the options matching value, then fire input and change once.
     *
     * Takes the select root, the value (a list for a multiple select; a
     * non-list counts as one item) and optional { silent: true }, which fires
     * no events. Values compare as strings; one with no option, or null,
     * selects nothing. The option states, checkboxes, native <select> and
     * trigger label are all updated before the events fire. Focus and an
     * open panel stay as they are, and a disabled select changes too.
     * Throws when root is not a select root.
     */
    function setValue(root, value, options) {
        checkRoot('set', root);
        const parts = partsOf(root);
        const items = isMultiple(root) && Array.isArray(value) ? value : [value];
        const wanted = items
            .filter(function (item) { return item !== null && item !== undefined; })
            .map(String);
        root.querySelectorAll('[data-pjx-select-option]').forEach(function (option) {
            const on = wanted.indexOf(option.getAttribute('data-value')) !== -1;
            option.setAttribute('aria-selected', on ? 'true' : 'false');
            const box = option.querySelector('.pjx-select__checkbox');
            if (box) box.checked = on;
        });
        renderTrigger(root, parts);
        // A required select set to nothing is still invalid.
        if (selectedOptions(root).length) clearInvalid(parts);
        // Last, so a change listener already sees the new value and label.
        syncNative(root, parts, options && options.silent);
    }

    /**
     * Open a select's panel, as a click on its trigger does.
     *
     * Takes the select root. A portal select moves out as on a click; other
     * open selects stay open, and an open panel is left as it is. Focus does
     * not move. Returns false, changing nothing, when the select is disabled.
     * Throws when root is not a select root.
     */
    function openPanel(root) {
        checkRoot('open', root);
        if (root.hasAttribute('data-disabled')) return false;
        open(root, true);
        return true;
    }

    /**
     * Close a select's panel, as an outside click does.
     *
     * Takes the select root. The filter is cleared and a portal select goes
     * back to its place; a closed panel is left as it is. Focus in the panel
     * moves to the trigger, focus anywhere else stays. Returns true, also on
     * a disabled select. Throws when root is not a select root.
     */
    function closePanel(root) {
        checkRoot('close', root);
        const parts = partsOf(root);
        // A hidden panel cannot keep focus, and focus dropped to the page
        // inside a modal dialog would let Escape close the dialog.
        const inPanel = parts.panel && parts.panel.contains(document.activeElement);
        close(root);
        if (inPanel && parts.trigger) parts.trigger.focus();
        return true;
    }

    pjx.select = { get: getValue, set: setValue, open: openPanel, close: closePanel };
}());
