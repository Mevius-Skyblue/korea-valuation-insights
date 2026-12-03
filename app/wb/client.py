"""P7-U2 browser-side helpers of the work screen (config/p7u2.yaml kpi_bar, shortcuts, save_guard), one small script.

Streamlit draws the page; a few things only the browser knows: whether the KPI band has scrolled out of view, key presses,
and the window being closed. A zero-height st.iframe (same origin, like the copy button) puts one <script> into the app
document once per version; the script reads the screen state from a hidden element (#kvi-state, drawn by Python on every
run) and only adds classes / clicks the screen's own buttons - it keeps no state of its own on the server.

    body.kvi-mini   the KPI band is out of view on a tab with the bar -> the fixed 44px bar (CSS in style.py) shows
    body.kvi-exp    the bar's [▾ 펼치기]: a copy of the six KPI cells lies under the bar (closed by ▴, outside click, top)
    keys            1-8 tabs (8 = 변경 이력), J / K judgement rows, / (or Ctrl K) company search, Esc close, ? key list
                    (ignored while typing). KVI2 R3-9: the tab keys press the left menu's own items, J / K press two hidden
                    buttons of the judgement list (one move function on the server, app/wb/pages/judge.move), / on a page
                    without a company search box goes to the company list first and focuses its box there
    scroll          an element with data-kv-scroll (drawn by Python, a new value per move) is scrolled to the middle once
    beforeunload    a warning when there are changes after the last confirmation (data-dirty > 0)
"""

from __future__ import annotations

import streamlit as st

from app.wb import components as ui

VERSION = "r6-s"  # KVI2 R3-9: keys 1~8 by the menu items, / on every screen, J / K by the server, data-kv-scroll
KEYS = [
    ("1 ~ 8", "작업 탭 이동"),
    ("J / K", "판단 목록 다음 · 이전 항목"),
    ("/", "회사 검색"),  # KVI2 R3-10 (1-B 21): Ctrl K is still handled where the browser lets it through, not shown
    ("Esc", "열린 창 닫기"),
    ("?", "단축키 목록"),
]

_JS = r"""
(function () {
  var W = window, D = W.document;  // runs in the app document (put there by the iframe below)
  function S() { var e = D.getElementById('kvi-state'); return e ? e.dataset : {}; }
  function main() { return D.querySelector('section.stMain') || D.querySelector('[data-testid="stMain"]'); }
  function toTop() { var m = main(); if (m) m.scrollTop = 0; W.scrollTo(0, 0); }
  // ---------------------------------------------------------------- KPI bar
  var io = null, band = null, lastPage = null;
  function collapse() { D.body.classList.remove('kvi-exp'); var o = D.getElementById('kvi-overlay'); if (o) o.remove(); }
  function expand() {
    var b = D.querySelector('.st-key-kpiband'); if (!b) return;
    collapse();
    var o = b.cloneNode(true); o.id = 'kvi-overlay'; o.className = 'kvi-overlay';
    var rc = b.getBoundingClientRect(); o.style.left = (rc.left - 14) + 'px'; o.style.width = (rc.width + 28) + 'px';
    o.querySelectorAll('button, input, iframe').forEach(function (x) { x.setAttribute('tabindex', '-1'); x.disabled = true; });
    D.body.appendChild(o); D.body.classList.add('kvi-exp');
  }
  // KVI2 R3-4 0-3: the fixed bar starts right of the menu and its content at the body's left line (main block container)
  function place() {
    var bar = D.querySelector('.st-key-minibar'), mb = D.querySelector('[data-testid="stMainBlockContainer"]');
    if (!bar || !mb) return;
    var sb = D.querySelector('section[data-testid="stSidebar"]'), left = 0;
    if (sb) { var r = sb.getBoundingClientRect(); if (r.width > 40 && r.right > 0 && W.getComputedStyle(sb).display !== 'none') left = r.right; }
    var cs = W.getComputedStyle(mb), rc = mb.getBoundingClientRect();
    var cl = rc.left + parseFloat(cs.paddingLeft || 0), cr = rc.right - parseFloat(cs.paddingRight || 0);
    bar.style.left = left + 'px';
    // KVI2 R6-0F (item 4): the bar ends at the window's right edge (it kept the full window width after moving right of the
    // menu, so its right part - the expand button - was off screen)
    bar.style.width = Math.max(D.documentElement.clientWidth - left, 0) + 'px'; bar.style.boxSizing = 'border-box';
    bar.style.paddingLeft = Math.max(cl - left, 12) + 'px';
    bar.style.paddingRight = Math.max(W.innerWidth - cr, 12) + 'px';
    fitMini();
  }
  // KVI2 R6-0F (item 4): the bar's numbers never run past its right edge - the last items go first (the company and the
  // per share stay); the hidden ones are listed in the bar's tooltip
  function fitMini() {
    var box = D.querySelector('.st-key-minibar .kvi-mini-items'); if (!box) return;
    var its = Array.prototype.slice.call(box.children).filter(function (x) { return x.classList.contains('i'); });
    its.forEach(function (x) { x.style.removeProperty('display'); });
    var hid = [];
    var co = its.length && its[0].classList.contains('kvi-mini-co') ? 1 : 0;  // keep the company and the first number
    for (var i = its.length - 1; i > co && box.scrollWidth > box.clientWidth; i--) {
      its[i].style.display = 'none'; hid.unshift((its[i].innerText || '').replace(/\s+/g, ' ').trim());
    }
    if (co && box.scrollWidth > box.clientWidth) {  // narrow: the name goes too (it is in the page head and the tooltip)
      its[0].style.display = 'none'; hid.unshift((its[0].innerText || '').replace(/\s+/g, ' ').replace(/\s*›\s*$/, '').trim());
    }
    box.querySelectorAll('.k').forEach(function (k) { k.style.removeProperty('display'); });
    if (box.scrollWidth > box.clientWidth) {  // still too wide: the number without its label (the label in the tooltip)
      box.querySelectorAll('.k').forEach(function (k) { k.style.display = 'none'; });
      hid.unshift((its[co] && its[co].querySelector('.k') || {}).innerText || '');
    }
    box.title = hid.filter(Boolean).join(' · ');
  }
  W.addEventListener('resize', function () { if (D.body.classList.contains('kvi-mini')) place(); });
  // KVI2 R3-9: one scroll per new marker (J / K / 다음 미처리, the limits section of 평가 방법), to the middle of the window
  function scrollMark() {
    var m = D.querySelector('[data-kv-scroll]:not([data-kv-done])'); if (!m) return;
    m.setAttribute('data-kv-done', '1');
    var box = m.dataset.kvScrollAt ? m : ((m.closest && m.closest('[class*="st-key-kvjrow_"]')) || m);
    function go() { box.scrollIntoView({ block: m.dataset.kvScrollAt || 'center', behavior: 'auto' }); }
    W.requestAnimationFrame(go);
    W.setTimeout(go, 350);  // once more after the rest of the run has been drawn (an opened row grows below)
  }
  // KVI2 R3-10 (1-B 3, 1-C 63 · 69): every page move - not only the tabs that draw #kvi-state - goes to the top, closes an
  // open popup (the session menu stayed open over the company list) and drops a '#…' left in the address
  function qp() { try { return new W.URLSearchParams(W.location.search); } catch (e) { return null; } }
  function pageKey() { var q = qp(), s = S(); return (s.page || '') + '|' + (q ? (q.get('p') || '') + '|' + (q.get('sid') || '') : ''); }
  function closePopups() {
    D.querySelectorAll('[data-testid="stPopover"] button[aria-expanded="true"]').forEach(function (b) { b.click(); });
  }
  function dropHash() {
    if (W.location.hash) { try { W.history.replaceState(W.history.state, '', W.location.pathname + W.location.search); } catch (e) { /* ignore */ } }
  }
  // an in-page link '#id' (the summary's 「이상 신호 →」): scroll there, then take the hash out of the address
  W.addEventListener('hashchange', function () {
    var id = decodeURIComponent((W.location.hash || '').slice(1)); if (!id) return;
    var el = D.getElementById(id); if (el) el.scrollIntoView({ block: 'start' });
    W.setTimeout(dropHash, 50);
  });
  // KVI2 R3-10 (1-C 37): Back / Forward change the address only - press the menu item of the address' page so the screen
  // follows (the same move as a click: nav.go)
  var BTN = { summary: 'tab_summary', assume: 'tab_assume', dcf: 'tab_dcf', rel: 'tab_rel', premium: 'tab_premium', fin: 'tab_fin',
    events: 'tab_events', history: 'history', sessions: 'sessions', start: 'home', ref_rates: 'ref_rates', ref_accuracy: 'ref_accuracy',
    ref_premium: 'ref_premium', calc: 'calc', ref_method: 'ref_method', ref_valid: 'ref_valid', ref_guide: 'ref_guide', changelog: 'changelog' };
  W.addEventListener('popstate', function () {
    W.__kviPop = Date.now();  // KVI2 R3-10F: the address sync below waits while Back / Forward move the screen
    var q = qp(); if (!q) return;
    var p = q.get('p') || '', b = BTN[p];
    if (p === 'landing' || (!p && !q.get('sid'))) { press('.st-key-rail_brand button') || press('.st-key-drawer_brand button'); return; }
    if (b) { press('.st-key-rail_' + b + ' button') || press('.st-key-drawer_' + b + ' button'); }
    else if (p === 'export') { press('.st-key-top_export button'); }
  });
  function searchBox() { return D.querySelector('.st-key-home_q input') || D.querySelector('.st-key-lp_q input'); }
  // KVI2 R3-9 (item 54): readable names of icon-only buttons (the map is drawn by app/wb/rail.aria)
  function aria() {
    var e = D.getElementById('kvi-aria'); if (!e) return;
    var m = []; try { m = JSON.parse(e.dataset.map || '[]'); } catch (err) { return; }
    m.forEach(function (p) {
      D.querySelectorAll(p[0]).forEach(function (b) { if (b.getAttribute('aria-label') !== p[1]) b.setAttribute('aria-label', p[1]); });
    });
  }
  var sessTold = false;
  function sessGone() {  // KVI2 R3-10 (1-C 38)
    var e = D.getElementById('kvi-sess'); if (!e || sessTold) return;
    var n = +(e.dataset.n || 0), k = 'kvi_had_sessions';
    try {
      if (n > 0) { W.sessionStorage.setItem(k, '1'); return; }
      if (W.sessionStorage.getItem(k) === '1') {
        W.sessionStorage.removeItem(k); sessTold = true;
        var b = D.createElement('div'); b.className = 'kvi-copied'; b.setAttribute('role', 'status'); b.textContent = e.dataset.msg || '';
        D.body.appendChild(b); W.setTimeout(function () { b.remove(); }, 6000);
      }
    } catch (x) { /* storage off */ }
  }
  function watch() {
    scrollMark();
    sessGone();
    var cp = D.querySelector('[data-kv-closepop]:not([data-kv-done])');
    if (cp) { cp.setAttribute('data-kv-done', '1'); closePopups(); }
    aria();
    if (W.__kviFocus) { var q = searchBox(); if (q) { W.__kviFocus = 0; toTop(); q.focus(); } }
    var s = S(), b = D.querySelector('.st-key-kpiband') || D.querySelector('.st-key-wstop');
    D.body.classList.toggle('kvi-nokpi', !D.querySelector('.st-key-kpiband'));
    var pk = pageKey();
    if (pk !== lastPage) { if (lastPage !== null) { toTop(); collapse(); closePopups(); dropHash(); } lastPage = pk; }
    if (s.bar !== '1' || !b) { D.body.classList.remove('kvi-mini'); collapse(); }
    if (b !== band) {
      if (io) io.disconnect();
      band = b;
      if (b) {
        io = new W.IntersectionObserver(function (es) {
          var vis = es[es.length - 1].isIntersecting;
          D.body.classList.toggle('kvi-mini', !vis && S().bar === '1');
          if (!vis) place();
          if (vis) collapse();
        }, { threshold: 0 });
        io.observe(b);
      }
    }
  }
  // KVI2 R3-10F (item 1): the address follows the page that was drawn. Streamlit writes ?p= from a message of the run
  // that moved the page; when the next run starts at once (a confirm window cancelled, a popup closed with Esc, a quick
  // click) that message can be dropped and the address stays on the old page. Every run writes the server's address
  // into #kvi-url; once no run is going, a different p / sid is pushed (as Streamlit would have), other keys replaced.
  function syncUrl() {
    var e = D.getElementById('kvi-url'); if (!e) return;
    var app = D.querySelector('.stApp'); if (app && app.getAttribute('data-test-script-state') === 'running') return;
    if (W.__kviPop && Date.now() - W.__kviPop < 4000) return;
    var want; try { want = new W.URLSearchParams(e.dataset.qs || ''); } catch (x) { return; }
    var have = qp(); if (!have) return;
    // KVI2 R6-0G (item 4): on the hosted app this document is a frame - the address bar the visitor sees belongs to the
    // host page, which follows Streamlit's SET_QUERY_PARAM message (lost with the run's message): send it too
    var qsNow = e.dataset.qs || '';
    if (W.parent !== W && W.__kviHostQs !== qsNow) {
      try { W.parent.postMessage({ stCommVersion: 1, type: 'SET_QUERY_PARAM', queryParams: qsNow ? '?' + qsNow : '' }, '*'); } catch (x) { /* ignore */ }
      W.__kviHostQs = qsNow;
    }
    var keys = ['p', 'sid', 'm', 'lang'], diff = false, page = false;
    keys.forEach(function (k) { if ((want.get(k) || '') !== (have.get(k) || '')) { diff = true; if (k === 'p' || k === 'sid') page = true; } });
    if (!diff) return;
    var url = W.location.pathname + (e.dataset.qs ? '?' + e.dataset.qs : '');
    try { page ? W.history.pushState(W.history.state, '', url) : W.history.replaceState(W.history.state, '', url); } catch (x) { /* ignore */ }
  }
  W.setInterval(syncUrl, 700);
  // KVI2 R3-10F (item 12): a menu item's tooltip (「확인할 판단 33건」) does not open over the item above (Streamlit
  // places its tooltips above the target; 1-C 67 rule: never over what you are about to click).
  // KVI2 R6-0H (item 5): to the right of the menu it covered the first line of the page (「Categories」 list) -> it now
  // stays inside the menu: as wide as the menu at most, just under the item (above it near the bottom of the window)
  function sideTip(tgt) {
    var box = D.querySelector('[data-testid="stTooltipContent"]'); if (!box) return;
    var pop = box.closest('[data-baseweb="popover"]') || box.parentElement; if (!pop) return;
    var r = tgt.getBoundingClientRect(), sb = D.querySelector('section[data-testid="stSidebar"]');
    var s = sb ? sb.getBoundingClientRect() : { left: 0, right: r.right, width: r.right };
    var maxw = Math.max(120, s.width - 16);
    box.style.maxWidth = maxw + 'px'; pop.style.maxWidth = maxw + 'px';
    var pr = pop.getBoundingClientRect(), h = pr.height;
    var x = Math.max(s.left + 8, Math.min(r.left, s.right - 8 - pr.width));
    var y = r.bottom + 4;
    if (y + h > W.innerHeight - 4) y = Math.max(4, r.top - h - 4);
    // the tooltip layer is placed by its transform (inset 0 auto auto 0): move it there
    pop.style.transform = 'translate3d(' + Math.round(x) + 'px, ' + Math.round(y) + 'px, 0px)';
    // KVI2 R6-S (item 6): it may cover the next menu items while shown - a click there still reaches that item
    pop.style.pointerEvents = 'none'; box.style.pointerEvents = 'none';
  }
  D.addEventListener('mouseover', function (e) {
    var tgt = e.target.closest ? e.target.closest('section[data-testid="stSidebar"] [data-testid="stTooltipHoverTarget"]') : null;
    if (!tgt) return;
    [120, 300, 600].forEach(function (ms) { W.setTimeout(function () { sideTip(tgt); }, ms); });
  });
  var pending = false;
  new W.MutationObserver(function () {
    if (pending) return; pending = true;
    W.requestAnimationFrame(function () { pending = false; watch(); });
  }).observe(D.body, { childList: true, subtree: true });
  D.addEventListener('click', function (e) {
    var t = e.target.closest ? e.target.closest('.kvi-exp-btn') : null;
    if (t) { e.preventDefault(); e.stopPropagation(); D.body.classList.contains('kvi-exp') ? collapse() : expand(); return; }
    if (e.target.closest && e.target.closest('.kvi-help-x')) { hideHelp(); return; }
    if (D.body.classList.contains('kvi-exp') && !(e.target.closest && (e.target.closest('#kvi-overlay') || e.target.closest('.st-key-minibar')))) collapse();
  }, true);
  // ---------------------------------------------------------------- tooltips (KVI2 R3-9 item 3)
  // A ⓘ box opens above its mark by CSS; near the top of the window (or inside a box that scrolls sideways, which cuts
  // anything outside it) it was cut. On hover / focus the box is placed in window coordinates instead: above when there is
  // room, else below, and moved sideways to stay inside the window.
  function placeTip(t) {
    var b = t.querySelector(':scope > .kv-tip-b'); if (!b) return;
    var r = t.getBoundingClientRect(), M = 6, E = 4;
    b.style.position = 'fixed'; b.style.transform = 'none'; b.style.bottom = 'auto'; b.style.right = 'auto';
    b.style.left = '0px'; b.style.top = '0px';
    // KVI2 R3-10 (1-B 33, 1-C 67): below the mark first (above, it covered the rows, the status band and the head);
    // above only when there is no room below
    var bw = b.offsetWidth, bh = b.offsetHeight, top = r.bottom + M;
    if (top + bh > W.innerHeight - E) top = r.top - bh - M;
    if (top < E) top = Math.max(E, Math.min(r.bottom + M, W.innerHeight - bh - E));
    var left = Math.max(E, Math.min(r.left + r.width / 2 - bw / 2, W.innerWidth - bw - E));
    b.style.top = top + 'px'; b.style.left = left + 'px';
  }
  function tipOn(e) { var t = e.target && e.target.closest ? e.target.closest('.kv-tip') : null; if (t) placeTip(t); }
  D.addEventListener('mouseover', tipOn, true);
  D.addEventListener('focusin', tipOn, true);
  W.__kviPlaceTip = placeTip;  // the browser check (scripts/audit/text_fit.py) places each box the same way
  // ---------------------------------------------------------------- shortcuts
  function press(sel) { var b = D.querySelector(sel); if (b) { b.click(); return true; } return false; }
  function focusSearch() {
    var i = searchBox();
    if (i) { toTop(); i.focus(); return; }
    W.__kviFocus = 1;  // the company list: focus its box once it is drawn (watch)
    press('.st-key-rail_home button') || press('.st-key-drawer_home button');
  }
  function help() { return D.getElementById('kvi-help'); }
  function hideHelp() { var h = help(); if (h) h.remove(); }
  function toggleHelp() {
    if (help()) { hideHelp(); return; }
    var h = D.createElement('div'); h.id = 'kvi-help'; h.setAttribute('role', 'dialog'); h.setAttribute('aria-label', '단축키');
    h.innerHTML = __HELP__;
    D.body.appendChild(h);
  }
  // KVI2 R3-9: J / K press the judgement list's hidden buttons - the server opens the next / previous row, closes the
  // others and draws a scroll marker in it (one function with 다음 미처리, app/wb/pages/judge.move)
  function moveJ(step) { press(step > 0 ? '.st-key-jnav_next button' : '.st-key-jnav_prev button'); }
  var TABS = ['tab_summary', 'tab_assume', 'tab_dcf', 'tab_rel', 'tab_premium', 'tab_fin', 'tab_events', 'history'];
  D.addEventListener('keydown', function (e) {
    var a = D.activeElement, tag = (a && a.tagName || '').toLowerCase();
    // KVI2 R3-9 (item 33): Enter in the company-list search opens a single hit - pressed after Streamlit has taken the text
    if (e.key === 'Enter' && a && a.closest && a.closest('.st-key-home_q')) {
      W.setTimeout(function () { press('.st-key-home_enter_go button'); }, 450); return;
    }
    var typing = tag === 'input' || tag === 'textarea' || tag === 'select' || (a && a.isContentEditable);
    if ((e.ctrlKey || e.metaKey) && (e.key === 'k' || e.key === 'K')) { e.preventDefault(); focusSearch(); return; }
    if (typing || e.ctrlKey || e.metaKey || e.altKey) return;
    if (e.key >= '1' && e.key <= '8') {
      var id = TABS[+e.key - 1];
      if (press('.st-key-rail_' + id + ' button') || press('.st-key-drawer_' + id + ' button')) e.preventDefault();
      return;
    }
    if (e.key === '?' || (e.key === '/' && e.shiftKey) || (e.code === 'Slash' && e.shiftKey)) {
      e.preventDefault(); if (!(press('.st-key-rail_keys button') || press('.st-key-drawer_keys button'))) toggleHelp(); return;
    }
    if (e.key === '/') { e.preventDefault(); focusSearch(); return; }
    if (e.key === 'Escape') { hideHelp(); collapse(); return; }
    if (e.key === 'j' || e.key === 'J') { e.preventDefault(); moveJ(1); return; }
    if (e.key === 'k' || e.key === 'K') { e.preventDefault(); moveJ(-1); return; }
  });
  // ---------------------------------------------------------------- close warning
  function guard(e) { if (+(S().dirty || 0) > 0) { e.preventDefault(); e.returnValue = ''; return ''; } }
  W.addEventListener('beforeunload', guard);
  try { if (W.top && W.top !== W) W.top.addEventListener('beforeunload', guard); } catch (err) { /* another origin */ }
  __SUGGEST__
  (function () { if (D.getElementById('kvi-sg-css')) return; var s = D.createElement('style'); s.id = 'kvi-sg-css'; s.textContent = __SGCSS__; D.head.appendChild(s); })();
  watch();
})();
"""


def _help_html() -> str:
    rows = "".join(f"<div class='r'><span>{ui.esc(d)}</span><kbd>{ui.esc(k)}</kbd></div>" for k, d in KEYS)
    return f"<div class='h'><b>단축키</b><button type='button' class='kvi-help-x' aria-label='닫기'>✕</button></div>{rows}"


def state(page: str, bar: bool, dirty: int, public: bool) -> None:
    """The hidden element the script reads (drawn on every run)."""
    st.markdown(
        f"<div id='kvi-state' style='display:none' data-page='{ui.esc(page)}' data-bar='{int(bar)}' "
        f"data-dirty='{int(dirty)}' data-public='{int(public)}'></div>",
        unsafe_allow_html=True,
    )


def inject() -> None:
    """Zero-height iframe that puts the script into the app document once per VERSION."""
    import json

    from app.wb import suggest

    js = (
        _JS.replace("__HELP__", json.dumps(_help_html(), ensure_ascii=False))
        .replace("__SUGGEST__", suggest.JS)
        .replace("__SGCSS__", json.dumps(suggest.css(), ensure_ascii=False))
    )
    v = json.dumps(VERSION)
    boot = (
        f"(function(){{var P=window.parent;if(P.__kvi==={v})return;P.__kvi={v};"
        f"var s=P.document.createElement('script');s.textContent={json.dumps(js)};P.document.head.appendChild(s);}})();"
    )
    html = "<script>" + boot.replace("</", "<\\/") + "</script>"
    with st.container(key="kviclient"):
        st.iframe(html, height=1)
        # KVI2 R3-10F (item 1): the address of the page this run draws (the script's syncUrl keeps the browser's in step);
        # a slot filled now and again at the end of the run (main.run), so a later change in the run is the one written
        slot = st.empty()
        st.session_state["_kvi_url_slot"] = (st.session_state.get("_run_no"), slot)
        url_mark()


def url_mark() -> None:
    """Write the run's address into #kvi-url (the slot made by inject in this run; nothing when the page has none)."""
    from urllib.parse import urlencode

    run_no, slot = st.session_state.get("_kvi_url_slot") or (None, None)
    if slot is None or run_no != st.session_state.get("_run_no"):
        return
    qs = urlencode({k: v for k, v in st.query_params.to_dict().items() if k in ("p", "m", "sid", "lang") and v})
    slot.markdown(f"<div id='kvi-url' style='display:none' data-qs='{ui.esc(qs)}'></div>", unsafe_allow_html=True)
