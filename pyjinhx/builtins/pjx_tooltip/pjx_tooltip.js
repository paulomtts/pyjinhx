(function () {
    window.pjx = window.pjx || {};
    if (pjx._tooltipWired) return;
    pjx._tooltipWired = true;
    let activeTip = null;
    let activeRoot = null;
    let activeBackdrop = null;
    let hideTimer = null;
    // The root whose tip Escape dismissed: it stays hidden until the pointer
    // leaves the tooltip or the trigger gets focus again.
    let dismissedRoot = null;
    // Keyed by root, not tip: once portalled the tip is no longer a
    // descendant of root, so root.querySelector('.pjx-tooltip__tip') can no
    // longer find it — every lookup goes through tipFor()/portalled instead.
    const portalled = new WeakMap();
    // Pending unportalTip() timers, keyed by root: show() cancels a root's
    // timer when it reactivates a tip mid fade-out, so a stale timer can't
    // reparent a tip that's visible again.
    const unportalTimers = new WeakMap();

    function isPortalled(root) {
        return root.dataset.pjxTooltipPortal !== undefined;
    }

    function tipFor(root) {
        return root.querySelector('.pjx-tooltip__tip') || (portalled.get(root) || {}).tip || null;
    }

    // The tooltip root a node belongs to. A hoverable root's open tip counts
    // as part of it, because once portalled the tip is no longer inside the
    // root. Any other tip does not, so the pointer still passes through it.
    function rootOf(node) {
        if (!(node instanceof Element)) return null;
        if (activeTip && activeTip.contains(node) && activeRoot.dataset.pjxTooltipHoverable !== undefined) {
            return activeRoot;
        }
        return node.closest('.pjx-tooltip');
    }

    /**
     * Reparent the tip to document.body, or to the open modal dialog that
     * holds it, so it escapes a clipping (or fixed-positioning-containing)
     * ancestor entirely, instead of being clamped into that ancestor's bounds.
     */
    function portalTip(tip, root) {
        if (!isPortalled(root) || portalled.has(root)) return;
        portalled.set(root, { tip, parent: tip.parentElement, next: tip.nextSibling });
        // A modal dialog sits in the top layer, above all of body: a tip on
        // body would paint behind it.
        (root.closest('dialog:modal') || document.body).appendChild(tip);
    }

    function unportalTip(root) {
        const entry = portalled.get(root);
        if (!entry) return;
        portalled.delete(root);
        entry.parent.insertBefore(entry.tip, entry.next);
    }

    function hideBackdrop(backdrop) {
        backdrop.classList.remove('pjx-tooltip__backdrop--visible');
        backdrop.setAttribute('hidden', '');
    }

    function clamp(value, min, max) {
        return Math.max(min, Math.min(value, max));
    }

    /**
     * Bounds the tip must stay inside: the trigger's nearest clipping ancestor,
     * intersected with the viewport. A clipping ancestor (e.g. a wide/tall
     * scrollable table wrapper) can itself extend past the visible window, so
     * clamping to it alone would still let the tip spill off-screen.
     */
    function boundsFor(trigger, portalled) {
        // We synthesize the viewport rect instead of measuring documentElement:
        // its rect tracks content height, which on a long page is far taller
        // than the visible box.
        const viewport = {
            left: 0,
            top: 0,
            right: window.innerWidth,
            bottom: window.innerHeight,
        };
        if (portalled) return viewport;
        let node = trigger.parentElement;
        while (node && node !== document.documentElement) {
            const cs = getComputedStyle(node);
            if (cs.overflowX !== 'visible' || cs.overflowY !== 'visible') {
                const rect = node.getBoundingClientRect();
                return {
                    left: Math.max(rect.left, viewport.left),
                    top: Math.max(rect.top, viewport.top),
                    right: Math.min(rect.right, viewport.right),
                    bottom: Math.min(rect.bottom, viewport.bottom),
                };
            }
            node = node.parentElement;
        }
        return viewport;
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

    function place(tip, root) {
        let placement = root.dataset.pjxTooltipPlacement || 'top';
        const gapRaw = getComputedStyle(document.documentElement)
            .getPropertyValue('--pjx-tooltip-gap')
            .trim();
        const gap = parseInt(gapRaw, 10) || 6;
        const trigger = root.querySelector('.pjx-tooltip__trigger');
        if (!trigger) return;
        const tr = trigger.getBoundingClientRect();
        const tw = tip.offsetWidth;
        const th = tip.offsetHeight;
        const b = boundsFor(trigger, isPortalled(root));
        let top;
        let left;

        // Flip to the opposite side of the same axis when the requested side
        // overflows the bounds and the opposite one actually fits. The checks
        // use the raw bound edges, not the padded ones below: the padding is a
        // last-resort clamp distance, and treating it as the flip threshold
        // would flip placements that are still fully inside the container.
        if (placement === 'top' && tr.top - th - gap < b.top) {
            if (tr.bottom + gap + th <= b.bottom) placement = 'bottom';
        } else if (placement === 'bottom' && tr.bottom + gap + th > b.bottom) {
            if (tr.top - th - gap >= b.top) placement = 'top';
        } else if (placement === 'start' && tr.left - tw - gap < b.left) {
            if (tr.right + gap + tw <= b.right) placement = 'end';
        } else if (placement === 'end' && tr.right + gap + tw > b.right) {
            if (tr.left - tw - gap >= b.left) placement = 'start';
        }

        if (placement === 'bottom') {
            top = tr.bottom + gap;
            left = tr.left + tr.width / 2 - tw / 2;
        } else if (placement === 'start') {
            top = tr.top + tr.height / 2 - th / 2;
            left = tr.left - tw - gap;
        } else if (placement === 'end') {
            top = tr.top + tr.height / 2 - th / 2;
            left = tr.right + gap;
        } else {
            top = tr.top - th - gap;
            left = tr.left + tr.width / 2 - tw / 2;
        }

        left = clamp(left, b.left + 8, b.right - tw - 8);
        top = clamp(top, b.top + 8, b.bottom - th - 8);

        // The bounds clamp above has no notion of the trigger itself, so in
        // the reduced-space case (neither side fully fits) it can push the
        // tip on top of the trigger it's describing. Re-clamp against the
        // trigger's own rect on the axis the chosen placement sits on, even
        // if that pushes the tip further past the bounds edge.
        if (placement === 'top') {
            top = Math.min(top, tr.top - th - gap);
        } else if (placement === 'bottom') {
            top = Math.max(top, tr.bottom + gap);
        } else if (placement === 'start') {
            left = Math.min(left, tr.left - tw - gap);
        } else if (placement === 'end') {
            left = Math.max(left, tr.right + gap);
        }

        const origin = containingBlockOffset(tip);
        tip.style.left = left - origin.x + 'px';
        tip.style.top = top - origin.y + 'px';
    }

    function show(root) {
        const tip = tipFor(root);
        if (!tip) return;
        const backdrop = root.querySelector('.pjx-tooltip__backdrop');
        clearTimeout(hideTimer);
        clearTimeout(unportalTimers.get(root));
        if (activeTip && activeTip !== tip) {
            activeTip.classList.remove('pjx-tooltip__tip--visible');
            activeTip.setAttribute('hidden', '');
            clearTimeout(unportalTimers.get(activeRoot));
            unportalTip(activeRoot);
        }
        if (activeBackdrop && activeBackdrop !== backdrop) hideBackdrop(activeBackdrop);
        activeTip = tip;
        activeRoot = root;
        activeBackdrop = backdrop;
        tip.removeAttribute('hidden');
        // CSS cannot reach a portalled tip through its root, so the tip
        // carries the flag itself.
        tip.toggleAttribute('data-pjx-tooltip-hoverable', root.dataset.pjxTooltipHoverable !== undefined);
        portalTip(tip, root);
        if (backdrop) backdrop.removeAttribute('hidden');
        const trig = root.querySelector('.pjx-tooltip__trigger'); if (trig && tip.id) trig.setAttribute('aria-describedby', tip.id);
        requestAnimationFrame(() => {
            // Visibility first, position second. place() measures live layout,
            // and a throw inside a rAF callback is swallowed by the browser,
            // abandoning the rest of the callback: with the ordering reversed
            // any measurement that misbehaves would leave the tip with its
            // hidden attribute already removed but no visible class, i.e.
            // permanently invisible. A bad measurement must cost the tip its
            // position, never its visibility.
            tip.classList.add('pjx-tooltip__tip--visible');
            if (backdrop) backdrop.classList.add('pjx-tooltip__backdrop--visible');
            place(tip, root);
        });
    }

    function hide(root, delay = 80) {
        const tip = tipFor(root);
        if (!tip) return;
        const backdrop = root.querySelector('.pjx-tooltip__backdrop');
        hideTimer = setTimeout(() => {
            tip.classList.remove('pjx-tooltip__tip--visible');
            tip.setAttribute('hidden', '');
            // Defer unportalTip() until the fade-out transition has actually
            // finished: reparenting synchronously here changes the tip's
            // layout box (unconstrained body -> clamped narrow ancestor)
            // while it's still visibly fading, producing a reflow mid-fade.
            unportalTimers.set(root, setTimeout(() => unportalTip(root), 120));
            if (backdrop) hideBackdrop(backdrop);
            if (activeTip === tip) {
                activeTip = null;
                activeRoot = null;
            }
            if (activeBackdrop === backdrop) activeBackdrop = null;
        }, delay);
    }

    document.addEventListener('focusin', (e) => {
        const root = e.target.closest('.pjx-tooltip');
        if (!root || !root.contains(e.target)) return;
        if (!e.target.closest('.pjx-tooltip__trigger')) return;
        dismissedRoot = null;
        show(root);
    });

    document.addEventListener('focusout', (e) => {
        const root = e.target.closest('.pjx-tooltip');
        if (!root) return;
        setTimeout(() => {
            // Focus moving into this root's own hoverable tip, portalled out
            // of the root (a press on a link in it), is not leaving.
            const active = document.activeElement;
            if (root.contains(active) || rootOf(active) === root) return;
            // A dismissal lasts only while the focus it was made under does.
            if (dismissedRoot === root) dismissedRoot = null;
            hide(root);
        }, 0);
    });

    document.addEventListener('mouseover', (e) => {
        const root = rootOf(e.target);
        if (!root || root === dismissedRoot) return;
        show(root);
    });

    document.addEventListener('mouseout', (e) => {
        const root = rootOf(e.target);
        if (!root || root.contains(e.relatedTarget) || rootOf(e.relatedTarget) === root) return;
        if (dismissedRoot === root) dismissedRoot = null;
        hide(root);
    });

    // Escape dismisses the open tip where it is. The press is
    // spent on the tip: a dialog around it would otherwise close on it too.
    document.addEventListener('keydown', (e) => {
        if (e.key !== 'Escape' || !activeTip || !activeTip.classList.contains('pjx-tooltip__tip--visible')) return;
        e.preventDefault();
        dismissedRoot = activeRoot;
        hide(activeRoot, 0);
    });

    // showModal() focuses the first control, often a tooltip trigger, while
    // a drawer box is still sliding in: the tip was placed by a trigger that
    // had not arrived yet, so it is placed again when the slide ends.
    document.addEventListener('animationend', (e) => {
        if (activeTip && activeRoot && e.target.contains(activeRoot)) place(activeTip, activeRoot);
    });

    window.addEventListener(
        'scroll',
        () => {
            if (activeTip && activeRoot && activeTip.classList.contains('pjx-tooltip__tip--visible')) {
                place(activeTip, activeRoot);
            }
        },
        true
    );
}());
