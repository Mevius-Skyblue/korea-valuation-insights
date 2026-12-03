"""Company search by Korean name, English name, alias or stock code + as-you-type suggestions (KVI2 R3-10 section 3).

One normalisation for the query and every name (Python here, the same rules in the browser script below):
    Korean  spaces, 「(주)」 · 「㈜」 · 「주식회사」 ignored
    English lower case; spaces, punctuation and hyphens dropped; the words Co. / Ltd. / Inc. / Corp. / Corporation /
            Company / Limited dropped; 「&」 -> 「and」
A company matches when the normalised query is part of one of its keys (Korean name, English name, aliases, stock code).

    norm(s)                 the normalised form
    keys(row, eng, alias)   the keys of one company
    entries(rows)           the list the browser script reads (one per company: code, Korean name, English name, keys)
    hit(row, q)             the company list filter (one row per company, partial match)
    find(q, rows, limit)    ranked matches: exact key first, then a key that starts with the query, then any part;
                            ties by Korean name (the browser script ranks the same way)
    exact(q, rows)          the companies with a key equal to the query (the landing opens a single one at once)
    data_html(rows, lang)   the hidden element the browser script reads (#kvi-sg)

Why the browser does the suggestions: a Streamlit widget only reports its value on Enter or when the box is left, so a
list under the box while typing needs a script in the page. The script only shows the list; picking a row writes the
stock code into the same search box and presses Enter there, so the company opens through the one open function of
R3-9 (shell.open_company via the list's single-hit Enter / the landing's exact match) - no second way to open.
English names come from DART's company overview (corp_name_eng) only, aliases from config/name_aliases.yaml with a
source each (app/data/company_names.json, made by scripts/company_names.py).
"""

from __future__ import annotations

import functools
import json
import re
import unicodedata
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
NAMES_FILE = ROOT / "app" / "data" / "company_names.json"
SUFFIX_RE = re.compile(r"\b(co|ltd|inc|corp|corporation|company|limited)\b", re.ASCII)
KEEP_RE = re.compile(r"[^0-9a-z가-힣]")
# display form of a DART English name: the legal tail at the end goes (「UNISEM CO.,LTD」 -> 「UNISEM」).
# KVI2 R6-0G (prompt section 1, replacing the R6-0F rule): only the 「Co., Ltd.」 bundle, 「Ltd.」, 「Limited」 and 「Inc.」 go -
# the bundle also when it sticks to the word before it (「CHEMTRONICSCo.,Ltd.」 -> 「CHEMTRONICS」); company-type words
# (CORP. / CORPORATION / Corp) stay (「HYUNDAI CORPORATION」, 「Kakao Corp.」); fewer than 3 characters left -> the DART name
# a stuck bundle needs its punctuation (「JVMCO.,LTD」) so a word ending in 「co」 is never cut; a lone 「Co.」 left at the
# end (「SAMHO DEVELOPMENT CO」) is the same legal word
LEGAL_TAIL = re.compile(
    r"[\s,.;]*(?:\bco[\s.,]*ltd\.?|\Bco[.,][\s.,]*ltd\.?|\bltd\.?|\blimited|\binc\.?|\bincorporated|\bco\.?)[\s.;,]*$", re.I
)
MIN_LEFT = 3
MIN_CHARS = 2
LIMIT = 8


def norm(s) -> str:
    s = unicodedata.normalize("NFKC", str(s or "")).lower()
    s = s.replace("&", " and ").replace("(주)", " ").replace("주식회사", " ")
    return KEEP_RE.sub("", SUFFIX_RE.sub(" ", s))


def display_en(name: str | None) -> str:
    """A DART English name without its legal tail, spaces tidied (the name itself is DART's; same rule for every company)."""
    raw = re.sub(r"\s+", " ", str(name or "")).strip()
    s = raw.rstrip(";, ")
    for _ in range(2):  # 「… Co., Ltd.」 then a left 「,」
        s = LEGAL_TAIL.sub("", s).strip(" ,;")
    s = s.rstrip(" ,;")
    return s if len(s) >= MIN_LEFT else raw.rstrip(";, ")


@functools.lru_cache(maxsize=1)
def _names() -> dict:
    """{code: {'en': DART English name, 'aliases': [..]}} from the public list data (missing file -> {})."""
    try:
        return json.loads(NAMES_FILE.read_text(encoding="utf-8")).get("companies", {})
    except (OSError, ValueError):
        return {}


def english(code: str) -> str:
    """The English name an English screen shows: the first R3-10 alias when the company has one (「UNISEM」 - the name the
    landing button uses, KVI2 R6-0G rule 3), else the DART English name in display form ('' when DART has none)."""
    al = aliases(code)
    return next((a for a in al if not re.search(r"[가-힣]", a)), "") or dart_en(code)


def dart_en(code: str) -> str:
    """The DART English name in display form (the card's small line and tooltips keep it next to an alias)."""
    return display_en(_names().get(str(code), {}).get("en"))


def joined_form(alias: str, dart: str) -> bool:
    """KVI2 R6-S (item 5): True when the DART name is only the alias written together (「BIONEERCORPORATION」 for 「BIONEER」,
    「HYUNDAIMARINE&FIREINSURANCE」 for 「HYUNDAI MARINE & FIRE INSURANCE」) - the menu card then skips that second line."""
    a, d = (re.sub(r"[^A-Za-z]", "", x or "").upper() for x in (alias, dart))
    return bool(a) and d.startswith(a) and " " not in str(dart or "").strip()


def aliases(code: str) -> list[str]:
    return list(_names().get(str(code), {}).get("aliases") or [])


def keys(row: dict) -> list[str]:
    code = str(row.get("code") or "")
    raw = [row.get("name"), _names().get(code, {}).get("en"), *aliases(code), code]
    out: list[str] = []
    for k in raw:
        n = norm(k)
        if n and n not in out:
            out.append(n)
    return out


def _rank(q: str, ks: list[str]) -> int:
    best = 9
    for k in ks:
        r = 0 if k == q else 1 if k.startswith(q) else 2 if q in k else 9
        best = min(best, r)
    return best


def hit(row: dict, q: str) -> bool:
    n = norm(q)
    return not n or _rank(n, keys(row)) < 9


def find(q: str, rows: list[dict], limit: int | None = LIMIT) -> list[dict]:
    n = norm(q)
    if len(n) < 1:
        return []
    seen, out = set(), []
    for r in rows:
        code = str(r.get("code"))
        if code in seen:
            continue
        rk = _rank(n, keys(r))
        if rk < 9:
            seen.add(code)
            out.append((rk, str(r.get("name") or ""), r))
    out.sort(key=lambda x: (x[0], x[1]))
    res = [r for _, _, r in out]
    return res[:limit] if limit else res


def exact(q: str, rows: list[dict]) -> list[dict]:
    n = norm(q)
    if not n:
        return []
    seen, out = set(), []
    for r in rows:
        code = str(r.get("code"))
        if code not in seen and n in keys(r):
            seen.add(code)
            out.append(r)
    return out


def entries(rows: list[dict]) -> list[dict]:
    seen, out = set(), []
    for r in rows:
        code = str(r.get("code"))
        if code in seen:
            continue
        seen.add(code)
        out.append({"c": code, "k": str(r.get("name") or ""), "e": english(code), "n": keys(r)})
    return out


def data_html(rows: list[dict], lang: str, empty: str) -> str:
    """The hidden element of the suggestion list (drawn on the landing and the company list)."""
    import hashlib
    import html

    data = json.dumps(entries(rows), ensure_ascii=False, separators=(",", ":"))
    sig = hashlib.sha1((lang + data).encode("utf-8")).hexdigest()[:12]
    return (
        f"<div id='kvi-sg' style='display:none' data-lang='{lang}' data-sig='{sig}' "
        f"data-empty='{html.escape(empty, quote=True)}' data-list='{html.escape(data, quote=True)}'></div>"
    )


# The browser part (put into the app document by app/wb/client.py with the rest of the page script). The same rules as
# norm / _rank / find above; tests/test_r3_10.py runs both on the same queries in a browser.
JS = r"""
  // ---------------------------------------------------------------- company suggestions (KVI2 R3-10 section 3)
  var SG = { box: null, inp: null, items: [], act: -1, list: [], sig: '', lang: 'ko', empty: '', picking: false };
  var SG_SEL = '.st-key-home_q input, .st-key-lp_q input';
  function sgData() {
    var e = D.getElementById('kvi-sg'); if (!e) return [];
    if (e.dataset.sig !== SG.sig) {
      try { SG.list = JSON.parse(e.dataset.list || '[]'); } catch (x) { SG.list = []; }
      SG.sig = e.dataset.sig; SG.lang = e.dataset.lang || 'ko'; SG.empty = e.dataset.empty || '';
    }
    return SG.list;
  }
  function sgNorm(s) {
    s = String(s || '').normalize('NFKC').toLowerCase().replace(/&/g, ' and ').replace(/\(주\)/g, ' ').replace(/주식회사/g, ' ');
    return s.replace(/\b(co|ltd|inc|corp|corporation|company|limited)\b/g, ' ').replace(/[^0-9a-z가-힣]/g, '');
  }
  function sgFind(q) {
    var n = sgNorm(q), out = [];
    if (n.length < __MIN__) return out;
    sgData().forEach(function (it) {
      var best = 9;
      it.n.forEach(function (k) { var r = k === n ? 0 : (k.indexOf(n) === 0 ? 1 : (k.indexOf(n) > 0 ? 2 : 9)); if (r < best) best = r; });
      if (best < 9) out.push([best, it]);
    });
    out.sort(function (a, b) { return a[0] - b[0] || (a[1].k < b[1].k ? -1 : (a[1].k > b[1].k ? 1 : 0)); });
    return out.slice(0, __LIMIT__).map(function (x) { return x[1]; });
  }
  W.__kviSgFind = function (q) { return sgFind(q).map(function (it) { return it.c; }); };  // tests compare with suggest.find
  function sgEsc(s) { return String(s).replace(/[&<>"']/g, function (c) { return { '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]; }); }
  function sgClose() {
    if (SG.box) { SG.box.remove(); SG.box = null; }
    if (SG.inp) { SG.inp.setAttribute('aria-expanded', 'false'); SG.inp.removeAttribute('aria-activedescendant'); }
    SG.items = []; SG.act = -1;
  }
  function sgPlace() {
    if (!SG.box || !SG.inp) return;
    // KVI2 R3-10F (item 16): under the box the visitor sees - the landing's search frame (input + button) - same start line
    var fr = SG.inp.closest('.st-key-lp_sbox') || SG.inp.closest('[data-baseweb="input"]') || SG.inp;
    var r = fr.getBoundingClientRect();
    var w = Math.min(Math.max(r.width, 280), W.innerWidth - 8), left = Math.max(4, Math.min(r.left, W.innerWidth - w - 4));
    SG.box.style.left = left + 'px'; SG.box.style.top = (r.bottom + 4) + 'px'; SG.box.style.width = w + 'px';
  }
  function sgRender(inp) {
    if (SG.picking) return;
    SG.inp = inp;
    var q = inp.value || '', n = sgNorm(q);
    if (n.length < __MIN__) { sgClose(); return; }
    SG.items = sgFind(q); SG.act = -1;
    if (!SG.box) {
      SG.box = D.createElement('div'); SG.box.id = 'kvi-sg-box'; SG.box.setAttribute('role', 'listbox');
      D.body.appendChild(SG.box);
    }
    var en = SG.lang === 'en';
    SG.box.innerHTML = SG.items.length ? SG.items.map(function (it, i) {
      var main = en && it.e ? it.e : it.k, sub = en && it.e ? it.k : '';
      return "<div role='option' class='sg-i' id='kvi-sg-" + i + "' data-i='" + i + "' aria-selected='false'><b>" + sgEsc(main) + "</b>" +
        (sub ? "<span class='sg-s'>" + sgEsc(sub) + "</span>" : '') + "<span class='sg-c'>" + sgEsc(it.c) + "</span></div>";
    }).join('') : "<div class='sg-none'>" + sgEsc(SG.empty.replace('{q}', q.trim())) + "</div>";
    inp.setAttribute('role', 'combobox'); inp.setAttribute('aria-autocomplete', 'list');
    inp.setAttribute('aria-controls', 'kvi-sg-box'); inp.setAttribute('aria-expanded', 'true');
    sgPlace();
  }
  function sgMark() {
    if (!SG.box) return;
    SG.box.querySelectorAll('.sg-i').forEach(function (e, i) { var on = i === SG.act; e.classList.toggle('on', on); e.setAttribute('aria-selected', on ? 'true' : 'false'); if (on) e.scrollIntoView({ block: 'nearest' }); });
    if (SG.inp) { if (SG.act >= 0) SG.inp.setAttribute('aria-activedescendant', 'kvi-sg-' + SG.act); else SG.inp.removeAttribute('aria-activedescendant'); }
  }
  function sgPick(it) {
    var i = SG.inp; sgClose(); if (!i || !it) return;
    SG.picking = true;
    var set = Object.getOwnPropertyDescriptor(W.HTMLInputElement.prototype, 'value').set;
    set.call(i, it.c); i.dispatchEvent(new W.Event('input', { bubbles: true }));
    W.setTimeout(function () {
      i.dispatchEvent(new W.KeyboardEvent('keydown', { key: 'Enter', code: 'Enter', keyCode: 13, which: 13, bubbles: true, cancelable: true }));
      SG.picking = false;
    }, 60);
  }
  function sgTarget(e) { return e && e.matches && e.matches(SG_SEL) ? e : null; }
  D.addEventListener('input', function (e) { var i = sgTarget(e.target); if (i) sgRender(i); }, true);
  D.addEventListener('focusin', function (e) { var i = sgTarget(e.target); if (i) { i.spellcheck = false; i.setAttribute('autocomplete', 'off'); if ((i.value || '').length) sgRender(i); } }, true);
  D.addEventListener('focusout', function (e) { if (sgTarget(e.target)) W.setTimeout(function () { if (!sgTarget(D.activeElement)) sgClose(); }, 150); }, true);
  D.addEventListener('mousedown', function (e) {
    var o = e.target.closest ? e.target.closest('#kvi-sg-box .sg-i') : null;
    if (o) { e.preventDefault(); sgPick(SG.items[+o.dataset.i]); }
  }, true);
  D.addEventListener('keydown', function (e) {
    var i = sgTarget(D.activeElement); if (!i || !SG.box || SG.picking) return;
    var n = SG.items.length;
    if (e.key === 'ArrowDown' && n) { e.preventDefault(); e.stopPropagation(); SG.act = (SG.act + 1) % n; sgMark(); return; }
    if (e.key === 'ArrowUp' && n) { e.preventDefault(); e.stopPropagation(); SG.act = SG.act <= 0 ? n - 1 : SG.act - 1; sgMark(); return; }
    if (e.key === 'Escape') { e.stopPropagation(); sgClose(); return; }
    if (e.key === 'Tab') { sgClose(); return; }
    if (e.key === 'Enter' && SG.act >= 0) { e.preventDefault(); e.stopPropagation(); sgPick(SG.items[SG.act]); return; }
    if (e.key === 'Enter') sgClose();
  }, true);
  W.addEventListener('resize', sgPlace);
  W.addEventListener('scroll', sgPlace, true);
""".replace("__MIN__", str(MIN_CHARS)).replace("__LIMIT__", str(LIMIT))


def css() -> str:
    """The list box (light card under the search box, 13 px rows, the accent on the active row)."""
    from app.wb import tokens as K

    v = K.V4
    return f"""
#kvi-sg-box {{ position: fixed; z-index: 1000110; background: {v["card"]}; border: 1px solid {v["card_line"]}; border-radius: 8px;
  box-shadow: {K.SHADOW["overlay"]}; padding: 4px; max-height: 320px; overflow-y: auto; font-family: inherit; }}
#kvi-sg-box .sg-i {{ display: flex; align-items: baseline; gap: 8px; padding: 7px 10px; border-radius: 6px; cursor: pointer;
  font-size: 13px; color: {v["text"]}; white-space: nowrap; }}
#kvi-sg-box .sg-i b {{ font-weight: 700; overflow: hidden; text-overflow: ellipsis; min-width: 0; }}
#kvi-sg-box .sg-i .sg-s {{ color: {v["text_2"]}; font-size: 12px; overflow: hidden; text-overflow: ellipsis; min-width: 0; }}
#kvi-sg-box .sg-i .sg-c {{ margin-left: auto; color: {v["text_2"]}; font-size: 12px; font-variant-numeric: tabular-nums; flex-shrink: 0; }}
#kvi-sg-box .sg-i:hover, #kvi-sg-box .sg-i.on {{ background: {v["accent_bg"]}; }}
#kvi-sg-box .sg-none {{ padding: 8px 10px; font-size: 12px; color: {v["text_2"]}; white-space: normal; }}
"""
