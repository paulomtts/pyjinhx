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
// file unchanged. tests/unit/builtins/test_pjx_popover.py fails if the two drift.

(function () {
    window.pjx = window.pjx || {};
    if (pjx.popover) return;

    const DISMISSIBLE = '.pjx-notification, .pjx-alert, dialog.pjx-modal, dialog.pjx-drawer, [data-pjx-popover-panel]';

    // Keyed by root, not panel: once portalled the panel is no longer a
    // descendant of root, so root.querySelector('[data-pjx-popover-panel]')
    // can no longer find it — every lookup goes through the maps below.
    const portalled = new WeakMap();
    // Companion to `portalled`, which a WeakMap can't enumerate: lets the
    // scroll-close handler below walk every root currently portalled.
    const portalledRoots = new Set();
    // Reverse of `portalled`: rootOf()/triggerFor() are handed the panel,
    // not the root, and closest() stops working the moment it moves.
    const panelRoot = new WeakMap();

    function fire(el, name, detail, cancelable) {
        return el.dispatchEvent(new CustomEvent(name, {
            bubbles: true, cancelable: Boolean(cancelable), detail: detail || {},
        }));
    }

    function rootFor(panel) {
        return panel.closest('[data-pjx-popover]') || panelRoot.get(panel) || null;
    }

    function rootOf(panel) {
        return rootFor(panel) || panel;
    }

    function triggerFor(panel) {
        const root = rootFor(panel);
        return root ? root.querySelector('[data-pjx-toggle]') : null;
    }

    function resolvePanel(idOrEl) {
        if (typeof idOrEl === 'string') return document.getElementById(idOrEl);
        return idOrEl;
    }

    // PJXDropdown runs on this controller with its own class name.
    function alignOf(root) {
        const end = root.matches('.pjx-popover--align-end, .pjx-dropdown--align-end');
        return end ? 'end' : 'start';
    }

    function isPortalled(root) {
        return root.dataset.pjxPopoverPortal !== undefined;
    }

    /**
     * Reparent the panel to document.body, or to the open modal dialog that
     * holds it, so it escapes a clipping ancestor entirely, instead of being
     * clamped into that ancestor's bounds.
     */
    function portalPanel(panel, root) {
        if (!isPortalled(root) || portalled.has(root)) return;
        portalled.set(root, { panel, parent: panel.parentElement, next: panel.nextSibling });
        panelRoot.set(panel, root);
        portalledRoots.add(root);
        // A modal dialog sits in the top layer, above all of body: a panel on
        // body would paint behind it, out of reach.
        (root.closest('dialog:modal') || document.body).appendChild(panel);
    }

    function unportalPanel(root) {
        const entry = portalled.get(root);
        if (!entry) return;
        portalled.delete(root);
        portalledRoots.delete(root);
        if (entry.parent.isConnected) {
            entry.parent.insertBefore(entry.panel, entry.next);
        } else {
            // The host that used to hold this panel is gone — nothing to
            // restore it into, so drop it rather than leave it dangling,
            // attached to document.body forever with no way back.
            entry.panel.remove();
        }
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

    function position(panel, root, trigger) {
        // A prior open may have left inline left/top/right on this panel (it
        // was adjusted then). Drop the whole style attribute so a since-fixed
        // layout falls back to the CSS default instead of keeping stale
        // coordinates around.
        panel.removeAttribute('style');
        // Away from its trigger the CSS offsets no longer place the panel, so
        // it is fixed at the trigger's viewport position instead. Set before
        // measuring: a fixed box can size differently from an absolute one.
        const moved = portalled.has(root);
        if (moved) panel.style.position = 'fixed';
        const t = trigger.getBoundingClientRect();
        const p = panel.getBoundingClientRect();
        const result = pjx.popoverPosition({
            trigger: { top: t.top, left: t.left, width: t.width, height: t.height },
            panel: { width: p.width, height: p.height },
            viewport: { width: window.innerWidth, height: window.innerHeight },
            align: alignOf(root),
        });
        if (moved) {
            const origin = containingBlockOffset(panel);
            panel.style.left = t.left + result.left - origin.x + 'px';
            panel.style.top = t.top + result.top - origin.y + 'px';
            return;
        }
        // Nothing further to write when the primitive lands on the static CSS
        // default — an untouched panel keeps the stylesheet in charge, and its
        // rendered markup stays byte-identical to a popover that never needed
        // flipping.
        if (result.adjusted !== true) return;
        panel.style.left = result.left + 'px';
        panel.style.top = result.top + 'px';
        // The align-end rule sets right:0, which would otherwise win the
        // horizontal placement back off the inline left we just wrote.
        panel.style.right = 'auto';
    }

    function open(idOrEl, reason, trigger) {
        const panel = resolvePanel(idOrEl);
        if (!panel || !panel.hidden) return false;
        const target = rootOf(panel);
        const detail = { reason: reason || 'api', trigger: trigger || null };
        if (!fire(target, 'pjx:popover:before-open', detail, true)) return false;
        panel.hidden = false;
        portalPanel(panel, target);
        const t = trigger || triggerFor(panel);
        if (t) t.setAttribute('aria-expanded', 'true');
        // Measured after unhiding (a hidden panel has no box) but in the same
        // synchronous block, so the browser never paints the unpositioned panel.
        if (t) position(panel, target, t);
        fire(target, 'pjx:popover:open', detail);
        return true;
    }

    function close(idOrEl, reason, trigger) {
        const panel = resolvePanel(idOrEl);
        if (!panel || panel.hidden) return false;
        const target = rootOf(panel);
        const detail = { reason: reason || 'api', trigger: trigger || null };
        if (!fire(target, 'pjx:popover:before-close', detail, true)) return false;
        panel.hidden = true;
        // Drop any inline position left by open() so a closed panel never
        // carries stale coordinates that outlive the layout that produced them.
        panel.removeAttribute('style');
        unportalPanel(target);
        const t = trigger || triggerFor(panel);
        if (t) t.setAttribute('aria-expanded', 'false');
        fire(target, 'pjx:popover:close', detail);
        return true;
    }

    function toggle(idOrEl, reason, trigger) {
        const panel = resolvePanel(idOrEl);
        if (!panel) return false;
        return panel.hidden ? open(panel, reason, trigger) : close(panel, reason, trigger);
    }

    function panelForToggle(toggleEl) {
        const explicit = toggleEl.getAttribute('data-pjx-toggle');
        if (explicit) return document.getElementById(explicit);
        const root = toggleEl.closest('[data-pjx-popover]');
        if (!root) return null;
        const entry = portalled.get(root);
        return entry ? entry.panel : root.querySelector('[data-pjx-popover-panel]');
    }

    document.addEventListener('click', (e) => {
        const closer = e.target.closest('[data-pjx-close]');
        if (closer) {
            const dismissible = closer.closest(DISMISSIBLE);
            if (dismissible && dismissible.hasAttribute && dismissible.hasAttribute('data-pjx-popover-panel')) {
                close(dismissible, 'trigger', closer);
                return;
            }
            // Nearest dismissible is another kind (modal, drawer, alert, notification) —
            // fall through to the outside-close loop WITHOUT toggling; no open popover
            // panel would have the click inside its root anyway.
        }
        const toggleEl = e.target.closest('[data-pjx-toggle]');
        const targetPanel = toggleEl ? panelForToggle(toggleEl) : null;
        // Close every open panel whose root doesn't contain the click —
        // also when clicking a trigger (so opening B closes A; nested popovers survive).
        document.querySelectorAll('[data-pjx-popover-panel]:not([hidden])').forEach((panel) => {
            if (panel === targetPanel) return;
            // A portalled panel is no longer a descendant of its root, so a
            // click inside it must also count as "inside" — otherwise it
            // reads as an outside click and closes the popover on itself.
            if (!rootOf(panel).contains(e.target) && !panel.contains(e.target)) {
                close(panel, 'backdrop', null);
            }
        });
        if (toggleEl && targetPanel) toggle(targetPanel, 'trigger', toggleEl);
    });

    document.addEventListener('keydown', (e) => {
        if (e.key === 'Enter' || e.key === ' ') {
            const toggleEl = e.target.closest('div[data-pjx-toggle][role="button"]');
            if (toggleEl) {
                e.preventDefault();
                const panel = panelForToggle(toggleEl);
                if (panel) toggle(panel, 'trigger', toggleEl);
                return;
            }
        }
        if (e.key !== 'Escape') return;
        const panels = document.querySelectorAll('[data-pjx-popover-panel]:not([hidden])');
        if (!panels.length) return;
        const dialog = e.target.closest ? e.target.closest('dialog') : null;
        let spent = false;
        panels.forEach((panel) => {
            // Focus in a panel that hides would be lost, so it goes back to
            // the trigger.
            const hadFocus = panel.contains(document.activeElement);
            const t = triggerFor(panel);
            if (!close(panel, 'escape', null)) return;
            if (hadFocus && t) t.focus();
            if (rootOf(panel).closest('dialog') === dialog) spent = true;
        });
        // A press that closed a panel in the dialog it came from is spent on
        // it: that dialog would otherwise close on it too. A panel left open
        // behind a dialog does not keep that dialog open.
        if (spent) e.preventDefault();
    });

    window.addEventListener(
        'scroll',
        (e) => {
            // A portalled panel doesn't reposition on scroll the way a
            // tooltip's tip does — it would just detach visually from a
            // trigger scrolling out from under it — so scrolling anywhere
            // but inside the panel itself closes it instead.
            portalledRoots.forEach((root) => {
                const entry = portalled.get(root);
                if (entry && !entry.panel.contains(e.target)) {
                    close(entry.panel, 'scroll', null);
                }
            });
        },
        true
    );

    // A panel opened while a modal slides in was placed by a trigger that
    // had not arrived yet, so it is placed again when the slide ends.
    document.addEventListener('animationend', (e) => {
        portalledRoots.forEach((root) => {
            const entry = portalled.get(root);
            const trigger = root.querySelector('[data-pjx-toggle]');
            if (entry && trigger && e.target.contains(root)) position(entry.panel, root, trigger);
        });
    });

    pjx.popover = { open: open, close: close, toggle: toggle };
}());
