(function () {
  window.pjx = window.pjx || {};
  // Loading the asset twice must keep the first namespace, so state a page
  // already attached to it survives.
  if (!window.pjx.graph) {
    window.pjx.graph = {};
  }
  const graph = window.pjx.graph;
  // A second load keeps the first engine, so its instances stay reachable.
  if (graph.mount) {
    return;
  }

  const d3 = __pjxD3;
  const instances = new WeakMap();
  const canvases = new WeakMap();
  // Aborted when a stage is dropped: everything the stage started outside
  // its own elements listens to it, so one abort stops all of it.
  const lives = new WeakMap();
  // Each stage's panel history, newest id last. Kept by the root, not the
  // panel, so a panel swapped in later carries on where the old one left off.
  const histories = new WeakMap();
  // Each stage's one path for a membership change. Kept off the instance, which
  // is public, so an app goes through pjx.graph.groups and its checks.
  const groupChanges = new WeakMap();
  // Each stage's one path for fitting a group, kept off the instance too.
  const groupFits = new WeakMap();
  // Each stage's one path for collapsing a group, the one its buttons take.
  const groupCollapses = new WeakMap();
  // Room left around the nodes when a fit frames them.
  const FIT_PAD = 48;
  // How long reveal() and restoreView() take to move the view.
  const GLIDE_MS = 200;
  // A press that moves no further than this, in screen pixels, is a click.
  const DRAG_SLOP = 4;
  // Room left on a side groups.fit is not told about.
  const GROUP_PAD = 24;
  // One arrow-key press moves or resizes a focused group this far, in world
  // pixels, so a press means the same at any zoom; with Alt it is 1.
  const KEY_STEP = 10;
  const ARROWS = {
    ArrowLeft: { x: -1, y: 0 }, ArrowRight: { x: 1, y: 0 },
    ArrowUp: { x: 0, y: -1 }, ArrowDown: { x: 0, y: 1 },
  };
  // Pressing these inside a node uses them; it never drags the node.
  const INTERACTIVE = 'input, textarea, select, button, a[href], [contenteditable]';
  // The direction a port's edges leave or enter it, by its data-side.
  const SIDES = {
    top: { x: 0, y: -1 }, right: { x: 1, y: 0 }, bottom: { x: 0, y: 1 }, left: { x: -1, y: 0 },
  };
  const OPPOSITE = { top: 'bottom', right: 'left', bottom: 'top', left: 'right' };

  // One control step; two steps double or halve the scale.
  const ZOOM_STEP = Math.SQRT2;
  const SVG_NS = 'http://www.w3.org/2000/svg';
  // Gives each mounted stage its own path-id prefix, so ids never collide
  // across stages, whatever edge ids the app reuses.
  let stageCount = 0;

  function part(parent, selector, direct) {
    // PJXGraph's own parts are direct children, so a nested graph never
    // satisfies them; the nodes slot may be wrapped by the app.
    const found = parent.querySelector(direct ? ':scope > ' + selector : selector);
    if (!found) {
      throw new Error('pjx.graph.mount: [data-pjx-graph] stage is missing ' + selector);
    }
    return found;
  }

  function scaleBound(root, name, fallback) {
    const raw = root.getAttribute('data-pjx-graph-scale-' + name);
    return raw === null ? fallback : Number(raw);
  }

  function scaleExtent(root) {
    const min = scaleBound(root, 'min', 0.2);
    const max = scaleBound(root, 'max', 2);
    // NaN fails every comparison, so a non-numeric attribute lands here too.
    if (!(min > 0 && min <= max && Number.isFinite(max))) {
      throw new Error('pjx.graph.mount: invalid scale range ' + min + '..' + max);
    }
    return [min, max];
  }

  // A press pans only from empty canvas: nodes, ports and edges will have
  // their own drags, and controls outside the viewport are buttons.
  function isBackground(target, canvas, viewport) {
    if (target === canvas) return true;
    if (!viewport.contains(target) || target.closest('[data-node-id]')) return false;
    const plane = target.closest('svg.pjx-graph__edge-plane');
    return !plane || plane === target;
  }

  // A group's body takes no pointer events, so a press on its empty area
  // lands on the group element itself, and that press pans. Matched on the
  // target itself, not closest, so the tab, ports and cards keep their own
  // presses; a group of a nested stage is left to that stage.
  function isOwnGroupBox(target, root) {
    return target.matches('[data-pjx-graph-group]')
      && target.closest('[data-pjx-graph]') === root;
  }

  // Delegated, so controls swapped in later work without rebinding. A
  // control in a nested stage belongs to that stage's own listener, and the
  // values are matched one by one so a name like "constructor" is no step.
  function listenForControls(root, canvas, instance, signal) {
    canvas.addEventListener('click', (event) => {
      const control = event.target.closest('[data-pjx-graph-zoom], [data-pjx-graph-fit]');
      if (!control || !canvas.contains(control)
          || control.closest('[data-pjx-graph]') !== root) return;
      if (control.hasAttribute('data-pjx-graph-fit')) {
        instance.fit();
        return;
      }
      const value = control.getAttribute('data-pjx-graph-zoom');
      if (value === 'in') instance.zoomBy(1);
      else if (value === 'out') instance.zoomBy(-1);
    }, { signal: signal });
  }

  // Delegated, like the controls. A click is judged by its nearest node
  // inside this viewport: a node of a nested stage is left to that stage,
  // while the nested stage's own background still lies inside one of ours.
  function listenForSelection(root, canvas, viewport, plane, choose, deselect, signal) {
    canvas.addEventListener('click', (event) => {
      const target = event.target;
      const node = target.closest('[data-node-id]');
      if (node && viewport.contains(node)) {
        // A group's collapse button only collapses it.
        const button = target.closest('[data-pjx-graph-group-collapse]');
        // A marked control does only its own work; a marker around the node is not the node's.
        const marked = target.closest('[data-pjx-graph-no-select]');
        if (node.closest('[data-pjx-graph]') === root && !(button && node.contains(button))
          && !(marked && node.contains(marked))) {
          choose('node', node.getAttribute('data-node-id'));
        }
        return;
      }
      if (target.parentNode === plane && target.classList.contains('pjx-graph__edge-hit')) {
        // An empty id cannot be named in an event, so its edge is not selectable.
        const id = target.getAttribute('data-edge-id');
        if (id) choose('edge', id);
        return;
      }
      if (isBackground(target, canvas, viewport)) deselect();
    }, { signal: signal });
  }

  // Only a group's tab reads the zoom, so it goes on this stage's groups and
  // nowhere else: on the root it would restyle every node at each step, and
  // a stage without groups gets nothing. A nested stage's groups get its own.
  function zoomGroups(root, viewport, k) {
    viewport.querySelectorAll('[data-pjx-graph-group]').forEach((group) => {
      if (group.closest('[data-pjx-graph]') === root) {
        group.style.setProperty('--pjx-graph-zoom', String(k));
      }
    });
  }

  function paint(root, viewport, t) {
    viewport.style.transform = 'translate(' + t.x + 'px, ' + t.y + 'px) scale(' + t.k + ')';
    zoomGroups(root, viewport, t.k);
  }

  // Storage can throw anywhere, even on reading window.localStorage, and a
  // broken store must never break pan/zoom.
  function readRecord(key) {
    try {
      const value = JSON.parse(window.localStorage.getItem(key));
      return value && typeof value === 'object' && !Array.isArray(value) ? value : {};
    } catch (error) {
      return {};
    }
  }

  function writeRecord(key, record) {
    try {
      window.localStorage.setItem(key, JSON.stringify(record));
    } catch (error) {
      // The stage keeps working, just without persistence.
    }
  }

  function saveView(key, t) {
    // Other fields of the record belong to other features and are kept.
    const record = readRecord(key);
    record.view = { x: t.x, y: t.y, k: t.k };
    writeRecord(key, record);
  }

  // The ids of the groups the viewer collapsed. A field that is not a list
  // collapses nothing and an entry that is not a string is skipped, so a
  // broken record never stops a mount.
  function storedCollapsed(record) {
    const ids = record.collapsed;
    return Array.isArray(ids) ? ids.filter((id) => typeof id === 'string') : [];
  }

  function saveCollapsed(key, ids) {
    // Other fields of the record belong to other features and are kept.
    const record = readRecord(key);
    record.collapsed = ids;
    writeRecord(key, record);
  }

  // Ids are the app's strings, so "__proto__" or "constructor" must be read
  // as plain keys, never found on a prototype.
  function own(object, name) {
    return Object.prototype.hasOwnProperty.call(object, name);
  }

  function overridesOf(record) {
    const nodes = record.nodes;
    return nodes && typeof nodes === 'object' && !Array.isArray(nodes) ? nodes : null;
  }

  function usableOverride(o) {
    return o !== null && typeof o === 'object' && Number.isFinite(o.x) && Number.isFinite(o.y)
      && o.base !== null && typeof o.base === 'object'
      && Number.isFinite(o.base.x) && Number.isFinite(o.base.y);
  }

  function saveOverride(key, id, override) {
    const record = readRecord(key);
    const nodes = overridesOf(record) || {};
    // defineProperty, since assigning to "__proto__" would set the prototype.
    Object.defineProperty(nodes, id,
      { value: override, enumerable: true, writable: true, configurable: true });
    record.nodes = nodes;
    writeRecord(key, record);
  }

  // A resized group's stored size, or null.
  function storedSize(key, id) {
    const nodes = overridesOf(readRecord(key));
    const o = nodes && own(nodes, id) ? nodes[id] : null;
    return o !== null && typeof o === 'object' && Number.isFinite(o.w) && Number.isFinite(o.h)
      ? { w: o.w, h: o.h } : null;
  }

  function clampScale(k, extent) {
    return Math.min(extent[1], Math.max(extent[0], k));
  }

  // null, not identity, for an unusable view: only a usable one stops the fit.
  function storedView(record, extent) {
    const view = record.view;
    if (!view || !Number.isFinite(view.x) || !Number.isFinite(view.y)
        || !Number.isFinite(view.k) || view.k <= 0) {
      return null;
    }
    // A view saved under a wider range is pulled into the current one.
    return d3.zoomIdentity.translate(view.x, view.y).scale(clampScale(view.k, extent));
  }

  // Within the slop a press is allowed: d3 pans by any tremble of the pointer,
  // and a press that does not move lands a rounding error away.
  function sameView(a, b) {
    return a.k === b.k && Math.hypot(a.x - b.x, a.y - b.y) <= DRAG_SLOP;
  }

  function attachZoom(root, canvas, viewport, signal) {
    // The view reveal() borrowed: from is what to give back, with the canvas
    // size it was seen at; set is what the engine last put on screen. from is
    // null when nothing is borrowed. held keeps the loan through the person's
    // own moves.
    const loan = {
      from: null, width: 0, height: 0, set: null, heading: null, frame: 0, held: false,
    };
    const extent = scaleExtent(root);
    const storageKey = root.getAttribute('data-pjx-graph-storage-key');
    const key = storageKey ? 'pjx-graph:' + storageKey : null;
    const zoom = d3.zoom()
      .scaleExtent(extent)
      // Wheel zooms from anywhere over the canvas; a press pans from the
      // background or from the empty area of one of this stage's groups.
      .filter((event) => event.type === 'wheel'
        || (!event.ctrlKey && !event.button
          && (isBackground(event.target, canvas, viewport)
            || isOwnGroupBox(event.target, root))))
      .on('zoom', (event) => {
        paint(root, viewport, event.transform);
        // A view the engine did not set is the person's: it stops a glide, and
        // unless the loan is held there is nothing left to give back.
        if (loan.from && !sameView(event.transform, loan.set)) {
          if (loan.held) loan.set = event.transform;
          else loan.from = null;
          loan.heading = null;
          cancelAnimationFrame(loan.frame);
        }
      });
    // Double-click stays free for selection; zoom is the wheel and the controls.
    d3.select(canvas).call(zoom).on('dblclick.zoom', null);
    // d3 lets a wheel at either end of the range scroll the page.
    canvas.addEventListener('wheel', (event) => event.preventDefault(),
      { passive: false, signal: signal });
    const restored = key ? storedView(readRecord(key), extent) : null;
    d3.select(canvas).call(zoom.transform, restored || d3.zoomIdentity);
    signal.addEventListener('abort', () => cancelAnimationFrame(loan.frame));
    return { zoom: zoom, extent: extent, key: key, restored: restored !== null, loan: loan };
  }

  // Listening only now, so the initial view is never written back.
  function settle(root, canvas, view) {
    // A borrowed view is never written, not even by a press that moves nothing.
    if (view.key) {
      view.zoom.on('end', () => {
        if (!view.loan.from) saveView(view.key, d3.zoomTransform(canvas));
      });
    }
    root.setAttribute('data-pjx-graph-ready', '');
  }

  // A graph nested inside a node owns its own nodes.
  function nodesOf(root, viewport) {
    return Array.from(viewport.querySelectorAll('[data-node-id]'))
      .filter((node) => node.closest('[data-pjx-graph]') === root);
  }

  // A graph nested inside a node draws its own edges.
  function edgesOf(root, viewport) {
    return Array.from(viewport.querySelectorAll('[data-pjx-graph-edge]'))
      .filter((edge) => edge.closest('[data-pjx-graph]') === root);
  }

  function coordinate(node, axis) {
    const raw = node.getAttribute('data-' + axis);
    // Number() reads a missing or blank attribute as 0, a position nobody wrote.
    const value = raw === null || raw.trim() === '' ? NaN : Number(raw);
    return Number.isFinite(value) ? value : null;
  }

  // data-x/y are the server's truth; an inline style can be stale, e.g. after
  // a partial swap kept an old node. A group's data-w/h are written too, before
  // any stored size, so a discarded one never leaves a stale size on screen.
  function place(node) {
    ['x', 'y'].forEach((axis) => {
      const value = coordinate(node, axis);
      if (value !== null) node.style.setProperty('--pjx-graph-node-' + axis, value + 'px');
    });
    if (!node.hasAttribute('data-pjx-graph-group')) return;
    ['w', 'h'].forEach((axis) => {
      const value = coordinate(node, axis);
      if (value !== null) node.style.setProperty('--pjx-graph-group-' + axis, value + 'px');
    });
  }

  function moveTo(node, x, y) {
    node.style.setProperty('--pjx-graph-node-x', x + 'px');
    node.style.setProperty('--pjx-graph-node-y', y + 'px');
  }

  // What the user sees: a drop or a resize, else the server's value.
  function painted(el, name) {
    return parseFloat(el.style.getPropertyValue('--pjx-graph-' + name));
  }

  function sizeTo(group, width, height) {
    group.style.setProperty('--pjx-graph-group-w', width + 'px');
    group.style.setProperty('--pjx-graph-group-h', height + 'px');
  }

  // A drop holds while the server still sends the position it was made
  // from. Once the server moves the node, the server wins and the drop is
  // forgotten, so a later return to the old spot cannot bring it back.
  function placeAll(nodes, key) {
    const record = key ? readRecord(key) : {};
    const overrides = overridesOf(record);
    let discarded = false;
    nodes.forEach((node) => {
      place(node);
      const id = node.getAttribute('data-node-id');
      if (!overrides || !own(overrides, id)) return;
      const o = overrides[id];
      if (usableOverride(o) && o.base.x === coordinate(node, 'x')
          && o.base.y === coordinate(node, 'y')) {
        moveTo(node, o.x, o.y);
        // A record from before sizes were stored, or a bad size, is still a drop.
        if (Number.isFinite(o.w) && Number.isFinite(o.h)) sizeTo(node, o.w, o.h);
      } else {
        delete overrides[id];
        discarded = true;
      }
    });
    if (discarded) writeRecord(key, record);
  }

  // A missing attribute reads as empty, as PJXGraphEdges would have written it.
  function attr(el, name) {
    return el.getAttribute(name) || '';
  }

  function svg(tag, attrs) {
    const el = document.createElementNS(SVG_NS, tag);
    Object.keys(attrs).forEach((name) => el.setAttribute(name, attrs[name]));
    return el;
  }

  // How far a control point reaches out of its side: half the gap along that
  // side's axis, and never less than 48.
  function reach(side, p1, p2) {
    const gap = side.x !== 0 ? Math.abs(p2.x - p1.x) : Math.abs(p2.y - p1.y);
    return Math.max(48, gap * 0.5);
  }

  // The four points of a bezier that leaves p1 through side1 and enters p2
  // through side2; a right-to-left pair is the classic horizontal curve. The
  // offset moves only the two control points along the normal, so parallel
  // edges bow apart while their ends stay on the ports.
  function edgeCurve(p1, side1, p2, side2, offset) {
    const reach1 = reach(side1, p1, p2);
    const reach2 = reach(side2, p1, p2);
    const len = Math.hypot(p2.x - p1.x, p2.y - p1.y) || 1;
    const nx = -(p2.y - p1.y) / len * offset;
    const ny = (p2.x - p1.x) / len * offset;
    return [
      p1,
      { x: p1.x + side1.x * reach1 + nx, y: p1.y + side1.y * reach1 + ny },
      { x: p2.x + side2.x * reach2 + nx, y: p2.y + side2.y * reach2 + ny },
      p2,
    ];
  }

  function pathOf(curve) {
    const [p1, c1, c2, p2] = curve;
    return 'M ' + p1.x + ' ' + p1.y
      + ' C ' + c1.x + ' ' + c1.y
      + ', ' + c2.x + ' ' + c2.y
      + ', ' + p2.x + ' ' + p2.y;
  }

  function edgePath(p1, side1, p2, side2, offset) {
    return pathOf(edgeCurve(p1, side1, p2, side2, offset));
  }

  // Where the bezier is at t = 0.5.
  function middleOf(curve) {
    const [p1, c1, c2, p2] = curve;
    return {
      x: (p1.x + 3 * c1.x + 3 * c2.x + p2.x) / 8,
      y: (p1.y + 3 * c1.y + 3 * c2.y + p2.y) / 8,
    };
  }

  // A handle's data-side, or the side its direction leaves or enters by
  // when it has none or an unknown one.
  function sideOf(handle, fallback) {
    const name = handle ? attr(handle, 'data-side') : '';
    return own(SIDES, name) ? name : fallback;
  }

  // Parallel edges between two nodes spread this far apart.
  const FAN_GAP = 26;

  // Centred on zero, so the middle of an odd fan is a plain edge.
  function fanOffset(index, total) {
    return total < 2 ? 0 : (index - (total - 1) / 2) * FAN_GAP;
  }

  // Unordered, so A→B and B→A fan together; JSON keeps any id unambiguous.
  function pairOf(from, to) {
    return JSON.stringify([from, to].sort());
  }

  // A stage inserted mid-layout reports a size that is about to change, so
  // wait until it holds for a frame; a hidden stage never gets one, so give up
  // after ten tries.
  function whenLaidOut(canvas, signal, done) {
    let attempts = 0;
    (function check() {
      const width = canvas.clientWidth;
      const height = canvas.clientHeight;
      requestAnimationFrame(() => {
        // A dropped stage never lays out, and its root must not turn ready.
        if (signal.aborted) return;
        attempts += 1;
        const settled = width > 0 && height > 0
          && width === canvas.clientWidth && height === canvas.clientHeight;
        if (settled || attempts === 10) done(); else check();
      });
    })();
  }

  // What was asked of the view before the stage was first framed.
  function runWaiting(state) {
    const waiting = state.waiting;
    state.waiting = null;
    if (waiting) waiting();
  }

  function createInstance(root, canvas, viewport, plane, view, signal, state) {
    const prefix = 'pjx-graph-edge-' + (++stageCount) + '-';
    // Only the last pass's own elements are cleared, so anything else in the
    // plane survives a redraw.
    let drawn = [];
    // Per end node that an edge or a held wire is drawn over: a copy of those
    // lines inside the node, so the browser stacks it with the node.
    const overs = new Map();
    let overCount = 0;
    // At most one selection, a node or an edge. Kind and id are kept
    // together, so a node and an edge sharing an id are different selections.
    let selected = null;

    // The first of several nodes sharing an id is the one findNode picks.
    function indexNodes() {
      const index = new Map();
      nodesOf(root, viewport).forEach((node) => {
        const id = node.getAttribute('data-node-id');
        if (!index.has(id)) index.set(id, node);
      });
      return index;
    }

    // The raw data-x/y each node was last placed with. Only a node whose
    // pair differs is placed: a swapped-in element has none yet, while
    // placing a kept node the server did not move would snap a drop the
    // user just made without a storage key back to the server position.
    const placedWith = new WeakMap();

    function serverPosition(node) {
      return JSON.stringify([node.getAttribute('data-x'), node.getAttribute('data-y')]);
    }

    function placeChanged() {
      const changed = nodesOf(root, viewport)
        .filter((node) => placedWith.get(node) !== serverPosition(node));
      placeAll(changed, view.key);
      changed.forEach((node) => placedWith.set(node, serverPosition(node)));
    }

    // The aria-describedby the engine last wrote on each node. Only a value
    // it wrote, and that nobody has changed since, is ever replaced or
    // removed, so an app's own always wins.
    const described = new WeakMap();

    function describe(node, titleId) {
      const current = node.getAttribute('aria-describedby');
      if (current !== null && described.get(node) !== current) {
        described.delete(node);
        return;
      }
      if (current === titleId) return;
      if (titleId === null) {
        node.removeAttribute('aria-describedby');
        described.delete(node);
      } else {
        node.setAttribute('aria-describedby', titleId);
        described.set(node, titleId);
      }
    }

    // Points each member at its group's title, so a screen reader says which
    // group a node is in. A group whose markup has no title with an id, or
    // one this stage does not show, describes nobody. The attribute is not
    // watched, so writing it never schedules a reconcile.
    function describeMembers() {
      const nodes = nodesOf(root, viewport);
      const titles = new Map();
      nodes.filter((el) => el.hasAttribute('data-pjx-graph-group')).forEach((group) => {
        const id = group.getAttribute('data-node-id');
        // A nested stage's group in the body has its own title.
        const title = Array.from(group.querySelectorAll('.pjx-graph__group-title[id]'))
          .find((el) => el.id !== '' && el.closest('[data-node-id]') === group);
        if (title && !titles.has(id)) titles.set(id, title.id);
      });
      nodes.filter((el) => !el.hasAttribute('data-pjx-graph-group')).forEach((node) => {
        const named = node.getAttribute('data-pjx-graph-group-member');
        describe(node, named !== null && titles.has(named) ? titles.get(named) : null);
      });
    }

    // The ids of the groups the user has collapsed, starting from the stored
    // ones. Kept by id, so a group the server swaps in again comes back
    // collapsed, and an id no group shows yet is kept and stored again.
    const collapsed = new Set(view.key ? storedCollapsed(readRecord(view.key)) : []);
    // The members the engine hid for a collapse. hidden is the app's too, so
    // only these are ever shown again.
    const hiddenByCollapse = new WeakSet();
    // Groups with no button that the app collapsed by call. Kept by element,
    // so the same group keeps the app's choice over a reconcile.
    const collapsedByCall = new WeakSet();

    // The group's own button; one in a nested stage in its body is not it.
    function collapseButton(group) {
      return Array.from(group.querySelectorAll('[data-pjx-graph-group-collapse]'))
        .find((button) => button.closest('[data-node-id]') === group) || null;
    }

    // Makes the stage show what collapsed says: each collapsed group carries
    // the attribute and aria-expanded="false", and its members are hidden.
    // A member the app hid itself is left to the app. It fires nothing, and
    // writes nothing that already holds, so with no collapsed ids it changes
    // nothing. A collapsed id whose group the stage does not show hides
    // nobody, so a member that left a collapsed group shows again. A group
    // that shows with no button, and that no call collapsed, could never be
    // expanded, so its collapse is forgotten.
    function syncCollapsed() {
      const nodes = nodesOf(root, viewport);
      const folded = new Set();
      let forgot = false;
      nodes.filter((el) => el.hasAttribute('data-pjx-graph-group')).forEach((group) => {
        const id = group.getAttribute('data-node-id');
        if (collapsed.has(id) && !collapseButton(group) && !collapsedByCall.has(group)) {
          collapsed.delete(id);
          forgot = true;
        }
        const on = collapsed.has(id);
        if (on) folded.add(id);
        if (group.hasAttribute('data-pjx-graph-group-collapsed') !== on) {
          group.toggleAttribute('data-pjx-graph-group-collapsed', on);
        }
        const button = collapseButton(group);
        const expanded = on ? 'false' : 'true';
        if (button && button.getAttribute('aria-expanded') !== expanded) {
          button.setAttribute('aria-expanded', expanded);
        }
      });
      nodes.filter((el) => !el.hasAttribute('data-pjx-graph-group')).forEach((node) => {
        const named = node.getAttribute('data-pjx-graph-group-member');
        const hide = named !== null && folded.has(named);
        if (hide && !node.hidden) {
          node.hidden = true;
          hiddenByCollapse.add(node);
        } else if (!hide && hiddenByCollapse.has(node)) {
          node.hidden = false;
          hiddenByCollapse.delete(node);
        }
      });
      if (forgot && view.key) saveCollapsed(view.key, Array.from(collapsed));
    }

    // The one path that collapses or expands a group. Collapse is CSS on the
    // group, so nothing painted or stored has to be put back by hand. The
    // edges are redrawn here, not left to the ResizeObserver; the event goes
    // out once the DOM shows the change. Asking for the state the group is
    // already in changes nothing.
    function setCollapsed(group, on) {
      const id = group.getAttribute('data-node-id');
      if (collapsed.has(id) === on) return false;
      if (on) collapsed.add(id); else collapsed.delete(id);
      if (on && !collapseButton(group)) collapsedByCall.add(group);
      else collapsedByCall.delete(group);
      if (view.key) saveCollapsed(view.key, Array.from(collapsed));
      syncCollapsed();
      redraw();
      reportGroup('collapse', { group: id, collapsed: on }, false);
      return true;
    }

    // Before the edges and any fit, so both see where the nodes show, the
    // groups grown to hold them and the stored collapse. The restore fires
    // nothing: nothing changed for the viewer.
    placeChanged();
    growGroups();
    describeMembers();
    syncCollapsed();
    // Whether the groups have grown around members that had a box.
    let grown = canvas.clientWidth > 0 && canvas.clientHeight > 0;

    // A node that grows or hides, or a canvas that is first shown, moves the
    // anchors without a swap, so edges would stay where they were. The first
    // size of an element is only recorded: it is not a change.
    const sizes = new WeakMap();
    const watched = new Set();
    const resizes = new ResizeObserver((entries) => {
      if (signal.aborted) return;
      let changed = false;
      entries.forEach((entry) => {
        // A removed node reports zero; that is a swap, which reconcile sees.
        if (!entry.target.isConnected) return;
        const size = entry.contentRect.width + 'x' + entry.contentRect.height;
        if (sizes.has(entry.target) && sizes.get(entry.target) !== size) changed = true;
        sizes.set(entry.target, size);
      });
      if (!changed) return;
      // Held like a swap, so nothing moves under the pointer.
      if (gestures > 0) {
        dirty = true;
        return;
      }
      // A stage that mounted hidden had no member boxes to grow its groups
      // around, so they grow when it first shows, before any fit.
      if (!grown && canvas.clientWidth > 0 && canvas.clientHeight > 0) {
        grown = true;
        growGroups();
      }
      // A stage that mounted hidden is framed when it first shows.
      if (!state.framed && canvas.clientWidth > 0 && canvas.clientHeight > 0) {
        state.framed = true;
        fit();
        runWaiting(state);
      }
      drawEdges();
    });
    resizes.observe(canvas);
    signal.addEventListener('abort', () => resizes.disconnect());

    function watchNodes() {
      const live = new Set(nodesOf(root, viewport));
      live.forEach((node) => {
        if (watched.has(node)) return;
        watched.add(node);
        resizes.observe(node);
      });
      watched.forEach((node) => {
        if (live.has(node)) return;
        watched.delete(node);
        resizes.unobserve(node);
      });
    }
    watchNodes();

    // Every edge is redrawn on each reconcile: that keeps every pair's fan
    // correct and is cheap. At 200 edges over 50 nodes a redraw cost about
    // 15 ms, 12.6 ms of it finding nodes rather than drawing, so a redraw
    // indexes the nodes once and findNode reads that index while it runs.
    let index = null;

    // World coordinates are the viewport's untransformed pixels, the space
    // data-x/y are written in, so they do not change with pan/zoom.
    function toWorld(clientX, clientY) {
      const origin = viewport.getBoundingClientRect();
      const k = d3.zoomTransform(canvas).k;
      return { x: (clientX - origin.left) / k, y: (clientY - origin.top) / k };
    }

    // Compared as strings, so ids need no CSS escaping. Outside a redraw the
    // DOM is read live, so a node the app has just added is found at once.
    function findNode(id) {
      if (index) return index.get(id) || null;
      return nodesOf(root, viewport)
        .find((node) => node.getAttribute('data-node-id') === id) || null;
    }

    function boxOf(node) {
      const rect = node.getBoundingClientRect();
      const at = toWorld(rect.left, rect.top);
      return { x: at.x, y: at.y, width: node.offsetWidth, height: node.offsetHeight };
    }

    function box(id) {
      const node = findNode(id);
      return node && boxOf(node);
    }

    // A graph nested in the node may have a port with the same key.
    function handlesOf(node, direction) {
      return Array.from(node.querySelectorAll('[data-pjx-graph-port="' + direction + '"]'))
        .filter((el) => el.closest('[data-node-id]') === node);
    }

    function centreOf(handle) {
      // The ports straddle the edge with a transform, which offsetLeft ignores.
      const rect = handle.getBoundingClientRect();
      return toWorld(rect.left + rect.width / 2, rect.top + rect.height / 2);
    }

    // Where an edge meets node id, and the side it crosses there. A port key
    // with no handle falls back to the middle of the direction's own side, so
    // an unkeyed in-end is the left middle, as it always was. A group's is its
    // in-port, since a growth may have pinned that away from the middle.
    function edgeEnd(id, direction, port) {
      const node = findNode(id);
      if (!node) return null;
      const handle = port === '' && direction === 'in'
        ? (node.hasAttribute('data-pjx-graph-group') && handlesOf(node, 'in')[0]) || null
        : handlesOf(node, direction).find((el) => el.getAttribute('data-port') === port);
      const fallback = direction === 'in' ? 'left' : 'right';
      if (!handle) {
        const b = boxOf(node);
        const x = direction === 'in' ? b.x : b.x + b.width;
        return { point: { x: x, y: b.y + b.height / 2 }, side: fallback };
      }
      return { point: centreOf(handle), side: sideOf(handle, fallback) };
    }

    function inAnchor(id, port) {
      const found = edgeEnd(id, 'in', typeof port === 'string' ? port : '');
      return found && found.point;
    }

    function outAnchor(id, port) {
      const found = edgeEnd(id, 'out', port);
      return found && found.point;
    }

    function fit() {
      // A hidden node has no box; its zero rect would pull the frame to the origin.
      const boxes = nodesOf(root, viewport)
        .filter((node) => node.getClientRects().length > 0)
        .map(boxOf);
      if (!boxes.length) return;
      const left = Math.min(...boxes.map((b) => b.x));
      const top = Math.min(...boxes.map((b) => b.y));
      const right = Math.max(...boxes.map((b) => b.x + b.width));
      const bottom = Math.max(...boxes.map((b) => b.y + b.height));
      // Client sizes leave out the canvas border.
      const width = canvas.clientWidth;
      const height = canvas.clientHeight;
      const k = clampScale(Math.min(
        Math.max(1, width - 2 * FIT_PAD) / Math.max(1, right - left),
        Math.max(1, height - 2 * FIT_PAD) / Math.max(1, bottom - top)), view.extent);
      const t = d3.zoomIdentity
        .translate(width / 2 - k * (left + right) / 2, height / 2 - k * (top + bottom) / 2)
        .scale(k);
      d3.select(canvas).call(view.zoom.transform, t);
    }

    // About the canvas centre, so what sits in the middle of the view stays
    // there. Through d3, so a later wheel or pan continues from here and a
    // stored view is saved as for any other zoom.
    function zoomBy(dir) {
      if (typeof dir !== 'number' || !Number.isFinite(dir)) {
        throw new Error('pjx.graph.zoomBy: dir must be a finite number');
      }
      view.zoom.scaleBy(d3.select(canvas), ZOOM_STEP ** dir,
        [canvas.clientWidth / 2, canvas.clientHeight / 2]);
    }

    // Moves to a view of the engine's own making, in a short glide unless the
    // person asks for less motion. done runs once it is there.
    function glide(to, done) {
      const loan = view.loan;
      cancelAnimationFrame(loan.frame);
      loan.heading = to;
      const arrive = () => {
        loan.heading = null;
        done();
      };
      const put = (t) => {
        loan.set = t;
        d3.select(canvas).call(view.zoom.transform, t);
      };
      if (matchMedia('(prefers-reduced-motion: reduce)').matches) {
        put(to);
        arrive();
        return;
      }
      const from = d3.zoomTransform(canvas);
      let begun = null;
      const step = (now) => {
        if (begun === null) begun = now;
        const p = Math.min(1, (now - begun) / GLIDE_MS);
        const eased = 1 - (1 - p) ** 3;
        const mix = (a, b) => a + (b - a) * eased;
        put(p === 1 ? to : d3.zoomIdentity
          .translate(mix(from.x, to.x), mix(from.y, to.y)).scale(mix(from.k, to.k)));
        if (p < 1) loan.frame = requestAnimationFrame(step);
        else arrive();
      };
      loan.frame = requestAnimationFrame(step);
    }

    // How far to slide so lo..hi lies inside min..max, by the least needed.
    function slideInto(lo, hi, min, max) {
      if (lo < min) return min - lo;
      return hi > max ? max - hi : 0;
    }

    function amount(value, name) {
      if (typeof value !== 'number' || !Number.isFinite(value) || value < 0) {
        throw new Error('pjx.graph.reveal: ' + name + ' must be a number of 0 or more');
      }
      return value;
    }

    // Shows the named nodes in the part of the canvas nothing covers, until
    // restoreView(). Slides by the least each axis needs, at the present scale
    // or at k; nodes too big for that part zoom out, centred there.
    function reveal(ids, options) {
      if (!Array.isArray(ids) || ids.some((id) => typeof id !== 'string')) {
        throw new Error('pjx.graph.reveal: expected an array of node ids');
      }
      const given = (options && options.free) || {};
      const free = {};
      ['top', 'right', 'bottom', 'left'].forEach((side) => {
        free[side] = amount(given[side] === undefined ? 0 : given[side], 'free.' + side);
      });
      const pad = amount(options && options.pad !== undefined ? options.pad : FIT_PAD, 'pad');
      const scale = options ? options.k : undefined;
      if (scale !== undefined && !(Number.isFinite(scale) && scale > 0)) {
        throw new Error('pjx.graph.reveal: k must be a number above 0');
      }
      const hold = options ? options.hold : undefined;
      if (hold !== undefined && typeof hold !== 'boolean') {
        throw new Error('pjx.graph.reveal: hold must be true or false');
      }
      const boxes = ids.map(findNode)
        .filter((node) => node && node.getClientRects().length > 0)
        .map(boxOf);
      const width = canvas.clientWidth;
      const height = canvas.clientHeight;
      const room = {
        left: free.left + pad, top: free.top + pad,
        right: width - free.right - pad, bottom: height - free.bottom - pad,
      };
      // The first fit has not run: it would frame over this, so it waits.
      // Only the last one waits, so it takes on a k and hold asked earlier.
      if (!state.framed) {
        const earlier = (state.waiting && state.waiting.options) || {};
        const kept = Object.assign({}, options, {
          k: scale === undefined ? earlier.k : scale,
          hold: hold || earlier.hold,
        });
        state.waiting = () => reveal(ids, kept);
        state.waiting.options = kept;
        return;
      }
      if (!boxes.length || room.right <= room.left || room.bottom <= room.top) return;
      const left = Math.min(...boxes.map((b) => b.x));
      const top = Math.min(...boxes.map((b) => b.y));
      const right = Math.max(...boxes.map((b) => b.x + b.width));
      const bottom = Math.max(...boxes.map((b) => b.y + b.height));
      const loan = view.loan;
      // Mid-glide, measured from where the view is heading.
      const now = loan.heading || d3.zoomTransform(canvas);
      if (!loan.from) {
        loan.from = now;
        loan.set = now;
        loan.width = width;
        loan.height = height;
      }
      loan.held = loan.held || hold === true;
      const wide = Math.max(1, right - left);
      const tall = Math.max(1, bottom - top);
      const roomWidth = room.right - room.left;
      const roomHeight = room.bottom - room.top;
      const fits = Math.min(roomWidth / wide, roomHeight / tall);
      let k = scale === undefined ? now.k : clampScale(scale, view.extent);
      // Nodes sized to the room can be a rounding error over it.
      const over = scale === undefined ? 0 : 0.5;
      let x;
      let y;
      if (k * wide <= roomWidth + over && k * tall <= roomHeight + over) {
        // A new scale is taken about the middle of the nodes, which stays put.
        const atX = now.x + (now.k - k) * (left + right) / 2;
        const atY = now.y + (now.k - k) * (top + bottom) / 2;
        x = atX + slideInto(atX + k * left, atX + k * right, room.left, room.right);
        y = atY + slideInto(atY + k * top, atY + k * bottom, room.top, room.bottom);
      } else {
        k = clampScale(fits, view.extent);
        x = (room.left + room.right) / 2 - k * (left + right) / 2;
        y = (room.top + room.bottom) / 2 - k * (top + bottom) / 2;
      }
      glide(d3.zoomIdentity.translate(x, y).scale(k), () => {});
    }

    // Gives back the view from before the first reveal(), unless the person
    // moved it since and the loan was not held. A canvas that changed size gets the same centre.
    function restoreView() {
      state.waiting = null;
      const loan = view.loan;
      if (!loan.from) return;
      // On its way back the view is the person's again.
      loan.held = false;
      const from = loan.from;
      // A canvas with no size is hidden, not resized.
      const sized = canvas.clientWidth > 0 && canvas.clientHeight > 0;
      const back = d3.zoomIdentity
        .translate(from.x + (sized ? canvas.clientWidth - loan.width : 0) / 2,
          from.y + (sized ? canvas.clientHeight - loan.height : 0) / 2)
        .scale(from.k);
      glide(back, () => { loan.from = null; });
    }

    // A node's class goes on the node findNode picks; an edge's on each of
    // its visible paths, never on the hit path.
    function selectedElements() {
      if (selected === null) return [];
      if (selected.kind === 'node') {
        const node = findNode(selected.id);
        return node ? [node] : [];
      }
      return drawn.concat(copies())
        .filter((el) => el.classList.contains('pjx-graph__edge')
          && el.getAttribute('data-edge-id') === selected.id);
    }

    function copies() {
      return Array.from(overs.values()).flatMap((over) => over.lines);
    }

    // aria-pressed follows the class only on an edge drawn focusable; a node,
    // or an edge drawn without the marker, never gains it.
    function mark(on) {
      if (selected === null) return;
      const name = 'pjx-graph__' + selected.kind + '--selected';
      selectedElements().forEach((el) => {
        el.classList.toggle(name, on);
        if (selected.kind === 'edge' && el.hasAttribute('aria-pressed')) {
          el.setAttribute('aria-pressed', String(on));
        }
      });
    }

    // The before- event can veto the change; the plain one reports it once
    // the DOM shows it. Choosing the current selection again changes nothing.
    function choose(kind, id) {
      if (selected !== null && selected.kind === kind && selected.id === id) return true;
      const suffix = kind === 'edge' ? '-edge' : '';
      const allowed = root.dispatchEvent(new CustomEvent('pjx:graph:before-select' + suffix,
        { bubbles: true, cancelable: true, detail: { id: id } }));
      if (!allowed) return false;
      mark(false);
      selected = { kind: kind, id: id };
      mark(true);
      root.dispatchEvent(new CustomEvent('pjx:graph:select' + suffix,
        { bubbles: true, detail: { id: id } }));
      return true;
    }

    function select(id) {
      if (typeof id !== 'string') throw new Error('pjx.graph.select: expected a string id');
      if (!findNode(id)) throw new Error('pjx.graph.select: no node "' + id + '"');
      return choose('node', id);
    }

    // Looked up among the declared spans, not the drawn paths, so an edge with
    // an end hidden is selected for when it shows again, as a click's is kept.
    // An empty id cannot be named in an event, so it never names an edge.
    function selectEdge(id) {
      if (typeof id !== 'string') throw new Error('pjx.graph.selectEdge: expected a string id');
      const declared = id !== '' && edgesOf(root, viewport)
        .some((edge) => edge.getAttribute('data-edge-id') === id);
      if (!declared) throw new Error('pjx.graph.selectEdge: no edge "' + id + '"');
      return choose('edge', id);
    }

    // The reason tells a background click from the app's own call.
    function deselect(reason) {
      if (selected === null) return;
      mark(false);
      selected = null;
      root.dispatchEvent(new CustomEvent('pjx:graph:deselect',
        { bubbles: true, detail: { reason: reason } }));
    }

    // An unknown or display:none node has no box to join.
    function shown(id) {
      const node = findNode(id);
      return node !== null && node.getClientRects().length > 0;
    }

    // The collapsed group a node is hidden in, when this stage shows that
    // group with a box; null otherwise. A group is never a member, so a
    // group is never folded into another.
    function foldedInto(id) {
      if (collapsed.size === 0) return null;
      const node = findNode(id);
      if (!node || node.hasAttribute('data-pjx-graph-group')) return null;
      const named = node.getAttribute('data-pjx-graph-group-member');
      if (named === null || !collapsed.has(named)) return null;
      const group = findNode(named);
      return group && group.hasAttribute('data-pjx-graph-group')
        && group.getClientRects().length > 0 ? group : null;
    }

    // Where one end of an edge is drawn: on its own node, or on the
    // collapsed group that node is hidden in. key is the id fanning counts.
    function endOf(id) {
      const group = foldedInto(id);
      return group ? { key: group.getAttribute('data-node-id'), group: group }
        : { key: id, group: null };
    }

    // An out-end leaves a collapsed box by its right middle and an in-end
    // enters by its left middle. The member's port key is never looked up
    // on the group, whose own port may share it.
    function borderEnd(group, direction) {
      const b = boxOf(group);
      const y = b.y + b.height / 2;
      return direction === 'in'
        ? { point: { x: b.x, y: y }, side: 'left' }
        : { point: { x: b.x + b.width, y: y }, side: 'right' };
    }

    // The copy layer of node, appended last so it paints above what the node
    // holds. It carries an id of its own so a morph does not take it for an
    // svg of the app's; one that was rewritten anyway is the app's now.
    function overOf(node) {
      let over = overs.get(node);
      if (over && !over.svg.classList.contains(OVER)) {
        overs.delete(node);
        over = null;
      }
      if (!over) {
        const layer = svg('svg', {
          class: OVER, id: prefix + 'over-' + (++overCount), 'aria-hidden': 'true',
        });
        const group = svg('g', {});
        layer.append(group);
        over = { svg: layer, group: group, lines: [], wire: null, before: null };
        overs.set(node, over);
      }
      // Moved back to the end once per element found after it: an app that
      // keeps its own last would otherwise trade places with it for ever.
      const last = node.lastElementChild;
      if (over.svg.parentNode !== node || (last !== over.svg && last !== over.before)) {
        over.before = last === over.svg ? null : last;
        node.append(over.svg);
      }
      return over;
    }

    // Puts each node's layer over what the node shows and maps it to the
    // plane's world coordinates, so a copied path needs no new geometry. The
    // mapping is read off the screen, so the node's own transform and scroll
    // are part of it. Everything is read before it is written, in two passes:
    // a read between writes lays the page out again.
    function sizeOvers(nodes) {
      if (nodes.length === 0) return;
      // A copied label must set as the plane's does, not as the node's text.
      const font = getComputedStyle(plane);
      const type = {
        font: font.font, letterSpacing: font.letterSpacing,
        wordSpacing: font.wordSpacing, textTransform: font.textTransform,
      };
      const boxes = nodes.map((node) => {
        const style = getComputedStyle(node);
        // A scroller's layer stays inside its padding box, where it can add no
        // room to scroll; elsewhere it covers the border too.
        const scrolls = /auto|scroll/.test(style.overflowX + style.overflowY);
        return {
          layer: overs.get(node).svg,
          left: scrolls ? node.scrollLeft : -node.clientLeft,
          top: scrolls ? node.scrollTop : -node.clientTop,
          width: scrolls ? node.clientWidth : node.offsetWidth,
          height: scrolls ? node.clientHeight : node.offsetHeight,
        };
      });
      boxes.forEach(({ layer, left, top, width, height }) => {
        Object.assign(layer.style, type, {
          position: 'absolute', display: 'block',
          left: left + 'px', top: top + 'px', width: width + 'px', height: height + 'px',
        });
      });
      const world = plane.getScreenCTM();
      const maps = nodes.map((node) => {
        const layer = overs.get(node);
        const own = layer.svg.getScreenCTM();
        return { group: layer.group, map: own && world && own.inverse().multiply(world) };
      });
      maps.forEach(({ group, map }) => {
        if (!map) return;
        group.setAttribute('transform',
          'matrix(' + [map.a, map.b, map.c, map.d, map.e, map.f].join(' ') + ')');
      });
    }

    // A copy for show only: the plane's element keeps the id a textPath points
    // at, the tab stop and the name.
    function copyOf(element) {
      const copy = element.cloneNode(true);
      ['id', 'tabindex', 'role', 'aria-label', 'aria-pressed', 'aria-hidden']
        .forEach((name) => copy.removeAttribute(name));
      return copy;
    }

    function dropEmptyOvers() {
      overs.forEach((over, node) => {
        if (over.lines.length > 0 || over.wire) return;
        discarded.add(over.svg);
        over.svg.remove();
        overs.delete(node);
      });
    }

    // asked holds, per node, the elements drawn for the edges that ask to be
    // over it.
    function drawOvers(asked) {
      // A copy saved in a restored page, or left on a node no longer tracked.
      viewport.querySelectorAll('svg.' + OVER).forEach((el) => {
        const node = el.parentElement;
        if (node.closest('[data-pjx-graph]') === root && overs.get(node)?.svg !== el) {
          discarded.add(el);
          el.remove();
        }
      });
      overs.forEach((over) => {
        over.lines.forEach((el) => el.remove());
        over.lines = [];
      });
      asked.forEach((elements, node) => {
        const over = overOf(node);
        over.lines = elements
          .filter((el) => !el.classList.contains('pjx-graph__edge-hit'))
          .map(copyOf);
        over.group.append(...over.lines);
      });
      dropEmptyOvers();
      // A held wire keeps its node's layer, with the box as it is now.
      sizeOvers(Array.from(overs.keys()).filter((node) => node.isConnected));
    }

    // The nodes one edge asks to be drawn over. A group lies under the plane
    // already, and an end folded into a collapsed group is not on its node.
    function endsAsked(edge, from, to) {
      const over = attr(edge, 'data-over');
      const ends = [];
      if (over === 'from' || over === 'both') ends.push(from);
      if (over === 'to' || over === 'both') ends.push(to);
      const nodes = ends.filter((end) => !end.group).map((end) => findNode(end.key))
        .filter((node) => node && !node.hasAttribute('data-pjx-graph-group'));
      return new Set(nodes);
    }

    // :focus-visible does not reach a copy, so the focused edge's is marked.
    function markFocus(target) {
      const id = target && target.parentNode === plane && target.matches(':focus-visible')
        ? target.getAttribute('data-edge-id') : null;
      copies().forEach((el) => {
        el.toggleAttribute('data-pjx-graph-focus', id !== null
          && el.classList.contains('pjx-graph__edge') && el.getAttribute('data-edge-id') === id);
      });
    }
    // On the canvas, not the plane: Chromium makes an svg with a focus listener
    // a tab stop of its own.
    canvas.addEventListener('focusin', (event) => markFocus(event.target), { signal: signal });
    canvas.addEventListener('focusout', () => markFocus(null), { signal: signal });
    // A scrolled node takes its layer with it; scroll does not bubble.
    canvas.addEventListener('scroll', (event) => {
      if (overs.has(event.target)) sizeOvers([event.target]);
    }, { capture: true, signal: signal });

    function drawAll() {
      // Only the exact word: any other value keeps labels along their paths.
      const horizontal = attr(root, 'data-pjx-graph-edge-labels') === 'horizontal';
      // Read at each draw, like the label mode, so the app may turn it on later.
      const focusable = root.hasAttribute('data-pjx-graph-focusable-edges');
      // The template hides the plane unless the stage was rendered focusable.
      if (focusable && plane.hasAttribute('aria-hidden')) plane.removeAttribute('aria-hidden');
      // Once the plane is exposed, only the visible path speaks for an edge.
      const decoration = focusable ? { 'aria-hidden': 'true' } : {};
      // The paths are replaced, so a focused edge is found again by its id below.
      const active = document.activeElement;
      const refocus = drawn.includes(active) ? active.getAttribute('data-edge-id') : null;
      drawn.forEach((el) => el.remove());
      drawn = [];
      // A span with no edge id at all is not an edge; an empty one still is.
      // An end hidden in a collapsed group counts as shown, on that group;
      // an edge whose two ends land on the same collapsed group is inside it.
      const edges = edgesOf(root, viewport)
        .filter((edge) => edge.hasAttribute('data-edge-id'))
        .map((edge) => ({
          edge: edge,
          from: endOf(edge.getAttribute('data-from')),
          to: endOf(edge.getAttribute('data-to')),
        }))
        .filter((e) => (e.from.group || shown(e.from.key)) && (e.to.group || shown(e.to.key)))
        .filter((e) => !((e.from.group || e.to.group) && e.from.key === e.to.key));
      // Counted over the edges actually drawn, by the ends they are drawn
      // on, so a lone survivor is unfanned and two edges re-anchored onto
      // the same group fan apart.
      const totals = new Map();
      edges.forEach((e) => {
        const pair = pairOf(e.from.key, e.to.key);
        totals.set(pair, (totals.get(pair) || 0) + 1);
      });
      const seen = new Map();
      const asked = new Map();
      edges.forEach((e, index) => {
        const edge = e.edge;
        const pair = pairOf(e.from.key, e.to.key);
        const nth = seen.get(pair) || 0;
        seen.set(pair, nth + 1);
        const from = edge.getAttribute('data-from');
        const to = edge.getAttribute('data-to');
        const id = attr(edge, 'data-edge-id');
        const start = e.from.group ? borderEnd(e.from.group, 'out')
          : edgeEnd(from, 'out', attr(edge, 'data-port'));
        const finish = e.to.group ? borderEnd(e.to.group, 'in')
          : edgeEnd(to, 'in', attr(edge, 'data-to-port'));
        const curve = edgeCurve(start.point, SIDES[start.side], finish.point, SIDES[finish.side],
          fanOffset(nth, totals.get(pair)));
        const d = pathOf(curve);
        const first = drawn.length;
        const state = attr(edge, 'data-state');
        // A state is the app's word; only a single token can become a class.
        const modifier = /^\S+$/.test(state) ? ' pjx-graph__edge--' + state : '';
        // The wide transparent twin goes first, underneath, as the press target.
        drawn.push(svg('path', {
          class: 'pjx-graph__edge-hit', d: d, 'data-edge-id': id, ...decoration,
        }));
        const visible = {
          class: 'pjx-graph__edge' + modifier,
          id: prefix + index,
          d: d,
          'data-edge-id': id,
          'data-from': from,
          'data-to': to,
          'data-state': state,
        };
        // An attribute, not a class: pjx-graph__edge--<state> is the app's.
        if (e.from.group || e.to.group) visible['data-pjx-graph-anchored'] = '';
        const label = attr(edge, 'data-label');
        // An empty id cannot be selected, so it is no tab stop either.
        if (focusable && id) {
          visible.tabindex = '0';
          visible.role = 'button';
          visible['aria-label'] = attr(edge, 'data-aria-label') || label
            || 'Edge from ' + from + ' to ' + to;
          // mark() turns it on for the selected edge once the draw is done.
          visible['aria-pressed'] = 'false';
        }
        drawn.push(svg('path', visible));
        if (label && horizontal) {
          // Upright on the middle of the curve, so a right-to-left edge still
          // reads left to right. Text, never markup.
          const middle = middleOf(curve);
          const text = svg('text', {
            class: 'pjx-graph__edge-label', 'data-edge-id': id, x: middle.x, y: middle.y,
            'text-anchor': 'middle', 'dominant-baseline': 'central', ...decoration,
          });
          text.textContent = label;
          drawn.push(text);
        } else if (label) {
          const text = svg('text', {
            class: 'pjx-graph__edge-label', 'data-edge-id': id, ...decoration,
          });
          const along = svg('textPath', {
            href: '#' + prefix + index, startOffset: '50%', 'text-anchor': 'middle',
          });
          // Text, never markup: a label shows exactly as written.
          along.textContent = label;
          text.append(along);
          drawn.push(text);
        }
        const elements = drawn.slice(first);
        endsAsked(edge, e.from, e.to).forEach((node) => {
          if (!asked.has(node)) asked.set(node, []);
          asked.get(node).push(...elements);
        });
      });
      plane.append(...drawn);
      drawOvers(asked);
      // The redrawn paths are new elements, so the selection's class goes
      // back on; a selected edge that is gone keeps its selection for later.
      mark(true);
      // An edge that is no longer drawn simply loses focus.
      if (refocus !== null) {
        const again = drawn.find((el) => el.classList.contains('pjx-graph__edge')
          && el.getAttribute('data-edge-id') === refocus);
        if (again) again.focus({ preventScroll: true });
        markFocus(document.activeElement);
      }
    }

    // Cleared even if drawing throws, so a stale index never outlives it.
    // Reported after the drawing, so a drawing that throws reports nothing.
    function redraw() {
      index = indexNodes();
      try {
        drawAll();
      } finally {
        index = null;
      }
      root.dispatchEvent(new CustomEvent('pjx:graph:redraw', { bubbles: true, detail: null }));
    }

    function drawEdges() {
      redraw();
      root.dispatchEvent(new CustomEvent('pjx:graph:rendered', { bubbles: true, detail: null }));
    }

    // While a node or a wire is held, a reconcile only marks the stage
    // dirty, so nothing moves under the pointer; the last gesture to end
    // runs the one reconcile that was put off.
    let gestures = 0;
    let dirty = false;

    function reconcile() {
      // A dropped stage is detached for good, so nothing it would draw is seen.
      if (signal.aborted) return;
      if (gestures > 0) {
        dirty = true;
        // Only a style on the groups, so it need not wait for the gesture.
        zoomGroups(root, viewport, d3.zoomTransform(canvas).k);
        return;
      }
      placeChanged();
      growGroups();
      describeMembers();
      // A group swapped in or added since the last zoom step reads it now.
      zoomGroups(root, viewport, d3.zoomTransform(canvas).k);
      // A group or member swapped in again comes back collapsed, silently.
      syncCollapsed();
      watchNodes();
      drawEdges();
    }

    function beginGesture() {
      gestures += 1;
    }

    // Called after the gesture's own work, so a drop is stored before the
    // flush places the nodes. Cleared first, so a throw inside the flush
    // cannot leave the stage stuck dirty.
    function endGesture() {
      gestures -= 1;
      if (gestures > 0 || !dirty) return;
      dirty = false;
      reconcile();
    }

    // Only this stage's nodes with a server position drag: a drop needs a
    // base to anchor it, and a port or form control keeps its own press. A
    // group drags only by its tab, so the rest of its box stays free.
    function draggable(target) {
      if (target.closest('[data-pjx-graph]') !== root) return null;
      const node = target.closest('[data-node-id]');
      if (!node || !viewport.contains(node)) return null;
      const used = target.closest('[data-pjx-graph-port], ' + INTERACTIVE);
      if (used && node.contains(used)) return null;
      if (node.hasAttribute('data-pjx-graph-group')
          && !target.closest('[data-pjx-graph-group-handle]')) return null;
      if (!positioned(node)) return null;
      return node;
    }

    function positioned(node) {
      return coordinate(node, 'x') !== null && coordinate(node, 'y') !== null;
    }

    // A group carries this stage's nodes that name it, in document order;
    // a member with no server position has no base for a drop, so it stays.
    function carried(node) {
      if (!node.hasAttribute('data-pjx-graph-group')) return [node];
      const id = node.getAttribute('data-node-id');
      return [node].concat(nodesOf(root, viewport).filter((member) => member !== node
        && member.getAttribute('data-pjx-graph-group-member') === id && positioned(member)));
    }

    // The click that follows a dragged release must not select; armed for
    // that one click only, since a release does not always produce one.
    let swallow = false;

    function swallowClick() {
      swallow = true;
      setTimeout(() => { swallow = false; }, 0);
    }

    // Group events go on the stage root, like every other graph event.
    function reportGroup(name, detail, cancelable) {
      return root.dispatchEvent(new CustomEvent('pjx:graph:group:' + name,
        { bubbles: true, cancelable: cancelable, detail: detail }));
    }

    // The box around a group's members as they show, in world pixels:
    // painted positions, so it holds at any zoom, and laid-out sizes. The
    // members are the ones a tab drag carries; null when there are none.
    // shownOnly leaves out a member with no layout box, as fit() does, since
    // its zero box at its painted position would stretch the box.
    function membersBox(group, shownOnly) {
      const boxes = carried(group).slice(1)
        .filter((member) => !shownOnly || member.getClientRects().length > 0)
        .map((member) => {
          const x = painted(member, 'node-x');
          const y = painted(member, 'node-y');
          return { left: x, top: y, right: x + member.offsetWidth, bottom: y + member.offsetHeight };
        });
      if (!boxes.length) return null;
      return {
        left: Math.min(...boxes.map((b) => b.left)),
        top: Math.min(...boxes.map((b) => b.top)),
        right: Math.max(...boxes.map((b) => b.right)),
        bottom: Math.max(...boxes.map((b) => b.bottom)),
      };
    }

    // Ports sit at half the box's height until it first grows. From then on
    // they keep the place they had, so a growth never moves a connection.
    // Half the padding box, which is where top: 50% put them.
    function pinPorts(group) {
      if (group.style.getPropertyValue('--pjx-graph-group-port-y') !== '') return;
      const height = painted(group, 'group-h');
      group.style.setProperty('--pjx-graph-group-port-y', (height / 2 - group.clientTop) + 'px');
    }

    // A box that would cut a member off grows to hold it, on any side, and
    // never shrinks. It only paints: nothing fires and nothing is stored, so
    // the next load grows it again from the same inputs. A box that already
    // holds its members is not written at all.
    function growGroups() {
      nodesOf(root, viewport)
        .filter((el) => el.hasAttribute('data-pjx-graph-group'))
        .forEach((group) => {
          const around = membersBox(group, true);
          if (!around) return;
          const box = boxOfGroup(group);
          const left = Math.min(box.x, around.left);
          const top = Math.min(box.y, around.top);
          const right = Math.max(box.x + box.width, around.right);
          const bottom = Math.max(box.y + box.height, around.bottom);
          if (left === box.x && top === box.y
              && right === box.x + box.width && bottom === box.y + box.height) return;
          pinPorts(group);
          moveTo(group, left, top);
          sizeTo(group, right - left, bottom - top);
        });
    }

    // Stored like a drop, with the size beside the position. The base stays
    // the server position, so a server move discards the size with it. The
    // event fires whether or not there is anywhere to store.
    function commitBox(group) {
      const id = group.getAttribute('data-node-id');
      const width = painted(group, 'group-w');
      const height = painted(group, 'group-h');
      const baseX = coordinate(group, 'x');
      const baseY = coordinate(group, 'y');
      if (view.key && baseX !== null && baseY !== null) {
        saveOverride(view.key, id, {
          x: painted(group, 'node-x'), y: painted(group, 'node-y'), w: width, h: height,
          base: { x: baseX, y: baseY },
        });
      }
      reportGroup('resize', { group: id, width: width, height: height }, false);
    }

    // Around the members plus the padding, even below the minimum: the
    // minimum binds the user's hand, not the app. A group with no members
    // keeps its box, so nothing is stored or reported.
    function fitAround(group, pad) {
      const around = membersBox(group);
      if (!around) return;
      moveTo(group, around.left - pad.left, around.top - pad.top);
      sizeTo(group, around.right - around.left + pad.left + pad.right,
        around.bottom - around.top + pad.top + pad.bottom);
      redraw();
      commitBox(group);
    }

    // One path for a drop and for setMember, so their order and veto rule
    // cannot drift apart. Both asks come before anything changes, so a veto
    // of either half leaves the node as it was; between runs after the asks,
    // which is where a drop reports its move. The attribute is set last, so
    // leave and enter listeners still read the old value; it is for display
    // only, until the app re-renders the node.
    function changeGroup(node, leave, enter, between) {
      const id = node.getAttribute('data-node-id');
      const detail = (group) => ({ node: id, group: group });
      if (leave !== null && !reportGroup('before-leave', detail(leave), true)) return false;
      if (enter !== null && !reportGroup('before-enter', detail(enter), true)) return false;
      if (between) between();
      if (leave !== null) reportGroup('leave', detail(leave), false);
      if (enter !== null) reportGroup('enter', detail(enter), false);
      if (enter !== null) node.setAttribute('data-pjx-graph-group-member', enter);
      else node.removeAttribute('data-pjx-graph-group-member');
      // Now, not at the next reconcile, which the app may never cause: a
      // node that joins a collapsed group hides, one that leaves it shows,
      // and their edges move with them.
      describeMembers();
      syncCollapsed();
      redraw();
      return true;
    }

    // Shared by a drop, an arrow-key move and setPositions, so they store
    // alike. Read from the moved elements, even if the app has since
    // replaced them, so each keeps the base the user moved it from. A node
    // with no server position has no base, so it is not stored.
    function saveMoves(items) {
      if (!view.key) return;
      items.forEach((item) => {
        const id = item.node.getAttribute('data-node-id');
        const baseX = coordinate(item.node, 'x');
        const baseY = coordinate(item.node, 'y');
        if (baseX === null || baseY === null) return;
        // A resized group keeps its size where it is moved to; a plain
        // node stores exactly what it always did.
        const size = item.node.hasAttribute('data-pjx-graph-group')
          ? storedSize(view.key, id) : null;
        saveOverride(view.key, id,
          Object.assign({ x: item.x, y: item.y }, size, { base: { x: baseX, y: baseY } }));
      });
    }

    // A drop or an arrow-key move: stored, then one event reports them all.
    // Its top level is the first element's, so a listener reading only id,
    // x and y sees the move it saw before.
    function storeMoves(done) {
      saveMoves(done.items);
      const moves = done.items.map((item) => ({
        id: item.node.getAttribute('data-node-id'), x: item.x, y: item.y,
      }));
      const first = moves[0];
      root.dispatchEvent(new CustomEvent('pjx:graph:move',
        { bubbles: true, detail: { id: first.id, x: first.x, y: first.y, moves: moves } }));
    }

    // The app's own placement. Every entry is checked before anything moves,
    // and nothing but the redraw is reported, since the app knows what it
    // asked for. Keys are own keys only, so an id like "constructor" is a
    // plain id. A group carries its members from where it shows now, as a
    // tab drag does; a member with its own entry keeps it, whatever the
    // order of the map. Membership is not judged and no group grows here.
    function setPositions(positions) {
      if (positions === null || typeof positions !== 'object' || Array.isArray(positions)) {
        throw new Error('pjx.graph.setPositions: expected an object of {x, y} by node id');
      }
      const ids = Object.keys(positions);
      ids.forEach((id) => {
        const at = positions[id];
        if (at === null || typeof at !== 'object'
            || !Number.isFinite(at.x) || !Number.isFinite(at.y)) {
          throw new Error('pjx.graph.setPositions: "' + id + '" needs a finite x and y');
        }
      });
      const moved = new Map();
      ids.forEach((id) => {
        const node = findNode(id);
        if (node) moved.set(node, { x: positions[id].x, y: positions[id].y });
      });
      Array.from(moved.keys())
        .filter((node) => node.hasAttribute('data-pjx-graph-group'))
        .forEach((group) => {
          const to = moved.get(group);
          const dx = to.x - painted(group, 'node-x');
          const dy = to.y - painted(group, 'node-y');
          // A group with no position of its own has no distance to carry by.
          if (!Number.isFinite(dx) || !Number.isFinite(dy)) return;
          carried(group).slice(1).forEach((member) => {
            if (moved.has(member)) return;
            moved.set(member,
              { x: painted(member, 'node-x') + dx, y: painted(member, 'node-y') + dy });
          });
        });
      if (moved.size === 0) return;
      const items = Array.from(moved, ([node, to]) => ({ node: node, x: to.x, y: to.y }));
      items.forEach((item) => moveTo(item.node, item.x, item.y));
      redraw();
      saveMoves(items);
    }

    // Read live, so a view saved at the end of a pan or zoom counts at once.
    // Usable by the same rule the mount restores a view by.
    function hasSavedView() {
      return view.key !== null && storedView(readRecord(view.key), view.extent) !== null;
    }

    function listenForDrag() {
      let press = null;

      function follow(event) {
        if (event.pointerId !== press.pointerId) return;
        // A release nobody saw leaves the mouse up with the gesture still held.
        if (event.pointerType === 'mouse' && event.buttons === 0) {
          end(event);
          return;
        }
        const dx = event.clientX - press.clientX;
        const dy = event.clientY - press.clientY;
        if (!press.dragging && Math.hypot(dx, dy) <= DRAG_SLOP) return;
        press.dragging = true;
        const k = d3.zoomTransform(canvas).k;
        // The pressed element lands on whole pixels, as a node always did,
        // and the others it carries move by the same distance, so members
        // keep their place in the group. The live position is the one the
        // drop reports.
        const lead = press.items[0];
        const x = Math.round(lead.startX + dx / k);
        const y = Math.round(lead.startY + dy / k);
        press.items.forEach((item) => {
          // The lead takes x and y as they are: adding the distance back to
          // its start can miss them by a rounding error.
          item.x = item === lead ? x : item.startX + (x - lead.startX);
          item.y = item === lead ? y : item.startY + (y - lead.startY);
          moveTo(item.node, item.x, item.y);
        });
        // Only redraw is reported: rendered follows a reconcile, not every pointer move.
        redraw();
        // The judgement a release makes, so the hint and the drop never
        // name different groups.
        const change = groupChange(press.items[0].node);
        hint(change && change.into);
      }

      function end(event) {
        if (event.pointerId !== press.pointerId) return;
        const done = press;
        press = null;
        window.removeEventListener('pointermove', follow, true);
        window.removeEventListener('pointerup', end, true);
        window.removeEventListener('pointercancel', end, true);
        document.removeEventListener('selectstart', block);
        // Cleared before the drop's events, however the gesture ends.
        hint(null);
        if (done.dragging) {
          if (event.type === 'pointercancel') revert(done); else drop(done);
        }
        endGesture();
      }

      // Screen space, so the test holds at any zoom; an edge counts as
      // inside. A group with no laid-out box holds nothing.
      function holds(group, x, y) {
        const box = group.getBoundingClientRect();
        return box.width > 0 && box.height > 0
          && x >= box.left && x <= box.right && y >= box.top && y <= box.bottom;
      }

      // The group a drop leaves and the one it enters, each an id or null,
      // or null when nothing changes; into is the entered group's element,
      // so the hint marks the very group a release would enter. Read from
      // the member attribute each time, since the app owns membership. A
      // group is never a member, and a group this stage does not show
      // cannot be left.
      function groupChange(node) {
        if (node.hasAttribute('data-pjx-graph-group')) return null;
        const box = node.getBoundingClientRect();
        const x = box.left + box.width / 2;
        const y = box.top + box.height / 2;
        const groups = nodesOf(root, viewport)
          .filter((el) => el.hasAttribute('data-pjx-graph-group'));
        const named = node.getAttribute('data-pjx-graph-group-member');
        const own = groups.find((group) => group.getAttribute('data-node-id') === named);
        // The own group wins over one painted above it, so a member moved
        // inside its box never leaves.
        if (own && holds(own, x, y)) return null;
        // The last one holding the centre is painted on top.
        const target = groups.filter((group) => holds(group, x, y)).pop();
        const leave = own ? named : null;
        const enter = target ? target.getAttribute('data-node-id') : null;
        return leave === null && enter === null ? null
          : { leave: leave, enter: enter, into: target || null };
      }

      // The group showing that a release would enter it, or null. Display
      // only: setting or clearing it fires nothing and stores nothing.
      let hinted = null;

      // Only the group's own paragraph: a nested stage in its body has its
      // own groups and hints, and comes first in document order.
      function showHint(group, on) {
        group.toggleAttribute('data-pjx-graph-group-drop', on);
        const paragraph = group.querySelector(
          ':scope > .pjx-graph__group-body > .pjx-graph__group-hint');
        if (paragraph) paragraph.hidden = !on;
      }

      // Swapped in one call, so two groups never carry it at once.
      function hint(group) {
        if (group === hinted) return;
        if (hinted) showHint(hinted, false);
        hinted = group;
        if (hinted) showHint(hinted, true);
      }

      // A stage dropped mid-drag never sees the gesture end.
      signal.addEventListener('abort', () => hint(null));

      // A cancelled pointer is not a drop: the browser took the gesture, so
      // every carried element goes back to where it was and nothing is
      // stored or reported.
      function revert(done) {
        done.items.forEach((item) => moveTo(item.node, item.startX, item.startY));
        redraw();
      }

      // A veto of either ask puts every carried element back, with nothing
      // stored or reported.
      function drop(done) {
        swallowClick();
        const node = done.items[0].node;
        const change = groupChange(node);
        if (!change) {
          storeMoves(done);
          return;
        }
        if (!changeGroup(node, change.leave, change.enter, () => storeMoves(done))) revert(done);
      }

      function block(event) {
        event.preventDefault();
      }

      canvas.addEventListener('pointerdown', (event) => {
        if (press !== null || event.button !== 0 || event.ctrlKey) return;
        const node = draggable(event.target);
        if (!node) return;
        // Where each element shows now: its drop, or the server's position.
        press = {
          items: carried(node).map((el) => ({
            node: el,
            startX: parseFloat(el.style.getPropertyValue('--pjx-graph-node-x')),
            startY: parseFloat(el.style.getPropertyValue('--pjx-graph-node-y')),
          })),
          pointerId: event.pointerId, dragging: false,
          clientX: event.clientX, clientY: event.clientY,
        };
        // On window, so the drag goes on outside the canvas, and in the
        // capture phase, so an app's stopPropagation() inside a node cannot
        // hide the release. Tied to the stage's life, so dropping the stage
        // abandons the drag.
        window.addEventListener('pointermove', follow, { capture: true, signal: signal });
        window.addEventListener('pointerup', end, { capture: true, signal: signal });
        window.addEventListener('pointercancel', end, { capture: true, signal: signal });
        document.addEventListener('selectstart', block, { signal: signal });
        // From the press, not from the slop: a reconcile before the drag
        // starts would place the node the user is about to move.
        beginGesture();
      }, { signal: signal });
    }

    // The nearest node, when it is one of this stage's own.
    function ownNode(target) {
      const node = target.closest('[data-node-id]');
      return node && viewport.contains(node) && node.closest('[data-pjx-graph]') === root
        ? node : null;
    }

    // Starts on an out-port and ends on another node; the app creates the
    // edge, so the engine only reports the request. A wire has the kind of
    // the port it starts from, and lands only on in-ports of that kind.
    function listenForWire() {
      let wire = null;

      function clearGhost() {
        if (wire.ghost) wire.ghost.remove();
        wire.ghost = null;
        drawWireOver();
      }

      // A handle that asks has its wire drawn over its node too, by the rule
      // an edge follows.
      function drawWireOver() {
        const node = wire.ghost && findNode(wire.from);
        const asks = node && handlesOf(node, 'out')
          .some((el) => attr(el, 'data-port') === wire.port && el.hasAttribute('data-over'));
        overs.forEach((over, other) => {
          if (over.wire && !(asks && other === node)) {
            over.wire.remove();
            over.wire = null;
          }
        });
        if (asks) {
          const over = overOf(node);
          if (!over.wire) {
            over.wire = copyOf(wire.ghost);
            over.group.append(over.wire);
            sizeOvers([node]);
          }
          over.wire.setAttribute('d', wire.ghost.getAttribute('d'));
        }
        dropEmptyOvers();
      }

      function report(name, detail, cancelable) {
        return root.dispatchEvent(new CustomEvent('pjx:graph:' + name,
          { bubbles: true, cancelable: cancelable, detail: detail }));
      }

      // Once the press passes the slop. A canceled start draws nothing and
      // reports nothing more, though the press is still held to its release.
      function begin() {
        const allowed = report('wire-start',
          { from: wire.from, port: wire.port, kind: wire.kind }, true);
        if (!allowed) return;
        wire.started = true;
        root.setAttribute('data-pjx-graph-wiring', wire.kind);
      }

      function follow(event) {
        if (event.pointerId !== wire.pointerId) return;
        if (event.pointerType === 'mouse' && event.buttons === 0) {
          end(event);
          return;
        }
        const dx = event.clientX - wire.clientX;
        const dy = event.clientY - wire.clientY;
        if (!wire.dragging && Math.hypot(dx, dy) <= DRAG_SLOP) return;
        if (!wire.dragging) {
          wire.dragging = true;
          begin();
        }
        // A wire-start listener that ends the press leaves no wire.
        if (wire === null || !wire.started) return;
        const start = edgeEnd(wire.from, 'out', wire.port);
        // A source swapped out mid-gesture has nowhere to start from.
        if (!start) {
          clearGhost();
          return;
        }
        if (!wire.ghost) {
          // Outside drawn, so a redraw during the gesture keeps it.
          wire.ghost = svg('path', { class: 'pjx-graph__wire' });
          // Read here: the ghost is drawn outside drawAll.
          if (root.hasAttribute('data-pjx-graph-focusable-edges')) {
            wire.ghost.setAttribute('aria-hidden', 'true');
          }
          plane.append(wire.ghost);
        }
        wire.ghost.setAttribute('d', edgePath(start.point, SIDES[start.side],
          toWorld(event.clientX, event.clientY), SIDES[OPPOSITE[start.side]], 0));
        drawWireOver();
      }

      function end(event) {
        if (event.pointerId !== wire.pointerId) return;
        clearGhost();
        const done = wire;
        wire = null;
        window.removeEventListener('pointermove', follow, true);
        window.removeEventListener('pointerup', end, true);
        window.removeEventListener('pointercancel', end, true);
        document.removeEventListener('selectstart', block);
        if (done.dragging) {
          swallowClick();
          if (done.started) connect(done, event);
        }
        endGesture();
      }

      // The in-port a wire of this kind lands on: the one under the pointer,
      // else the node's nearest one. "" when the node has none of the kind.
      function landingPort(target, hit, kind, event) {
        const handles = handlesOf(target, 'in')
          .filter((el) => attr(el, 'data-kind') === kind && el.getClientRects().length > 0);
        const under = hit.closest('[data-pjx-graph-port="in"]');
        if (under && handles.includes(under)) return attr(under, 'data-port');
        let nearest = null;
        let nearestDistance = Infinity;
        handles.forEach((handle) => {
          const rect = handle.getBoundingClientRect();
          const distance = Math.hypot(rect.left + rect.width / 2 - event.clientX,
            rect.top + rect.height / 2 - event.clientY);
          if (distance < nearestDistance) {
            nearest = handle;
            nearestDistance = distance;
          }
        });
        return nearest ? attr(nearest, 'data-port') : '';
      }

      // Where the release landed, hit-tested before the flush so it is judged
      // against the nodes the user saw while wiring.
      function landing(done, event) {
        if (event.type !== 'pointerup' || !findNode(done.from)) {
          return { reason: 'cancel', point: null };
        }
        const point = toWorld(event.clientX, event.clientY);
        // The ghost takes no pointer events, so it never hides the node below.
        const hits = document.elementsFromPoint(event.clientX, event.clientY);
        const hit = hits[0] || null;
        // A connection drawn across a group's box lies above it, so the
        // release looks under the edge for the group.
        const under = hits.find((el) => !el.classList.contains('pjx-graph__edge-hit')) || null;
        const target = under && ownNode(under);
        if (!target) {
          const background = hit !== null && isBackground(hit, canvas, viewport);
          return { reason: background ? 'background' : 'outside', point: point };
        }
        const to = target.getAttribute('data-node-id');
        // Never a self-loop: a drop back on the source cancels.
        if (to === done.from) return { reason: 'source', point: point };
        return { reason: 'target', to: to, toPort: landingPort(target, under, done.kind, event),
          point: point };
      }

      // before-wire can refuse the wire; wire-end always closes the gesture.
      function connect(done, event) {
        const landed = landing(done, event);
        let reason = landed.reason;
        let to = null;
        let toPort = null;
        if (reason === 'target') {
          to = landed.to;
          toPort = landed.toPort;
          const request = { from: done.from, port: done.port, to: to, kind: done.kind,
            to_port: toPort };
          if (report('before-wire', Object.assign({}, request), true)) {
            report('wire', request, false);
            reason = 'wired';
          } else {
            reason = 'refused';
          }
        }
        root.removeAttribute('data-pjx-graph-wiring');
        report('wire-end', {
          from: done.from, port: done.port, kind: done.kind, to: to, to_port: toPort,
          reason: reason,
          x: landed.point ? landed.point.x : null, y: landed.point ? landed.point.y : null,
        }, false);
      }

      function block(event) {
        event.preventDefault();
      }

      canvas.addEventListener('pointerdown', (event) => {
        if (wire !== null || event.button !== 0 || event.ctrlKey) return;
        const port = event.target.closest('[data-pjx-graph-port="out"]');
        const node = port && ownNode(port);
        if (!node) return;
        wire = {
          from: node.getAttribute('data-node-id'), port: attr(port, 'data-port'),
          kind: attr(port, 'data-kind'),
          pointerId: event.pointerId, dragging: false, started: false, ghost: null,
          clientX: event.clientX, clientY: event.clientY,
        };
        // On window, so a release outside the canvas still ends the wire, and
        // in the capture phase, as for a node drag. Tied to the stage's life,
        // so dropping the stage abandons the wire.
        window.addEventListener('pointermove', follow, { capture: true, signal: signal });
        window.addEventListener('pointerup', end, { capture: true, signal: signal });
        window.addEventListener('pointercancel', end, { capture: true, signal: signal });
        document.addEventListener('selectstart', block, { signal: signal });
        beginGesture();
      }, { signal: signal });
    }

    // The smallest box the user may size a group to, by the handle or the
    // keys: its minimum, and its members' right and bottom edges. Only those
    // bind, since the top-left never moves, so a member above or left of it
    // cannot be cut.
    function smallestBox(group) {
      const around = membersBox(group);
      const x = painted(group, 'node-x');
      const y = painted(group, 'node-y');
      return {
        width: Math.max(coordinate(group, 'min-w') || 0, around ? around.right - x : 0),
        height: Math.max(coordinate(group, 'min-h') || 0, around ? around.bottom - y : 0),
      };
    }

    // The handle drags the group's bottom-right corner; the top-left stays.
    // It is a button, so the node drag and the pan already leave it alone.
    function listenForResize() {
      let press = null;

      function follow(event) {
        if (event.pointerId !== press.pointerId) return;
        // A release nobody saw leaves the mouse up with the gesture still held.
        if (event.pointerType === 'mouse' && event.buttons === 0) {
          end(event);
          return;
        }
        const dx = event.clientX - press.clientX;
        const dy = event.clientY - press.clientY;
        if (!press.resizing && Math.hypot(dx, dy) <= DRAG_SLOP) return;
        press.resizing = true;
        const k = d3.zoomTransform(canvas).k;
        // Rounded once, as a drag's shift is, so the live size is the one
        // the release reports. From the start, not the last move, so a
        // pointer pulled past the bound keeps the box there.
        press.width = Math.max(press.minWidth, press.startWidth + Math.round(dx / k));
        press.height = Math.max(press.minHeight, press.startHeight + Math.round(dy / k));
        sizeTo(press.group, press.width, press.height);
        redraw();
      }

      function end(event) {
        if (event.pointerId !== press.pointerId) return;
        const done = press;
        press = null;
        window.removeEventListener('pointermove', follow, true);
        window.removeEventListener('pointerup', end, true);
        window.removeEventListener('pointercancel', end, true);
        document.removeEventListener('selectstart', block);
        // Every press on the handle, moved or not: its click must not select.
        swallowClick();
        if (done.resizing) {
          if (event.type === 'pointercancel') {
            sizeTo(done.group, done.startWidth, done.startHeight);
          } else {
            // Written again, so a fit made while the handle was held does
            // not outlast the user's own release.
            sizeTo(done.group, done.width, done.height);
            commitBox(done.group);
          }
          redraw();
        }
        endGesture();
      }

      function block(event) {
        event.preventDefault();
      }

      canvas.addEventListener('pointerdown', (event) => {
        if (press !== null || event.button !== 0 || event.ctrlKey) return;
        const handle = event.target.closest('[data-pjx-graph-group-resize]');
        const group = handle && ownNode(handle);
        if (!group || !group.hasAttribute('data-pjx-graph-group')) return;
        const startWidth = painted(group, 'group-w');
        const startHeight = painted(group, 'group-h');
        // Taken at the press, so a member swapped mid-gesture cannot move
        // the bound.
        const smallest = smallestBox(group);
        press = {
          group: group, pointerId: event.pointerId, resizing: false,
          clientX: event.clientX, clientY: event.clientY,
          startWidth: startWidth, startHeight: startHeight,
          width: startWidth, height: startHeight,
          minWidth: smallest.width, minHeight: smallest.height,
        };
        // On window and capturing, as for a node drag, and tied to the
        // stage's life, so dropping the stage abandons the resize.
        window.addEventListener('pointermove', follow, { capture: true, signal: signal });
        window.addEventListener('pointerup', end, { capture: true, signal: signal });
        window.addEventListener('pointercancel', end, { capture: true, signal: signal });
        document.addEventListener('selectstart', block, { signal: signal });
        // From the press, so a reconcile waits for the whole gesture.
        beginGesture();
      }, { signal: signal });
    }

    // Stored and reported as a tab drop by the same distance would be. A
    // group is never a member, so no membership is judged, and nothing
    // selects. A group with no server position has no base to store from.
    function moveByKey(group, dx, dy) {
      if (!positioned(group)) return false;
      const done = {
        items: carried(group).map((entry) => ({
          node: entry, x: painted(entry, 'node-x') + dx, y: painted(entry, 'node-y') + dy,
        })),
      };
      done.items.forEach((moved) => moveTo(moved.node, moved.x, moved.y));
      redraw();
      storeMoves(done);
      return true;
    }

    // Only a group the user can resize by its handle resizes by the keys;
    // the group carries no flag, so the handle itself is the sign. A press
    // against the bound changes nothing and reports nothing, but is still
    // taken, so a key held there does not scroll the page.
    function resizeByKey(group, dw, dh) {
      // A collapsed box shows at a node's size; its own size waits for expand.
      if (group.hasAttribute('data-pjx-graph-group-collapsed')) return false;
      const handles = Array.from(group.querySelectorAll('[data-pjx-graph-group-resize]'));
      if (!handles.some((handle) => ownNode(handle) === group)) return false;
      const smallest = smallestBox(group);
      const width = painted(group, 'group-w');
      const height = painted(group, 'group-h');
      const nextWidth = Math.max(smallest.width, width + dw);
      const nextHeight = Math.max(smallest.height, height + dh);
      if (nextWidth === width && nextHeight === height) return true;
      sizeTo(group, nextWidth, nextHeight);
      redraw();
      commitBox(group);
      return true;
    }

    // Arrows move a focused group and Shift plus arrows resize it. Matched
    // on the target itself, not closest, so a key pressed in a member's
    // control, on the handle, on a port or on a nested stage's group is left
    // to whoever owns it. Ctrl and Meta belong to the browser and the system.
    // A held gesture's release would undo or double the key's change, so
    // keys wait for it. A key that is not taken is not prevented either.
    function listenForKeys() {
      canvas.addEventListener('keydown', (event) => {
        if (event.defaultPrevented || event.ctrlKey || event.metaKey || gestures > 0) return;
        if (!own(ARROWS, event.key) || !isOwnGroupBox(event.target, root)) return;
        const arrow = ARROWS[event.key];
        const step = event.altKey ? 1 : KEY_STEP;
        const taken = event.shiftKey
          ? resizeByKey(event.target, arrow.x * step, arrow.y * step)
          : moveByKey(event.target, arrow.x * step, arrow.y * step);
        if (taken) event.preventDefault();
      }, { signal: signal });
    }

    // Enter and Space select a focused edge as a click does. Matched on the
    // target itself, so a nested stage's edge is left to that stage. The arrows
    // stay the groups', and Escape is left to a dialog around the stage.
    function listenForEdgeKeys() {
      canvas.addEventListener('keydown', (event) => {
        if (event.defaultPrevented || event.ctrlKey || event.metaKey) return;
        if (event.key !== 'Enter' && event.key !== ' ') return;
        const target = event.target;
        if (target.parentNode !== plane || !target.classList.contains('pjx-graph__edge')) return;
        const id = target.getAttribute('data-edge-id');
        if (!id) return;
        // Taken even when vetoed or already selected, so Space never scrolls.
        event.preventDefault();
        choose('edge', id);
      }, { signal: signal });
    }

    // Delegated, so a button swapped in later needs no rebinding. ownNode
    // leaves a nested stage's button to that stage, and a button that is not
    // inside one of this stage's groups does nothing. The click does not
    // select the group.
    function listenForCollapse() {
      canvas.addEventListener('click', (event) => {
        const button = event.target.closest('[data-pjx-graph-group-collapse]');
        const group = button && ownNode(button);
        if (!group || !group.hasAttribute('data-pjx-graph-group')) return;
        const id = group.getAttribute('data-node-id');
        setCollapsed(group, !collapsed.has(id));
      }, { signal: signal });
    }

    // Capturing, so it runs before the selection listener on the canvas.
    canvas.addEventListener('click', (event) => {
      if (!swallow) return;
      swallow = false;
      event.stopImmediatePropagation();
    }, { capture: true, signal: signal });

    // htmx settles a swapped element by writing the server's style attribute
    // back, undoing the placement made when it landed. Place it again.
    root.addEventListener('htmx:afterSettle', (event) => {
      nodesOf(root, viewport).forEach((node) => {
        if (event.target.contains(node)) placedWith.delete(node);
      });
      reconcile();
      resyncPanel(root, event.target);
    }, { signal: signal });

    listenForSelection(root, canvas, viewport, plane, choose,
      () => deselect('background'), signal);
    listenForDrag();
    listenForWire();
    listenForResize();
    listenForKeys();
    listenForEdgeKeys();
    listenForCollapse();
    groupChanges.set(root, changeGroup);
    groupFits.set(root, fitAround);
    groupCollapses.set(root, setCollapsed);
    return {
      root: root, box: box, inAnchor: inAnchor, outAnchor: outAnchor, fit: fit, zoomBy: zoomBy,
      // An argument is never a reason: the app's call is always "api".
      drawEdges: drawEdges, select: select, selectEdge: selectEdge,
      deselect: () => deselect('api'), reconcile: reconcile,
      setPositions: setPositions, hasSavedView: hasSavedView,
      reveal: reveal, restoreView: restoreView,
    };
  }

  // An edge or a node is drawn from these. style stays unwatched, since
  // placing a node writes it.
  const WATCHED = ['data-x', 'data-y', 'data-from', 'data-to', 'data-port', 'data-state',
    'data-label', 'data-to-port', 'data-aria-label', 'data-over'];

  // The copies the engine draws inside a node, and the ones it has taken out.
  const OVER = 'pjx-graph__edge-over';
  const discarded = new WeakSet();

  // A copy the engine put in or took out itself. One something else removed,
  // as a morph does, is neither, so it is drawn again.
  function isOwnCopy(node) {
    return node.nodeType === 1 && node.classList.contains(OVER)
      && (node.isConnected || discarded.has(node));
  }

  // The edge planes hold drawing only, the engine's own and a nested stage's,
  // so their changes are skipped; otherwise every redraw would schedule the
  // next. A watched name on the app's own markup inside a node is not ours.
  function concernsGraph(m) {
    if (m.target.closest('svg.pjx-graph__edge-plane, svg.' + OVER)) return false;
    const moved = [...m.addedNodes, ...m.removedNodes];
    if (moved.length > 0 && moved.every(isOwnCopy)) return false;
    return m.type === 'childList' || m.target.matches('[data-pjx-graph-edge], [data-node-id]');
  }

  // Swaps inside the viewport, and edits to what an edge or node is drawn
  // from, reconcile once, in the next frame, however many records they make.
  function observeViewport(viewport, instance, signal) {
    let pending = false;
    const observer = new MutationObserver((mutations) => {
      if (pending || !mutations.some(concernsGraph)) return;
      pending = true;
      requestAnimationFrame(() => {
        pending = false;
        instance.reconcile();
      });
    });
    observer.observe(viewport, { childList: true, subtree: true, attributeFilter: WATCHED });
    signal.addEventListener('abort', () => observer.disconnect());
  }

  // The panel is looked up on every call, never kept, since htmx may swap it.
  // Only the root's direct child is its panel; one deeper belongs to a nested
  // stage.
  function panelOf(root, fn) {
    if (!(root instanceof Element) || !get(root)) {
      throw new Error('pjx.graph.panel.' + fn + ': expected a mounted [data-pjx-graph] stage');
    }
    const panel = root.querySelector(':scope > [data-pjx-graph-panel]');
    if (!panel) {
      throw new Error('pjx.graph.panel.' + fn + ': stage has no [data-pjx-graph-panel]');
    }
    return panel;
  }

  // Back shows only when there is somewhere to go back to. A nested stage's
  // panel in this one's content has its own back button, which is not ours,
  // and an app-made panel may have none at all.
  function syncBack(panel, history) {
    const back = Array.from(panel.querySelectorAll('[data-pjx-graph-panel-back]'))
      .find((button) => button.closest('[data-pjx-graph-panel]') === panel);
    if (back) back.hidden = history.length <= 1;
  }

  function newest(history) {
    return history.length ? history[history.length - 1] : null;
  }

  // A swapped panel comes back as the server rendered it: back hidden, and
  // possibly closed. Its history is brought in line, so back shows only
  // where there is somewhere to go and a closed panel forgets what it showed.
  function resyncPanel(root, target) {
    const panel = root.querySelector(':scope > [data-pjx-graph-panel]');
    if (!panel || !(panel.contains(target) || target.contains(panel))) return;
    const history = histories.get(root);
    if (panel.getAttribute('data-open') !== 'true') history.length = 0;
    syncBack(panel, history);
  }

  // The app calls this, usually from its own select listener; the id is
  // anything it can show, so it is not checked against the nodes.
  function openPanel(root, id) {
    const panel = panelOf(root, 'open');
    if (typeof id !== 'string' || id === '') {
      throw new Error('pjx.graph.panel.open: expected a non-empty string id');
    }
    const history = histories.get(root);
    // Showing what is already shown changes nothing.
    if (panel.getAttribute('data-open') === 'true' && newest(history) === id) return true;
    history.push(id);
    panel.setAttribute('data-open', 'true');
    syncBack(panel, history);
    root.dispatchEvent(new CustomEvent('pjx:graph:panel:open',
      { bubbles: true, detail: { id: id } }));
    return true;
  }

  // Going back shows the previous id again, so the app hears it as an open.
  function backPanel(root) {
    const panel = panelOf(root, 'back');
    const history = histories.get(root);
    if (history.length <= 1) return false;
    history.pop();
    panel.setAttribute('data-open', 'true');
    syncBack(panel, history);
    root.dispatchEvent(new CustomEvent('pjx:graph:panel:open',
      { bubbles: true, detail: { id: newest(history) } }));
    return true;
  }

  // The history is forgotten only once no listener has vetoed the close, so
  // a vetoed close leaves back exactly where it was.
  function closePanel(root) {
    const panel = panelOf(root, 'close');
    if (panel.getAttribute('data-open') !== 'true') return true;
    const history = histories.get(root);
    // null when the server rendered the panel open and nothing was opened since.
    const id = newest(history);
    const allowed = root.dispatchEvent(new CustomEvent('pjx:graph:panel:before-close',
      { bubbles: true, cancelable: true, detail: { id: id } }));
    if (!allowed) return false;
    panel.setAttribute('data-open', 'false');
    history.length = 0;
    syncBack(panel, history);
    root.dispatchEvent(new CustomEvent('pjx:graph:panel:close',
      { bubbles: true, detail: { id: id } }));
    return true;
  }

  // On the root, since the panel sits beside the canvas and its clicks never
  // reach the canvas listeners. Delegated, so a panel swapped in later needs
  // no rebinding; a button in a nested stage's panel is left to that stage.
  function listenForPanel(root, signal) {
    root.addEventListener('click', (event) => {
      const button = event.target.closest(
        '[data-pjx-graph-panel-close], [data-pjx-graph-panel-back]');
      const panel = button && button.closest('[data-pjx-graph-panel]');
      if (!panel || panel !== root.querySelector(':scope > [data-pjx-graph-panel]')) return;
      if (button.hasAttribute('data-pjx-graph-panel-close')) closePanel(root);
      else backPanel(root);
    }, { signal: signal });
  }

  // The stage is looked up on every call, never kept, since htmx may swap it.
  function groupsStage(root, fn) {
    if (!(root instanceof Element) || !get(root)) {
      throw new Error('pjx.graph.groups.' + fn + ': expected a mounted [data-pjx-graph] stage');
    }
  }

  // Read live, so a node the app has just added or swapped in is found.
  function stageNodes(root) {
    const viewport = root.querySelector(':scope > .pjx-graph__canvas > .pjx-graph__viewport');
    return viewport ? nodesOf(root, viewport) : [];
  }

  // Moves a node in or out of a group with no drag. leave comes from the
  // node's attribute as it stands, not from the groups the stage shows as a
  // drop's does, so an app can clear a membership whose group is gone.
  function setMember(root, nodeId, groupId) {
    groupsStage(root, 'setMember');
    const fail = (reason) => new Error('pjx.graph.groups.setMember: ' + reason);
    const nodes = stageNodes(root);
    const named = (id) => nodes.filter((el) => el.getAttribute('data-node-id') === id);
    const node = typeof nodeId === 'string' ? named(nodeId)[0] : undefined;
    if (!node) throw fail('no node "' + nodeId + '"');
    if (node.hasAttribute('data-pjx-graph-group')) throw fail('"' + nodeId + '" is a group');
    if (groupId !== null && !(typeof groupId === 'string'
        && named(groupId).some((el) => el.hasAttribute('data-pjx-graph-group')))) {
      throw fail('no group "' + groupId + '"');
    }
    const current = node.getAttribute('data-pjx-graph-group-member');
    if (current === groupId) return true;
    return groupChanges.get(root)(node, current, groupId);
  }

  // The app owns membership, so ids naming a group the stage does not show
  // are listed too; a group is never a member.
  function members(root, groupId) {
    groupsStage(root, 'members');
    if (typeof groupId !== 'string') {
      throw new Error('pjx.graph.groups.members: expected a string group id');
    }
    return stageNodes(root)
      .filter((node) => !node.hasAttribute('data-pjx-graph-group')
        && node.getAttribute('data-pjx-graph-group-member') === groupId)
      .map((node) => node.getAttribute('data-node-id'));
  }

  // One of this stage's groups by id; a plain node or a nested stage's
  // group is never one.
  function stageGroup(root, groupId, fn) {
    groupsStage(root, fn);
    const group = typeof groupId === 'string'
      ? stageNodes(root).find((el) => el.hasAttribute('data-pjx-graph-group')
        && el.getAttribute('data-node-id') === groupId)
      : null;
    if (!group) throw new Error('pjx.graph.groups.' + fn + ': no group "' + groupId + '"');
    return group;
  }

  // Where the group shows and its size, a stored drop or resize included.
  function boxOfGroup(group) {
    return {
      x: painted(group, 'node-x'), y: painted(group, 'node-y'),
      width: painted(group, 'group-w'), height: painted(group, 'group-h'),
    };
  }

  function groupBounds(root, groupId) {
    return boxOfGroup(stageGroup(root, groupId, 'bounds'));
  }

  // A number pads every side; an object pads the sides it names and 24 the
  // others. Keys that are not sides are ignored.
  function paddingOf(padding) {
    const fail = () => new Error('pjx.graph.groups.fit: padding must be a finite number'
      + ' >= 0, or an object of them by side');
    const usable = (value) => typeof value === 'number' && Number.isFinite(value) && value >= 0;
    const given = padding === undefined ? GROUP_PAD : padding;
    if (typeof given === 'number') {
      if (!usable(given)) throw fail();
      return { top: given, right: given, bottom: given, left: given };
    }
    if (given === null || typeof given !== 'object' || Array.isArray(given)) throw fail();
    const pad = {};
    ['top', 'right', 'bottom', 'left'].forEach((side) => {
      pad[side] = given[side] === undefined ? GROUP_PAD : given[side];
      if (!usable(pad[side])) throw fail();
    });
    return pad;
  }

  // Every argument is checked before anything changes, so a bad one leaves
  // the group as it was.
  function fitGroup(root, groupId, padding) {
    const group = stageGroup(root, groupId, 'fit');
    groupFits.get(root)(group, paddingOf(padding));
    return boxOfGroup(group);
  }

  // Every argument is checked before anything changes, so a bad call leaves
  // the stage, its events and its record as they were. A group without a
  // button collapses too: the button is only one way in.
  function collapseGroup(root, groupId, collapsed) {
    const group = stageGroup(root, groupId, 'collapse');
    if (typeof collapsed !== 'boolean') {
      throw new Error('pjx.graph.groups.collapse: collapsed must be true or false');
    }
    return groupCollapses.get(root)(group, collapsed);
  }

  function mount(root) {
    if (!(root instanceof Element) || !root.hasAttribute('data-pjx-graph')) {
      throw new Error('pjx.graph.mount: expected a [data-pjx-graph] element');
    }
    const existing = instances.get(root);
    // An innerHTML swap of the root replaces the canvas under a live instance,
    // which is then bound to parts that are gone.
    if (existing && canvases.get(root) === root.querySelector(':scope > .pjx-graph__canvas')) {
      return existing;
    }
    if (existing) drop(root);
    const canvas = part(root, '.pjx-graph__canvas', true);
    const viewport = part(canvas, '.pjx-graph__viewport', true);
    const plane = part(viewport, 'svg.pjx-graph__edge-plane', true);
    part(viewport, '.pjx-graph__nodes', false);
    const life = new AbortController();
    const view = attachZoom(root, canvas, viewport, life.signal);
    // Framed once a fit has run over a canvas that has a size, or never needed.
    const state = { framed: view.restored };
    const instance = createInstance(root, canvas, viewport, plane, view, life.signal, state);
    instances.set(root, instance);
    canvases.set(root, canvas);
    lives.set(root, life);
    histories.set(root, []);
    observeViewport(viewport, instance, life.signal);
    listenForControls(root, canvas, instance, life.signal);
    listenForPanel(root, life.signal);
    // A restored view is where the user left off; only a fresh stage is framed.
    // Edges are drawn before ready, so whatever waits on ready sees them.
    if (view.restored) {
      instance.drawEdges();
      settle(root, canvas, view);
    } else {
      whenLaidOut(canvas, life.signal, () => {
        instance.fit();
        state.framed = canvas.clientWidth > 0 && canvas.clientHeight > 0;
        instance.drawEdges();
        settle(root, canvas, view);
        if (state.framed) runWaiting(state);
      });
    }
    return instance;
  }

  function get(root) {
    return instances.get(root) || null;
  }

  // A root that has left the document is gone for good, so its instance
  // stops and get() forgets it; a root put back later is mounted afresh.
  function drop(root) {
    const life = lives.get(root);
    if (!life) return;
    life.abort();
    lives.delete(root);
    canvases.delete(root);
    histories.delete(root);
    instances.delete(root);
  }

  // The stages in a subtree, its own root included.
  function stagesIn(subtree) {
    const stages = Array.from(subtree.querySelectorAll('[data-pjx-graph]'));
    if (subtree.matches && subtree.matches('[data-pjx-graph]')) {
      stages.unshift(subtree);
    }
    return stages;
  }

  function boot(subtree) {
    const stages = stagesIn(subtree);
    // Markup swapped into a stage's canvas lands inside a root nobody added.
    const owner = subtree.closest && subtree.closest('[data-pjx-graph]');
    if (owner && !stages.includes(owner)) stages.unshift(owner);
    stages.forEach((stage) => {
      // One broken stage must not keep the others on the page from booting.
      try {
        mount(stage);
      } catch (error) {
        console.error(error);
      }
    });
  }

  function watch() {
    boot(document);
    // Observing only after the parser is done: a stage it is still streaming
    // is seen before its children exist and would fail to mount. A batch is
    // judged by where its nodes ended up: a root moved within it is still in
    // the document and keeps its instance, and one added and removed within
    // it is not mounted, since nothing would be left to drop it.
    new MutationObserver((mutations) => {
      mutations.forEach((m) => {
        m.removedNodes.forEach((node) => {
          if (node.nodeType === 1 && !node.isConnected) stagesIn(node).forEach(drop);
        });
        m.addedNodes.forEach((node) => {
          if (node.nodeType === 1 && node.isConnected) boot(node);
        });
      });
    }).observe(document.documentElement, { childList: true, subtree: true });
  }

  // Covers stages the observer never sees added, e.g. one that gained
  // data-pjx-graph or its parts after insertion.
  document.addEventListener('htmx:load', (event) => {
    if (event.target.querySelectorAll) boot(event.target);
  });
  if (document.readyState === 'loading') {
    document.addEventListener('DOMContentLoaded', watch);
  } else {
    watch();
  }

  graph.mount = mount;
  graph.get = get;
  graph.panel = { open: openPanel, close: closePanel, back: backPanel };
  graph.groups = {
    setMember: setMember, members: members, bounds: groupBounds, fit: fitGroup,
    collapse: collapseGroup,
  };
})();
