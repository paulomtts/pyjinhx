(function () {
    window.pjx = window.pjx || {};
    // The namespace is the guard: a second copy of the script (an htmx swap
    // re-running it, or two pickers shipping it) finds it and returns before
    // binding, so the document listeners below exist once per page.
    if (window.pjx.rosterPicker) return;
    window.pjx.rosterPicker = {
        placement: placement,
        values: values,
        open: open,
        close: close,
        focus: focus,
        clear: clear,
    };

    // Focus this script moves (Escape, a pick or a remove handing it back to
    // the box) is not the user arriving, so it must not reopen the list.
    // focus() dispatches focusin synchronously, so the mark only has to
    // outlive that call.
    let quietInput = null;

    // htmx gives focus back after any swap (a target, out-of-band or
    // htmx.swap()) that replaced the focused element, to the new element
    // with the same id, in the same task as the removal. A box that gets
    // focus that way is the one the user was already in, not one they
    // arrived at, so it stays closed, as a box that kept its focus would.
    // The box focus last left is kept until the next focusin or microtask.
    let leftInput = null;

    // A portal picker's open list lives on body, or on the modal dialog that
    // holds the picker, outside the picker, so the two find each other here
    // instead of through the tree. Keyed by both the picker and its mount,
    // each to one { picker, mount, parent, next, gap }: parent is the search
    // box the mount came from, next its old next sibling, gap how far under
    // the box it hung there.
    const portalled = new WeakMap();

    // The entry of the portaled list el is in, if it is in one.
    function entryOf(el) {
        const mount = el.closest('.pjx-roster-picker__results');
        return mount && portalled.get(mount);
    }

    function pickerOf(el) {
        const entry = entryOf(el);
        return entry ? entry.picker : el.closest('[data-pjx-roster-picker]');
    }

    // The search box el belongs to, whether el is inside the box or inside
    // its list portaled away.
    function searchOf(el) {
        const entry = entryOf(el);
        return entry ? entry.parent : el.closest('.pjx-roster-picker__search');
    }

    // Null for a disabled picker, which renders no search box.
    function searchInput(picker) {
        return picker.querySelector('.pjx-roster-picker__input');
    }

    function resultsMount(picker) {
        const entry = portalled.get(picker);
        return entry ? entry.mount : picker.querySelector('.pjx-roster-picker__results');
    }

    // Only each chip's own hidden input: an app's control nested in a chip's
    // slot can share the class, and template chips are not live DOM.
    function chippedValues(picker) {
        const inputs = picker.querySelectorAll(
            '.pjx-roster-picker__chips > [data-pjx-roster-chip] > .pjx-roster-picker__chip-input'
        );
        return Array.from(inputs, (input) => input.value);
    }

    function isOpen(input) {
        return input.getAttribute('aria-expanded') === 'true';
    }

    /**
     * Decide which side of its search box an open list goes on, and how tall it may grow there.
     *
     * Takes the search box's {top, bottom}, the list's height, the clipping
     * box's {top, bottom} and the gap between search box and list, all in
     * viewport px, and returns {above, room}. Not part of the documented API:
     * exposed only so a unit test can call the shipped code, as
     * pjx.popoverPosition is.
     */
    function placement(search, listHeight, box, gap) {
        const below = box.bottom - search.bottom - gap;
        const above = search.top - box.top - gap;
        // popoverPosition flips only when the panel fits above, so a list
        // taller than both sides is offered at the roomier side's height.
        const answer = pjx.popoverPosition({
            trigger: {
                top: search.top - box.top,
                left: 0,
                width: 0,
                height: search.bottom - search.top,
            },
            panel: { width: 0, height: Math.max(0, Math.min(listHeight, Math.max(below, above))) },
            viewport: { width: 0, height: box.bottom - box.top },
            gap: gap,
        });
        const goesAbove = answer.placement === 'above';
        return { above: goesAbove, room: Math.max(0, goesAbove ? above : below) };
    }

    // Only the vertical extent: the list stays left:0; right:0 under its box.
    // body and html pass their overflow on to the viewport, the starting box,
    // and their own rects only span the content, so they are not walked.
    function clippingBox(search) {
        let top = 0;
        let bottom = window.innerHeight;
        for (
            let el = search.parentElement;
            el && el !== document.body && el !== document.documentElement;
            el = el.parentElement
        ) {
            if (getComputedStyle(el).overflowY === 'visible') continue;
            const rect = el.getBoundingClientRect();
            top = Math.max(top, rect.top);
            bottom = Math.min(bottom, rect.bottom);
        }
        return { top: top, bottom: bottom };
    }

    const PORTAL_STYLES = ['position', 'left', 'right', 'top', 'bottom', 'width'];

    function clearPlacement(mount) {
        mount.classList.remove('pjx-roster-picker__results--above');
        mount.style.removeProperty('--pjx-roster-picker-room');
        if (portalled.has(mount)) {
            PORTAL_STYLES.forEach((name) => mount.style.removeProperty(name));
        }
    }

    // The gap is measured while the mount still hangs at home: away from home
    // the CSS offset no longer places it, so a theme's offset is kept from here.
    function portal(picker, mount) {
        if (!picker.hasAttribute('data-pjx-roster-picker-portal') || portalled.has(mount)) {
            return;
        }
        const parent = mount.parentElement;
        const entry = {
            picker: picker,
            mount: mount,
            parent: parent,
            next: mount.nextSibling,
            gap: mount.getBoundingClientRect().top - parent.getBoundingClientRect().bottom,
        };
        portalled.set(picker, entry);
        portalled.set(mount, entry);
        // A modal dialog sits in the top layer, above all of body: a list on
        // body would paint behind it, out of reach.
        (picker.closest('dialog:modal') || document.body).appendChild(mount);
    }

    // Forgotten before the move: a focused row can lose focus in it, and a
    // close that runs from that focusout must find nothing left to undo.
    function unportal(mount) {
        const entry = portalled.get(mount);
        if (!entry) return;
        portalled.delete(mount);
        portalled.delete(entry.picker);
        entry.parent.insertBefore(mount, entry.next);
    }

    // Where a fixed mount's left, top and bottom count from, in viewport px:
    // its containing block, the viewport or an ancestor that holds fixed
    // boxes (a transform, translate, filter, contain, will-change and more,
    // such as an app's own on a dialog). A probe beside the mount shows it.
    function fixedFrame(mount) {
        const probe = document.createElement('div');
        // Important, so no app style on an empty div can move or hide it.
        probe.style.cssText = 'position: fixed !important; inset: 0 auto 0 0 !important;'
            + ' margin: 0 !important; display: block !important; width: 0 !important;'
            + ' transform: none !important; translate: none !important;';
        mount.after(probe);
        const rect = probe.getBoundingClientRect();
        probe.remove();
        return { left: rect.left, top: rect.top, bottom: rect.bottom };
    }

    // Fixed away from home, the list no longer follows its box, so it is put
    // where it would hang at home if nothing clipped it: under the box, as wide.
    function hangBelow(mount, rect, gap, frame) {
        mount.style.position = 'fixed';
        mount.style.left = rect.left - frame.left + 'px';
        mount.style.right = 'auto';
        mount.style.width = rect.width + 'px';
        mount.style.top = rect.bottom + gap - frame.top + 'px';
        mount.style.bottom = 'auto';
    }

    // Cleared first, so the list is measured at its default: below, capped
    // only by the max-h token. Runs in the same task as the unhide, so no
    // frame paints the unplaced list.
    function place(picker) {
        const input = searchInput(picker);
        if (!input || !isOpen(input)) return;
        const mount = resultsMount(picker);
        clearPlacement(mount);
        const search = input.closest('.pjx-roster-picker__search');
        const rect = search.getBoundingClientRect();
        const entry = portalled.get(mount);
        const frame = entry && fixedFrame(mount);
        if (entry) hangBelow(mount, rect, entry.gap, frame);
        const list = mount.getBoundingClientRect();
        // Measured, not assumed, so a theme that moves the list stays right.
        const gap = list.top - rect.bottom;
        // Away from home no ancestor of the box holds the list, so only the
        // viewport clips it.
        const box = entry ? { top: 0, bottom: window.innerHeight } : clippingBox(search);
        const answer = placement(rect, list.height, box, gap);
        mount.classList.toggle('pjx-roster-picker__results--above', answer.above);
        mount.style.setProperty('--pjx-roster-picker-room', answer.room + 'px');
        if (entry && answer.above) {
            mount.style.top = 'auto';
            mount.style.bottom = frame.bottom - rect.top + gap + 'px';
        }
    }

    // Every open and close goes through here, so the input's aria-expanded
    // and the mount's hidden never disagree. Closing only hides the rows,
    // drops the placement so the next open starts clean, and brings a
    // portaled list home.
    function setOpen(picker, open) {
        const input = searchInput(picker);
        if (!input) return;
        input.setAttribute('aria-expanded', open ? 'true' : 'false');
        const mount = resultsMount(picker);
        mount.hidden = !open;
        if (open) {
            portal(picker, mount);
            place(picker);
        } else {
            clearPlacement(mount);
            unportal(mount);
        }
    }

    function quietFocus(input) {
        quietInput = input;
        try {
            input.focus();
        } finally {
            quietInput = null;
        }
    }

    // A row is hidden exactly while its value is chipped, whether or not the
    // route honoured exclude.
    function syncRows(picker) {
        const mount = resultsMount(picker);
        // A disabled picker renders no list.
        if (!mount) return;
        const chipped = chippedValues(picker);
        mount.querySelectorAll('[data-pjx-roster-pick]').forEach((row) => {
            row.hidden = chipped.includes(row.dataset.value);
        });
    }

    // A single-item picker swaps its chip instead of refusing, and a
    // disabled one takes no picks, so neither is ever full.
    function isFull(picker) {
        const max = Number(picker.dataset.maxItems);
        return (
            !picker.hasAttribute('data-disabled') &&
            max > 1 &&
            chippedValues(picker).length >= max
        );
    }

    // The markup renders a full picker this way already, so only a pick, a
    // remove or a swap has to keep it in step.
    function syncCap(picker) {
        const full = isFull(picker);
        const input = searchInput(picker);
        if (input) input.disabled = full;
        picker.querySelector('.pjx-roster-picker__hint').hidden = !full;
    }

    // The browser validates this one input, not the chips, so it has to
    // follow every pick and remove. :scope > because a control in a chip's
    // slot could share the class. A picker that is not required has none.
    function syncValidity(picker) {
        const validity = picker.querySelector(':scope > .pjx-roster-picker__validity');
        if (validity) validity.value = chippedValues(picker).join(',');
    }

    // A swap changes the chips without a pick or a remove, so whatever runs
    // after one brings rows, cap and validity back in step together.
    function syncSelection(picker) {
        syncRows(picker);
        syncCap(picker);
        syncValidity(picker);
    }

    // Only the browser's invalid event marks a picker, and a pick is the
    // answer to it, so a pick is the one thing that clears the mark. A
    // remove leaves it alone either way.
    function clearInvalid(picker) {
        picker.classList.remove('pjx-roster-picker--invalid');
        const input = searchInput(picker);
        if (input) input.removeAttribute('aria-invalid');
    }

    // Every event starts at the picker, even from a portaled row, so one
    // listener on the picker or the page hears it. False means a listener
    // refused it.
    function fire(picker, name, detail, cancelable) {
        return picker.dispatchEvent(
            new CustomEvent(name, { bubbles: true, cancelable: cancelable, detail: detail })
        );
    }

    // Read after the DOM change, so listeners see the selection as it now is.
    function announceChange(picker) {
        fire(picker, 'pjx:roster-picker:change', { values: chippedValues(picker) }, false);
    }

    function pickRow(picker, row) {
        const value = row.dataset.value;
        // The box is disabled at the cap, so this is only a stale row's click.
        if (isFull(picker)) return;
        if (chippedValues(picker).includes(value)) return;
        const template = row.nextElementSibling;
        const source =
            template instanceof HTMLTemplateElement &&
            template.content.querySelector('[data-pjx-roster-chip]');
        // A stale or hand-built row without its chip has nothing to add.
        if (!source) return;
        // Asked before anything moves, so a refusal leaves the list as it was.
        if (!fire(picker, 'pjx:roster-picker:before-pick', { value }, true)) return;
        const chip = document.importNode(source, true);
        chip.querySelector(':scope > .pjx-roster-picker__chip-input').name = picker.dataset.name;
        const chips = picker.querySelector('.pjx-roster-picker__chips');
        // A single-item picker swaps its one chip rather than refusing.
        if (picker.dataset.maxItems === '1') chips.replaceChildren(chip);
        else chips.append(chip);
        clearInvalid(picker);
        syncRows(picker);
        setOpen(picker, false);
        const input = searchInput(picker);
        if (input) input.value = '';
        // Before focus moves, so focus is never left on a box just disabled.
        syncCap(picker);
        // A full picker's box is disabled, so the new chip's remove button is
        // the next useful stop. Not the box, so it cannot reopen the list.
        const remove = isFull(picker) && chip.querySelector('[data-pjx-roster-remove]');
        if (remove) remove.focus();
        else if (input && !input.disabled) quietFocus(input);
        syncValidity(picker);
        fire(picker, 'pjx:roster-picker:pick', { value }, false);
        announceChange(picker);
    }

    // Only the mount's live rows: template content is not searched.
    function isListed(picker, value) {
        const rows = resultsMount(picker).querySelectorAll('[data-pjx-roster-pick]');
        return Array.from(rows).some((row) => row.dataset.value === value);
    }

    function removeChip(picker, chip) {
        const value = chip.querySelector(':scope > .pjx-roster-picker__chip-input').value;
        // Asked while the chip is still there, so a refusal has nothing to undo.
        if (!fire(picker, 'pjx:roster-picker:before-remove', { value }, true)) return;
        const next = chip.nextElementSibling;
        chip.remove();
        syncRows(picker);
        // Before the focus below, which a still-disabled box would refuse.
        syncCap(picker);
        const input = searchInput(picker);
        // The kept rows were fetched with this value excluded, so a route that
        // honoured exclude left it out; only a fresh search can bring it back.
        if (input && !isListed(picker, value)) input.removeAttribute('data-last-query');
        const nextRemove = next && next.querySelector('[data-pjx-roster-remove]');
        if (nextRemove) nextRemove.focus();
        else if (input) quietFocus(input);
        syncValidity(picker);
        fire(picker, 'pjx:roster-picker:remove', { value }, false);
        announceChange(picker);
    }

    // The input's hx-trigger turns roster-picker-open into a debounced search
    // for whatever the box already holds.
    function openByUser(input) {
        const picker = pickerOf(input);
        if (!picker || input.disabled || isOpen(input)) return;
        setOpen(picker, true);
        input.dispatchEvent(new Event('roster-picker-open'));
    }

    // The root itself, never resolved upward from a descendant: a call aimed
    // at the wrong element fails loudly instead of acting on its picker.
    function checkRoot(name, root) {
        if (!(root instanceof Element) || !root.matches('[data-pjx-roster-picker]')) {
            throw new Error(
                'pjx.rosterPicker.' + name +
                    ': expected a roster picker root ([data-pjx-roster-picker])'
            );
        }
    }

    /**
     * Return a picker's selection: each chip's value, in chip order.
     *
     * Takes the picker root, the element carrying data-pjx-roster-picker, and
     * returns a fresh array, the same list pjx:roster-picker:change carries.
     * Throws when root is anything else.
     */
    function values(root) {
        checkRoot('values', root);
        return chippedValues(root);
    }

    // A disabled picker renders no box and a full one disables it; a user
    // cannot open either, and a list there could take no pick.
    function usableInput(picker) {
        const input = searchInput(picker);
        return input && !input.disabled ? input : null;
    }

    /**
     * Open a picker's list and search for the box's text, as a user's click does.
     *
     * Takes the picker root. A reopen over the text the kept list was
     * fetched for sends no request, and an already open list is left as it
     * is. Focus does not move. Returns false, changing nothing, when the
     * picker is disabled, has no search box, or is full. Throws when root is
     * not a picker root.
     */
    function open(root) {
        checkRoot('open', root);
        const input = usableInput(root);
        if (!input) return false;
        openByUser(input);
        return true;
    }

    /**
     * Close a picker's list, keeping its rows and bringing a portaled list home.
     *
     * Takes the picker root. Closing a closed list changes nothing. Focus
     * does not move. Returns false, changing nothing, when the picker is
     * disabled, has no search box, or is full. Throws when root is not a
     * picker root.
     */
    function close(root) {
        checkRoot('close', root);
        if (!usableInput(root)) return false;
        setOpen(root, false);
        return true;
    }

    /**
     * Put focus in a picker's search box without opening its list.
     *
     * Takes the picker root. An open list stays open; afterwards a click or
     * typing opens a closed one, as after Escape. Returns false, moving
     * nothing, when the picker is disabled, has no search box, or is full.
     * Throws when root is not a picker root.
     */
    function focus(root) {
        checkRoot('focus', root);
        const input = usableInput(root);
        if (!input) return false;
        quietFocus(input);
        return true;
    }

    // How often each box has been cleared, and the count when each search was
    // asked for: a search asked for before a clear is about what it cleared.
    const clears = new WeakMap();
    const askedAt = new WeakMap();

    function clearCount(input) {
        return clears.get(input) || 0;
    }

    // Whether a search was asked for before its box was last cleared.
    function isStale(input, trigger) {
        return askedAt.has(trigger) && askedAt.get(trigger) !== clearCount(input);
    }

    // Puts the search back to never having run: the next open asks again, and
    // nothing already asked for can fill the list.
    function forgetSearch(picker, input) {
        clears.set(input, clearCount(input) + 1);
        const mount = resultsMount(picker);
        // A row about to be removed would take the focus with it.
        if (mount && mount.contains(document.activeElement)) quietFocus(input);
        if (input.value !== '') input.value = '';
        input.removeAttribute('data-last-query');
        if (isOpen(input)) setOpen(picker, false);
        // A disabled picker renders no list.
        if (mount) mount.replaceChildren();
    }

    /**
     * Empty a picker: its chips, the typed text, the result rows and any
     * search still on its way, and close the list.
     *
     * Takes the picker root, like values(). The next open searches again.
     * Fires one pjx:roster-picker:change with [] when chips were removed,
     * none otherwise, and no remove events. Focus moves to the search box,
     * without opening the list, only when it was in a removed chip. A
     * disabled picker is emptied too. Throws when root is not a picker root.
     */
    function clear(root) {
        checkRoot('clear', root);
        const input = searchInput(root);
        if (input) forgetSearch(root, input);
        if (chippedValues(root).length === 0) return;
        const chips = root.querySelector('.pjx-roster-picker__chips');
        // Read before the chips go: a removed element holds no focus.
        const focusWasInChip = chips.contains(document.activeElement);
        chips.replaceChildren();
        syncSelection(root);
        if (input && focusWasInChip) quietFocus(input);
        announceChange(root);
    }

    // An event can target document itself, which has no closest or matches.
    function isSearchInput(target) {
        return target instanceof Element && target.matches('.pjx-roster-picker__input');
    }

    // A press that moves focus out closes the list only once the press has
    // ended, after its click: the list must not vanish from under the press
    // before the click lands on what it was aimed at. A touch tap moves focus
    // after its pointerup (the browser's compatibility mousedown), so the
    // press stays live past the pointerup, until its click; a tap that never
    // clicks ends on a timer. A press that never ends (a context menu, a
    // drag, a window switch) ends on the next key, contextmenu, dragstart,
    // pointercancel or window blur.
    const PRESS_FALLBACK_MS = 400;
    let press = null; // { inside: the search box the press began in or in its list, or null }
    let closeAfterPress = null;
    let pressTimer = null;

    document.addEventListener('focusout', function (event) {
        if (isSearchInput(event.target)) {
            const input = event.target;
            leftInput = input;
            queueMicrotask(function () {
                if (leftInput === input) leftInput = null;
            });
        }
        if (!(event.target instanceof Element)) return;
        const search = searchOf(event.target);
        const to = event.relatedTarget;
        // Into the box's own list, portaled or not, is not leaving.
        if (!search || (to instanceof Element && searchOf(to) === search)) return;
        const picker = pickerOf(search);
        if (!picker) return;
        if (press) closeAfterPress = picker;
        else setOpen(picker, false);
    });

    document.addEventListener('pointerdown', function (event) {
        clearTimeout(pressTimer);
        const inside = event.target instanceof Element && searchOf(event.target);
        press = { inside: inside || null };
    }, true);

    // Focus that lands on a box during a press begun anywhere else is the
    // browser's doing, not the user arriving: a press held while a swap
    // replaces its picker can drop focus into the new box.
    document.addEventListener('focusin', function (event) {
        const input = event.target;
        const left = leftInput;
        leftInput = null;
        if (!isSearchInput(input) || input === quietInput) return;
        if (left && !left.isConnected && left.id === input.id) return;
        if (press && press.inside !== searchOf(input)) return;
        openByUser(input);
    });

    function endPress() {
        if (!press) return;
        clearTimeout(pressTimer);
        const inside = press.inside;
        const picker = closeAfterPress;
        press = null;
        closeAfterPress = null;
        if (!picker) return;
        // Deferred a task, so every click handler of this press has run first.
        setTimeout(function () {
            const input = searchInput(picker);
            // A press inside this picker's box and list keeps it open even
            // when it moved focus nowhere (a tap on the list's padding, or on
            // a row in a browser whose buttons take no focus on press): the
            // open list gets back the focus it needs.
            if (inside && pickerOf(inside) === picker && input && isOpen(input)) {
                const active = document.activeElement;
                if (!active || searchOf(active) !== inside) quietFocus(input);
                return;
            }
            setOpen(picker, false);
        }, 0);
    }

    document.addEventListener('click', endPress, true);
    document.addEventListener('pointerup', function () {
        clearTimeout(pressTimer);
        if (press) pressTimer = setTimeout(endPress, PRESS_FALLBACK_MS);
    }, true);

    ['pointercancel', 'contextmenu', 'dragstart', 'keydown'].forEach(function (type) {
        document.addEventListener(type, endPress, true);
    });
    // Not capturing and not on document: those would also hear every
    // element's own blur, and input.blur() would end the press it defers to.
    window.addEventListener('blur', endPress);

    // invalid does not bubble, so only a capture listener sees it. The
    // validity input is clipped to 1px, so the browser's own bubble and
    // focus would land on nothing visible; the box takes the focus and the
    // mark stands in for the bubble, as PJXSelect does for its hidden
    // select. Only the picker's own input, as in syncValidity. A disabled
    // picker has no box and is left alone.
    document.addEventListener('invalid', function (event) {
        if (!(event.target instanceof Element)) return;
        if (!event.target.matches('[data-pjx-roster-picker] > .pjx-roster-picker__validity')) return;
        const picker = pickerOf(event.target);
        const input = picker && searchInput(picker);
        if (!input) return;
        event.preventDefault();
        input.setAttribute('aria-invalid', 'true');
        picker.classList.add('pjx-roster-picker--invalid');
        quietFocus(input);
    }, true);

    // A box that already has focus fires no focusin, so after Escape only the
    // click itself can reopen it. The click that just focused a box finds it
    // open already and does nothing.
    document.addEventListener('click', function (event) {
        if (isSearchInput(event.target)) openByUser(event.target);
    });

    // Typing already searches through the input's own hx-trigger, so opening
    // here must not ask a second time.
    document.addEventListener('input', function (event) {
        if (!isSearchInput(event.target) || isOpen(event.target)) return;
        const picker = pickerOf(event.target);
        if (picker) setOpen(picker, true);
    });

    document.addEventListener('keydown', function (event) {
        if (event.key !== 'Escape' || !(event.target instanceof Element)) return;
        const search = searchOf(event.target);
        const picker = search && pickerOf(search);
        const input = picker && searchInput(picker);
        // A closed list leaves Escape alone, so the next press reaches an
        // enclosing dialog and closes that instead.
        if (!input || !isOpen(input)) return;
        event.preventDefault();
        // Stopped here so a window or dialog listener never sees the press
        // that only closed the list.
        event.stopPropagation();
        setOpen(picker, false);
        // A row focused inside the now-hidden list would strand the keyboard.
        if (event.target !== input) quietFocus(input);
    });

    document.addEventListener('keydown', function (event) {
        if (event.key !== 'ArrowDown' || !isSearchInput(event.target)) return;
        const picker = pickerOf(event.target);
        if (!picker || !isOpen(event.target)) return;
        // A chipped value's row stays in the list hidden, and focus() on a
        // hidden button does nothing, so the press would be swallowed.
        const row = resultsMount(picker).querySelector('[data-pjx-roster-pick]:not([hidden])');
        if (!row) return;
        event.preventDefault();
        row.focus();
    });

    // closest, not the target: the press usually lands on the row's label or
    // avatar. Enter and Space on a focused row arrive as a click too.
    document.addEventListener('click', function (event) {
        if (!(event.target instanceof Element)) return;
        const row = event.target.closest('[data-pjx-roster-pick]');
        const picker = row && pickerOf(row);
        if (picker) pickRow(picker, row);
    });

    // A swap can bring rows for values already chipped: a route that ignored
    // exclude, or a later page. A swap of the chips moves the cap and the
    // validity too. The paging sentinel swaps outerHTML, so htmx settles the
    // new page inside the mount, not the mount itself. The first open placed
    // an empty mount, so the side is decided again on the rows.
    document.addEventListener('htmx:afterSettle', function (event) {
        if (!(event.target instanceof Element)) return;
        const picker = pickerOf(event.target);
        if (!picker) return;
        syncSelection(picker);
        place(picker);
    });

    // A swap that takes a picker away would leave its portaled list behind,
    // still holding the picker's results id. Closed first, the list goes
    // home and leaves with its picker. contains() counts the target itself.
    // A response htmx will not swap (an error) takes nothing away.
    document.addEventListener('htmx:beforeSwap', function (event) {
        const target = event.detail.target;
        if (!event.detail.shouldSwap || !(target instanceof Element)) return;
        document.querySelectorAll('[data-pjx-roster-picker-portal]').forEach((picker) => {
            if (portalled.has(picker) && target.contains(picker)) setOpen(picker, false);
        });
        // An outerHTML swap with an empty answer settles nothing, so htmx
        // fires no afterSettle for a chip it removes that way. The swap's own
        // change to the DOM is the signal instead, whenever htmx makes it.
        // The parent, so a removed target is seen too. A picker the swap
        // replaces is left to its successor's afterSettle.
        const picker = pickerOf(target);
        if (!picker || target.contains(picker)) return;
        const observer = new MutationObserver(function () {
            observer.disconnect();
            syncSelection(picker);
        });
        observer.observe(target.parentNode, { childList: true, subtree: true });
    });

    function placeOpenPickers() {
        document
            .querySelectorAll('.pjx-roster-picker__input[aria-expanded="true"]')
            .forEach((input) => {
                const picker = pickerOf(input);
                if (picker) place(picker);
            });
    }

    window.addEventListener('resize', placeOpenPickers);

    // A list opened while a modal slides in was placed by a search box that
    // had not arrived yet, so it is placed again when the slide ends.
    document.addEventListener('animationend', placeOpenPickers);

    // scroll does not bubble, so only a capture listener hears an ancestor's.
    // A list scrolling its own rows moves nothing it is placed against. The
    // page's own scroll targets document, which has no closest.
    document.addEventListener('scroll', function (event) {
        if (event.target instanceof Element && event.target.closest('.pjx-roster-picker__results')) {
            return;
        }
        placeOpenPickers();
    }, true);

    document.addEventListener('click', function (event) {
        if (!(event.target instanceof Element)) return;
        const button = event.target.closest('[data-pjx-roster-remove]');
        const chip = button && button.closest('[data-pjx-roster-chip]');
        const picker = chip && pickerOf(chip);
        if (picker) removeChip(picker, chip);
    });

    // In the capture phase, so the count is read before htmx starts its delay.
    ['input', 'roster-picker-open'].forEach((type) => {
        document.addEventListener(type, (event) => {
            if (isSearchInput(event.target)) askedAt.set(event, clearCount(event.target));
        }, true);
    });

    // Read when the request is built, not at load, so the route sees the
    // chips as they are now and can leave those people out of the rows.
    document.addEventListener('htmx:configRequest', function (event) {
        if (!isSearchInput(event.target)) return;
        const picker = pickerOf(event.target);
        if (picker) event.detail.parameters.exclude = chippedValues(picker).join(',');
    });

    // The query the request sent, not the box's text now: the user may have
    // typed on while it was in flight. A failed or aborted search never set
    // successful, so the rows on screen still answer the old query.
    document.addEventListener('htmx:afterRequest', function (event) {
        if (!isSearchInput(event.target) || event.detail.successful !== true) return;
        if (isStale(event.target, event.detail.requestConfig.triggeringEvent)) return;
        event.target.setAttribute('data-last-query', event.detail.requestConfig.parameters.q);
    });

    // An answer already on its way when the box was cleared is dropped here
    // rather than aborted, which htmx would log as an error.
    document.addEventListener('htmx:beforeSwap', function (event) {
        const config = event.detail.requestConfig;
        if (isSearchInput(config.elt) && isStale(config.elt, config.triggeringEvent)) {
            event.detail.shouldSwap = false;
        }
    });

    // A reopen over the text the kept rows were fetched for has nothing new
    // to ask. Typing always searches, even back to the same text, and an
    // emptied list always asks again. Cancelling here, rather than skipping
    // the dispatch, lets htmx release its hx-sync slot for the next search.
    document.addEventListener('htmx:beforeRequest', function (event) {
        const input = event.target;
        if (!isSearchInput(input)) return;
        const trigger = event.detail.requestConfig.triggeringEvent;
        if (isStale(input, trigger)) {
            event.preventDefault();
            return;
        }
        const picker = pickerOf(input);
        if (
            picker &&
            trigger &&
            trigger.type === 'roster-picker-open' &&
            input.value === input.getAttribute('data-last-query') &&
            resultsMount(picker).childElementCount > 0
        ) {
            event.preventDefault();
        }
    });
})();
