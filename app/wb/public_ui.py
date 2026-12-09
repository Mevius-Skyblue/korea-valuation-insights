"""Public deployment pieces of the screen (P7-C3, config/p7c3.yaml public_app).

begin()            this browser session's workspace (random folder under <temp>/kvi/ws, created once per browser session),
                   removal of workspaces unused for 6 hours, the session hook used by src/workbench/session
diag_requested() / diag()   hidden diagnostics: only with ?diag=<token of the bundle>; numbers only (memory, workspaces, jobs)
moved(page, title) the P6 address (/rates, /accuracy) -> notice and link to the work screen's reference page
calculator()       the P6 simple DCF calculator page with a link back
session_files(c)   session file download / upload (select page)
banner()           the notice on the first screen
"""

from __future__ import annotations

import json
import os
import secrets
import shutil
import tempfile
import time
from pathlib import Path

import streamlit as st

from src.workbench import session as S

WS_ROOT = Path(os.environ.get("KVI_WS_ROOT") or Path(tempfile.gettempdir()) / "kvi" / "ws")
DIAG_LOG = WS_ROOT.parent / "_diag" / "jobs.jsonl"
KEEP_HOURS = 6.0


def _hook():
    from streamlit.runtime.scriptrunner import get_script_run_ctx

    # not a screen thread (worker threads use their own context); KVI2 R1-3: asked without the context warning
    if get_script_run_ctx(suppress_warning=True) is None:
        return None
    return st.session_state.get("kvi_ws_path")


def cleanup(hours: float = KEEP_HOURS) -> int:
    """Remove workspaces whose last use is older than `hours` (a marker file is touched on every screen run)."""
    if not WS_ROOT.exists():
        return 0
    n, cut = 0, time.time() - hours * 3600
    for d in WS_ROOT.iterdir():
        try:
            last = (d / ".last").stat().st_mtime if (d / ".last").exists() else d.stat().st_mtime
            if d.is_dir() and last < cut:
                shutil.rmtree(d, ignore_errors=True)
                n += 1
        except OSError:
            continue
    return n


def begin() -> Path:
    S.WORKSPACE_HOOK = _hook
    if "kvi_ws_path" not in st.session_state:
        cleanup()
        from app.wb import model as M

        if len(M._CACHE) > 3000:  # a long-running server: small result caches, never unbounded
            M._CACHE.clear()
        d = WS_ROOT / secrets.token_hex(16)
        d.mkdir(parents=True, exist_ok=True)
        st.session_state["kvi_ws_path"] = str(d)
    d = Path(st.session_state["kvi_ws_path"])
    d.mkdir(parents=True, exist_ok=True)
    (d / ".last").touch()
    S.set_workspace(d)
    return d


# ---------------------------------------------------------------- hidden diagnostics (numbers only)


def diag_requested() -> bool:
    from src.workbench.public_deploy import bundle_info

    tok = bundle_info().get("diag_page")
    return bool(tok) and st.query_params.get("diag") == tok


def rss() -> dict:
    """Current / peak resident memory of this process (MB). Linux: /proc/self/status; else psutil when present."""
    out = {"rss_mb": None, "peak_mb": None}
    try:
        txt = Path("/proc/self/status").read_text()
        for ln in txt.splitlines():
            if ln.startswith("VmRSS:"):
                out["rss_mb"] = int(ln.split()[1]) / 1024
            elif ln.startswith("VmHWM:"):
                out["peak_mb"] = int(ln.split()[1]) / 1024
        return out
    except OSError:
        pass
    if os.name == "nt":  # this PC (Windows): working set via the process API
        try:
            import ctypes
            from ctypes import wintypes

            class PMC(ctypes.Structure):
                _fields_ = [
                    ("cb", wintypes.DWORD),
                    ("PageFaultCount", wintypes.DWORD),
                    ("PeakWorkingSetSize", ctypes.c_size_t),
                    ("WorkingSetSize", ctypes.c_size_t),
                    ("QuotaPeakPagedPoolUsage", ctypes.c_size_t),
                    ("QuotaPagedPoolUsage", ctypes.c_size_t),
                    ("QuotaPeakNonPagedPoolUsage", ctypes.c_size_t),
                    ("QuotaNonPagedPoolUsage", ctypes.c_size_t),
                    ("PagefileUsage", ctypes.c_size_t),
                    ("PeakPagefileUsage", ctypes.c_size_t),
                ]

            pmc = PMC()
            pmc.cb = ctypes.sizeof(PMC)
            k32, psapi = ctypes.windll.kernel32, ctypes.windll.psapi
            k32.GetCurrentProcess.restype = wintypes.HANDLE  # 64-bit handles
            psapi.GetProcessMemoryInfo.argtypes = [wintypes.HANDLE, ctypes.c_void_p, wintypes.DWORD]
            if psapi.GetProcessMemoryInfo(k32.GetCurrentProcess(), ctypes.byref(pmc), pmc.cb):
                out["rss_mb"] = pmc.WorkingSetSize / 2**20
                out["peak_mb"] = pmc.PeakWorkingSetSize / 2**20
        except Exception:  # noqa: BLE001
            pass
    return out


def job_log(rec: dict) -> None:
    """Called by a confirmation job at its end (src/workbench/job.py): peak memory and seconds, numbers only."""
    try:
        DIAG_LOG.parent.mkdir(parents=True, exist_ok=True)
        with DIAG_LOG.open("a", encoding="utf-8") as f:
            f.write(json.dumps(rec) + "\n")
    except OSError:
        pass


def container() -> dict:
    """Memory of the whole container (cgroup v2 memory.current / memory.peak, else v1), MB - the app and every job
    together, which is what the server limit applies to. None where it cannot be read (this PC)."""
    out = {"container_mb": None, "container_peak_mb": None, "container_anon_mb": None, "container_file_mb": None}
    for cur, peak in (
        ("/sys/fs/cgroup/memory.current", "/sys/fs/cgroup/memory.peak"),
        ("/sys/fs/cgroup/memory/memory.usage_in_bytes", "/sys/fs/cgroup/memory/memory.max_usage_in_bytes"),
    ):
        try:
            out["container_mb"] = int(Path(cur).read_text().split()[0]) / 2**20
            try:  # cgroup v2 memory.stat: anonymous (process) memory vs page cache (reclaimable file data)
                stat = dict(
                    ln.split() for ln in (Path(cur).parent / "memory.stat").read_text().splitlines() if ln.count(" ") == 1
                )
                out["container_anon_mb"] = int(stat["anon"]) / 2**20
                out["container_file_mb"] = int(stat["file"]) / 2**20
            except (OSError, KeyError, ValueError):
                pass
            try:
                out["container_peak_mb"] = int(Path(peak).read_text().split()[0]) / 2**20
            except (OSError, ValueError):
                pass
            return out
        except (OSError, ValueError):
            continue
    return out


APP_STARTED = time.strftime("%Y-%m-%dT%H:%M:%S")  # when this app process imported the module (P7-X2a diag)


def processes() -> list[dict]:
    """Live confirmation processes of this container (Linux /proc): kind (job / warm / standby), current and peak RSS (MB).
    Numbers only. Empty where /proc is not available (this PC)."""
    out = []
    for d in Path("/proc").glob("[0-9]*") if Path("/proc").exists() else []:
        try:
            cmd = (d / "cmdline").read_bytes().replace(b"\x00", b" ").decode("utf-8", "replace")
            if "src.workbench.job" not in cmd:
                continue
            kind = "warm" if "--warm" in cmd else ("standby" if "--standby" in cmd else "job")
            st_ = {
                k: int(v.split()[0]) / 1024
                for k, v in (ln.split(":", 1) for ln in (d / "status").read_text().splitlines())
                if k in ("VmRSS", "VmHWM")
            }
            out.append({"kind": kind, "rss_mb": round(st_.get("VmRSS", 0), 1), "peak_mb": round(st_.get("VmHWM", 0), 1)})
        except (OSError, ValueError):
            continue
    return out


def diag() -> None:
    m = rss()
    ws = [d for d in WS_ROOT.iterdir() if d.is_dir()] if WS_ROOT.exists() else []
    jobs = []
    if DIAG_LOG.exists():
        for ln in DIAG_LOG.read_text(encoding="utf-8").splitlines()[-50:]:
            try:
                jobs.append(json.loads(ln))
            except json.JSONDecodeError:
                continue
    rows = {
        "app_pid": os.getpid(),
        "app_started": APP_STARTED,  # P7-X2a: a restart of the app process changes this (restart count under load)
        "app_rss_mb": m["rss_mb"],
        "app_peak_mb": m["peak_mb"],
        "workspaces": len(ws),
        "job_count": len(jobs),
        "job_peak_mb_max": max((j.get("peak_mb") or 0 for j in jobs), default=None),
        "job_peak_mb_last": jobs[-1].get("peak_mb") if jobs else None,
        "job_seconds_last": jobs[-1].get("seconds") if jobs else None,
        "processes": processes(),
        "cpu_count": os.cpu_count(),
        "time": time.strftime("%Y-%m-%dT%H:%M:%S"),
        **container(),
    }
    st.code(json.dumps({"diag": rows, "jobs": jobs[-10:]}, ensure_ascii=False, indent=1), language="json")


# ---------------------------------------------------------------- moved pages, calculator, banner


def moved(page: str, title: str) -> None:
    st.markdown(f"### '{title}' 화면을 옮겼습니다")
    st.markdown(
        f"이 화면은 이제 워크벤치의 참고 페이지에 있습니다: [{title} 열기](/?p={page}&m=public). "
        "회사 평가는 [워크벤치 첫 화면](/?m=public)에서 시작합니다."
    )
    st.caption("가정 하의 추정 1주당 가치(예시)이며 투자 권유가 아닙니다. 출처: DART 전자공시·한국은행 ECOS·사용자 입력 시세.")


def calculator(mode: str | None = None) -> None:
    """The simple DCF calculator (P6 page 3; the old view app/views/calculator.py was deleted in R3-5 0-4) in the v4 look (KVI2 R3-4 config/r3_4.yaml item 1):
    page head + cards, the same inputs (same labels, the data editor key 'path') and the same engine call
    (app.lib.calc.calculate; st.session_state calc_inputs / calc_result as before).

    mode = the screen mode when main.py draws it at ?p=calc (inside the page container 'wpage', with the left menu: the
    old link 「← 워크벤치로」 is the menu's 회사 item there). mode None = the /calculator address of app/Home.py (no menu, no
    page container): the CSS and the container are made here and the old link stays (the only way back on that page)."""
    if mode is None:
        from app.wb import kit, main
        from app.wb import workhead as W

        st.markdown(f"<style>{kit.css()}{W.css()}{main.tab_css()}{_calc_css()}</style>", unsafe_allow_html=True)
        with st.container(key="wpage"):
            _calc_body(back="public")
        return
    st.markdown(f"<style>{_calc_css()}</style>", unsafe_allow_html=True)
    _calc_body()


def company_inputs(o, s, mode: str) -> dict:
    """KVI2 R3-9 (item 46): calculator inputs from the open company's current version - the discount-rate parts, g, the
    LTM revenue as the base revenue, EV − 주식가치 as 순차입금 (net debt, non-operating assets and minority interest
    together) and the common shares. The forecast path (growth / margin) stays the person's: the calculator's simple path
    is not the engine's. Values only - the session is not changed. Amounts in 억원 as the calculator."""
    from app.wb import model as M
    from src.valuation.assumptions import rf_code
    from src.valuation.company_dcf import ltm

    r = M.result(o, s, mode)
    c = o.ctx.c
    tenor = int(M.current_value(o, s, "rf_tenor") or 5)
    codes = (c.led.get("risk_free") or {}).get("tenor_codes") or {}
    rf = c.rates.get(codes.get(tenor) or codes.get(str(tenor)) or rf_code(c.led))
    out = {
        "rf": rf,
        "mrp": M.current_value(o, s, "mrp"),
        "beta_u": r.get("beta_u"),
        "srp": r.get("srp"),
        "de": r.get("de"),
        "kd": r.get("kd"),
        "tax": (c.cfg.get("beta") or {}).get("tax"),
        "g": M.current_value(o, s, "g_terminal"),
        "revenue0": ltm(c, "revenue"),
        "first_year": int(str(o.cfg["meta"]["as_of"])[:4]) + 1,
        "net_debt": (r["ev"] - r["equity"]) if r.get("ev") is not None and r.get("equity") is not None else None,
        "shares": float(c.market.get("common_out") or c.market.get("shares_out") or 0) or None,
    }
    return {k: v for k, v in out.items() if v is not None}


def _fill_button() -> None:
    """「지금 회사 값으로 채우기」 when a session is open (its sid in the address): fills the boxes, calculates nothing else."""
    from app.wb import model as M
    from app.wb import nav
    from app.wb.i18n import t

    c = nav.state(M.public_deploy())
    if not c.sid:
        return
    try:
        s = M.load(c.sid)
    except FileNotFoundError:
        return

    def go():
        from app.wb.nav import _opened

        o = _opened(c.sid, M.open_key(s), M.no_db(), str(M.S.workspace() or ""))
        s2 = s
        if c.mode == "public" and not s.get("public_inputs"):  # never opened yet: the example prices, as opening does
            s2 = {**s, "public_inputs": M.example_inputs(o)}  # a copy - the session file is not written
        try:
            _fill(company_inputs(o, s2, c.mode))
        except M.NeedInput:
            st.session_state["calc_fill_err"] = t("pdf.need_input")

    st.button(f"{t('calc.fill')} · {s['name']}", key="calc_fill", on_click=go, help=t("calc.fill_tip"))
    err = st.session_state.pop("calc_fill_err", None)
    if err:
        st.info(err)


CALC_KEYS = {  # calculator input key -> (session state key, x100 for %)
    "revenue0": ("calc_rev0", False), "first_year": ("calc_first", False), "rf": ("calc_rf", True), "mrp": ("calc_mrp", True),
    "beta_u": ("calc_bu", False), "srp": ("calc_srp", True), "de": ("calc_de", False), "kd": ("calc_kd", True),
    "tax": ("calc_tax", True), "g": ("calc_g", True), "net_debt": ("calc_nd", False), "shares": ("calc_sh", False),
}  # fmt: skip


def _fill(vals: dict) -> None:
    for k, v in vals.items():
        sk, pct = CALC_KEYS[k]
        st.session_state[sk] = int(v) if k == "first_year" else float(v) * (100 if pct else 1)
    st.session_state["calc_filled"] = True


def _calc_body(back: str | None = None) -> None:
    import pandas as pd

    from app.lib.calc import DEFAULTS, calculate
    from app.lib.common import DART, load, meta, pct
    from app.wb import components as ui
    from app.wb import kit
    from app.wb import workhead as W
    from app.wb.i18n import lang, t

    W.page_head(t("calc.title"), t("calc.sub"))
    if back:
        st.markdown(t("calc.back", m=back))
    _fill_button()
    D = DEFAULTS
    # KVI2 R3-9: defaults in the session state, not value= (「지금 회사 값으로 채우기」 writes the same keys before the
    # boxes are drawn; with value= Streamlit would warn that a box had two starting values)
    st.session_state.setdefault("calc_rev0", D["revenue0"])
    st.session_state.setdefault("calc_first", D["first_year"])
    st.session_state.setdefault("calc_dna", D["dna_pct"] * 100)
    st.session_state.setdefault("calc_capex", D["capex_pct"] * 100)
    st.session_state.setdefault("calc_nwc", D["nwc_pct"] * 100)
    st.session_state.setdefault("calc_rf", D["rf"] * 100)
    st.session_state.setdefault("calc_mrp", D["mrp"] * 100)
    st.session_state.setdefault("calc_bu", D["beta_u"])
    st.session_state.setdefault("calc_srp", D["srp"] * 100)
    st.session_state.setdefault("calc_de", D["de"])
    st.session_state.setdefault("calc_kd", D["kd"] * 100)
    st.session_state.setdefault("calc_tax", D["tax"] * 100)
    st.session_state.setdefault("calc_g", D["g"] * 100)
    st.session_state.setdefault("calc_exm", D["exit_multiple"])
    st.session_state.setdefault("calc_mid", D["mid_year"])
    st.session_state.setdefault("calc_nd", D["net_debt"])
    st.session_state.setdefault("calc_sh", D["shares"])
    cg, cm = t("calc.col.growth"), t("calc.col.margin")
    with st.container(key="calcrow"):
        left, right = st.columns([3, 2], gap="medium")
    with left:
        with ui.card("calc_path", kit.esc(t("calc.path"))):
            c = st.columns([1.3, 1, 1])
            rev0 = c[0].number_input(t("calc.in.rev0"), min_value=0.0, step=100.0, key="calc_rev0", format="%.0f")
            first = c[1].number_input(
                t("calc.in.first"), min_value=2000, max_value=2100, step=1, key="calc_first"
            )
            # KVI2 R3-10 (1-B 15, 1-C 33 · 83): a year on every row and the number of years as an input - the editor's
            # empty extra row showed 「None」 and no year said which row was which
            ny = int(c[2].number_input(t("calc.in.years"), min_value=2, max_value=10, step=1, value=len(D["growth"]), key="calc_ny"))
            gs = (list(D["growth"]) + [D["growth"][-1]] * 10)[:ny]
            ms = (list(D["margin"]) + [D["margin"][-1]] * 10)[:ny]
            path = pd.DataFrame({cg: [g * 100 for g in gs], cm: [m * 100 for m in ms]}, index=[str(int(first) + i) for i in range(ny)])
            path.index.name = t("calc.fcff.year")
            # the old key 'path' in Korean; the English column names get their own editor state (a new state per row count)
            path = st.data_editor(path, num_rows="fixed", width="stretch",
                                  key=("path" if lang() == "ko" else f"path_{lang()}") + ("" if ny == len(D["growth"]) else f"_{ny}"))
            path = path.dropna()
            c = st.columns(3)
            dna = c[0].number_input(t("calc.in.dna"), step=0.5, key="calc_dna")
            capex = c[1].number_input(t("calc.in.capex"), step=0.5, key="calc_capex")
            nwc = c[2].number_input(t("calc.in.nwc"), step=1.0, key="calc_nwc")
        with ui.card("calc_disc", kit.esc(t("calc.disc"))):
            c = st.columns(4)
            rf = c[0].number_input(t("calc.in.rf"), step=0.1, key="calc_rf")
            mrp = c[1].number_input(t("calc.in.mrp"), step=0.5, key="calc_mrp")
            bu = c[2].number_input(t("calc.in.bu"), step=0.05, key="calc_bu")
            srp = c[3].number_input(t("calc.in.srp"), step=0.5, key="calc_srp")
            c = st.columns(4)
            de = c[0].number_input(t("calc.in.de"), min_value=0.0, step=0.05, key="calc_de")
            kd = c[1].number_input(t("calc.in.kd"), step=0.25, key="calc_kd")
            tax = c[2].number_input(t("calc.in.tax"), step=1.0, key="calc_tax")
            g = c[3].number_input(t("calc.in.g"), step=0.25, key="calc_g")
            c = st.columns(4)
            exm = c[0].number_input(t("calc.in.exm"), min_value=0.0, step=0.5, key="calc_exm")
            mid = c[1].checkbox(t("calc.in.mid"), key="calc_mid", help=t("calc.in.mid_tip"))  # R3-10: one line + tooltip
            nd = c[2].number_input(t("calc.in.nd"), step=10.0, key="calc_nd")
            sh = c[3].number_input(
                t("calc.in.sh"), min_value=0.0, step=1000.0, key="calc_sh", help=t("calc.sh_note"), format="%.0f"
            )
            if not sh:  # KVI2 R3-9 (item 46): the default 0 gives 「—」 per share - say why beside the box
                st.markdown(f"<p class='wb-kpi-note'>{kit.esc(t('calc.sh_note'))}</p>", unsafe_allow_html=True)

    inp = {
        **D,
        "revenue0": rev0,
        "first_year": int(first),
        "growth": [v / 100 for v in path[cg]],
        "margin": [v / 100 for v in path[cm]],
        "dna_pct": dna / 100,
        "capex_pct": capex / 100,
        "nwc_pct": nwc / 100,
        "rf": rf / 100,
        "mrp": mrp / 100,
        "beta_u": bu,
        "srp": srp / 100,
        "de": de,
        "kd": kd / 100,
        "tax": tax / 100,
        "g": g / 100,
        "exit_multiple": exm,
        "mid_year": mid,
        "net_debt": nd,
        "shares": sh,
    }
    st.session_state["calc_inputs"] = inp
    r = None
    with right:
        with ui.card("calc_res", kit.esc(t("calc.res")) + kit.tip(t("calc.about"))):
            try:
                if len(inp["growth"]) < 2:
                    raise ValueError(t("calc.err.years"))
                r = calculate(inp)
            except ValueError as e:  # e.g. WACC <= g
                from app.wb import text as tx

                st.error(t("calc.err", e=tx.engine_msg(str(e))))
                r = None
            st.session_state["calc_result"] = r
            if r:
                cells = [
                    (t("calc.r.wacc"), pct(r["wacc"], 2)),
                    (t("calc.r.ke", b=f"{r['beta_l']:.3f}"), pct(r["ke"], 2)),
                    (t("calc.r.ev"), f"{r['ev']:,.1f}"),
                    (t("calc.r.tv"), pct(r["tv_share"])),
                    (
                        t("calc.r.mult"),
                        "—" if r["implied_multiple"] is None else t("calc.v.mult", x=f"{r['implied_multiple']:.2f}"),
                    ),
                    (t("calc.r.exit"), "—" if r["ev_exit"] is None else f"{r['ev_exit']:,.1f} / {pct(r['implied_g'], 2)}"),
                    (t("calc.r.eq"), f"{r['equity']:,.1f}"),
                    (t("calc.r.ps"), "—" if r["per_share"] is None else f"{r['per_share']:,.0f}"),
                ]
                st.markdown(
                    '<div class="kv-cres kv-root">'
                    + "".join(
                        f'<div><span class="k">{kit.esc(k)}</span><span class="v">{kit.esc(v)}</span></div>' for k, v in cells
                    )
                    + "</div>",
                    unsafe_allow_html=True,
                )
        with ui.card("calc_cagr", kit.esc(t("calc.cagr")) + kit.tip(t("calc.cagr.note"))):
            cb = load("cagr_bands.csv")
            if r and r["cagr5"] is not None:
                x = r["cagr5"]
                band = 1 + sum(x >= cb.cagr_lo.iloc[k] for k in (1, 2, 3))
                row = cb[cb.band == band].iloc[0]
                from app.wb.pages import assume_tab as AT

                lab = AT.band_label(row.label)  # 「1구간(1사분위 이하)」 / 'Band 1' (KVI2 R3-10)
                # KVI2 R3-10 (1-B 36): the card's text in the other cards' size (it was the old 15 px paragraph)
                st.markdown(
                    "<div class='kv-cagr kv-root'><p>"
                    + kit.esc(t("calc.cagr.line", x=pct(x), band=lab)).replace("**", "")
                    + "</p><p>"
                    + kit.esc(t("calc.cagr.ach") + " · ".join(t("calc.cagr.h", h=h, v=pct(row[f"h{h}_median"]), n=row[f"h{h}_n"]) for h in (1, 2, 3)))
                    + "</p></div>",
                    unsafe_allow_html=True,
                )

    if r:
        with ui.card("calc_sens", kit.esc(t("calc.sens"))):
            gr = pd.DataFrame(
                [[r["grid"][(dw, gg)] for gg in inp["g_values"]] for dw in inp["wacc_steps"]],
                index=[pct(r["wacc"] + dw, 2) for dw in inp["wacc_steps"]],
                columns=[pct(gg, 1) for gg in inp["g_values"]],
            )
            gr.index.name = "WACC \\ g"
            # KVI2 R3-10 (1-B 10): the base cell (current WACC and g) marked as on the DCF tab's grids
            from app.wb import tokens as K

            bi = next((i for i, dw in enumerate(inp["wacc_steps"]) if abs(dw) < 1e-12), None)
            bj = next((j for j, gg in enumerate(inp["g_values"]) if abs(gg - inp["g"]) < 1e-9), None)

            def _base(df):
                out = pd.DataFrame("", index=df.index, columns=df.columns)
                if bi is not None and bj is not None:
                    out.iat[bi, bj] = f"background-color: {K.V4['accent_bg']}; color: {K.V4['accent_bg_text']}; font-weight: 700"
                return out

            st.dataframe(
                gr.style.format("{:,.1f}", na_rep="WACC ≤ g").apply(_base, axis=None),
                width="stretch",
                # KVI2 R3-10F (item 17): the heads (0.0% · 0.5% …) on the same right edge as the numbers (1-C 65)
                column_config={c: st.column_config.Column(alignment="right") for c in gr.columns},
            )
        with ui.card("calc_fcff", kit.esc(t("calc.fcff")) + kit.tip(t("calc.formula"))):
            names = {
                "label": t("calc.fcff.year"),
                "ebit": "EBIT",
                "tax": t("calc.fcff.tax"),
                "nopat": t("calc.fcff.nopat"),  # KVI2 W1
                "dna": "D&A",
                "capex": "CAPEX",
                "dnwc": "ΔNWC",
                "fcff": t("calc.fcff.fcff"),
                "t": t("calc.fcff.t"),
                "discount_factor": t("calc.fcff.df"),
                "pv": t("calc.fcff.pv"),
            }
            tb = r["table"][list(names)].rename(columns=names)
            one = ("ebit", "tax", "nopat", "dna", "capex", "dnwc", "fcff", "pv")
            st.dataframe(
                tb.style.format({names[k]: "{:,.1f}" for k in one} | {names["t"]: "{:.2f}", names["discount_factor"]: "{:.4f}"}),
                hide_index=True,
                width="stretch",
            )
    # KVI2 R3-10 (1-B 6 · 15, section 1 extra 5): the sources as a page note and the work screens' footer line (one frame
    # on every page); no internal commit number, page names instead of file names, the scope in the page language
    from app.wb import components as ui
    from app.wb import model as M
    from app.wb.i18n import lang

    m = meta()
    mu = "?p=ref_method&m=" + (st.query_params.get("m") or "public") + "&lang=" + lang()  # R6-0G: the language as shown
    from src.workbench.display import ko_screen

    scope = t("calc.scope") if lang() == "en" else ko_screen(m["data_scope"])  # KVI2 W2b: the meta text through the term table
    st.markdown(
        f"<div class='kv-pnote kv-root'>{_md_links(t('calc.foot.src', dart=DART, scope=scope, asof=m['as_of'], mu=mu, du=m['data_notice_url']))}</div>",
        unsafe_allow_html=True,
    )
    ui.footer("public" if (M.public_deploy() or st.query_params.get("m") == "public") else "pc", M.AS_OF)


def _md_links(s: str) -> str:
    """[text](url) -> an HTML link (escaped text; app pages in the same tab, other sites in a new one)."""
    import html
    import re

    out, last = [], 0
    for m_ in re.finditer(r"\[([^\]]+)\]\(([^)]+)\)", s):
        out.append(html.escape(s[last : m_.start()]).replace("~", "&#126;"))
        url = m_.group(2)
        tgt = "_self" if url.startswith("?") else "_blank"
        out.append(f'<a href="{html.escape(url, quote=True)}" target="{tgt}" rel="noopener">{html.escape(m_.group(1))}</a>')
        last = m_.end()
    out.append(html.escape(s[last:]).replace("~", "&#126;"))
    return "".join(out)


def _calc_css() -> str:
    """The calculator's result cells and its two columns stacking below 1100 px (scoped under its own containers)."""
    from app.wb import tokens as K

    v = K.V4
    return f"""
.st-key-calcrow .kv-cres, .st-key-card_calc_res .kv-cres {{ display: grid; grid-template-columns: repeat(2, minmax(0, 1fr)); gap: 12px 16px; }}
.kv-cres > div {{ display: flex; flex-direction: column; gap: 2px; min-width: 0; }}
.kv-cres .k {{ font-size: 12px; line-height: 1.4; color: {v["text_2"]}; }}
.kv-cagr p {{ font-size: 13px !important; line-height: 1.6; color: {v["text"]}; margin: 0 0 6px !important; }}
.kv-cres .v {{ font-size: 20px; font-weight: 700; line-height: 1.3; color: {v["text"]}; font-variant-numeric: tabular-nums; }}
@media (max-width: 1100px) {{
  .st-key-calcrow > div > div[data-testid="stHorizontalBlock"] {{ flex-wrap: wrap !important; }}
  .st-key-calcrow > div > div > div[data-testid="stColumn"] {{ flex: 1 1 100% !important; min-width: 100% !important; width: 100% !important; }}
}}
"""


def banner() -> None:
    from app.wb import text as tx

    st.markdown(f"<div class='wb-band-top' role='note'>{tx.PUBLIC_NOTICE}</div>", unsafe_allow_html=True)


# ---------------------------------------------------------------- session files


def session_files(c) -> None:
    from app.wb import model as M
    from src.workbench import sessionfile as SF

    rows = M.sessions()
    from app.wb.components import esc
    from app.wb.i18n import t

    st.markdown(f"<p class='wb-kpi-note'>{esc(t('sf.note'))}</p>", unsafe_allow_html=True)
    if rows:
        pick = st.selectbox(
            t("sf.pick"),
            [r["sid"] for r in rows],
            key="sf_pick",
            format_func=lambda x: next(
                f"{r['name']} ({r['code']}) #{r['sid'][-3:]} · v{r['version']}" for r in rows if r["sid"] == x
            ),
        )
        if pick:
            st.download_button(
                t("sf.download"),
                SF.dump(M.load(pick)),
                file_name=f"kvi_session_{pick}.json",
                mime="application/json",
                key=f"sf_dl_{pick}",
            )
    upload_part(c)


SF_ERRORS = (  # KVI2 R3-9 (item 52): the session-file reader's reason (src/workbench/sessionfile.py) -> a plain message
    ("세션 파일을 읽을 수 없음", "sf.err.read"),
    ("KVI 세션 파일 형식이 아님", "sf.err.format"),
    ("서명이 맞지 않음", "sf.err.sig"),
    ("회사 코드가 올바르지 않음", "sf.err.code"),
)


def sf_error_text(e: Exception) -> str:
    """What went wrong with an uploaded session file, in words a visitor can act on (the reader's own sentence after
    it for the curious). An unknown reason keeps the old 「불러오지 못했습니다: …」 line."""
    from app.wb.i18n import t

    msg = str(e)
    for head, key in SF_ERRORS:
        if msg.startswith(head):
            return t(key)
    return t("sf.fail", e=msg)


def upload_part(c, key: str = "sf_up", rerun: bool = False) -> None:
    """The session-file upload (세션 관리 card, and KVI2 R3-9 the menu's ⇪ window): load -> a new session, its notes,
    「이 세션 열기」. rerun=True inside a st.dialog: the open button reruns the whole app (a dialog button reruns only
    the dialog)."""
    from app.wb import model as M
    from app.wb import nav
    from app.wb.i18n import t
    from src.workbench import sessionfile as SF

    st.markdown(f"<p class='wb-kpi-note'>{t('sf.upload_hint')}</p>", unsafe_allow_html=True)
    up = st.file_uploader(t("sf.upload"), type=["json"], key=key, help=t("sf.upload_tip"), max_upload_size=5)
    done_key = f"sf_done_{key}"
    if up is not None and st.session_state.get(done_key) != up.file_id:
        try:
            with M.LOCK:
                s, notes = SF.load(up.getvalue())
            st.session_state[done_key] = up.file_id
            st.session_state[f"sf_new_{key}"] = (s["session_id"], len(s["versions"]), notes, s.get("name", ""))
            st.session_state[f"_life_seen_{s['session_id']}"] = True  # not the first-save notice for a loaded session
            if not rerun:  # KVI2 R3-10 (1-C 59): the sessions list above is drawn again with the new session
                st.rerun()
        except (SF.SessionFileError, ValueError) as e:
            st.error(sf_error_text(e))
    hit = st.session_state.get(f"sf_new_{key}") if up is not None else None
    if hit:
        sid, n, notes = hit[:3]
        name = hit[3] if len(hit) > 3 else ""
        from app.wb import text as tx

        st.success(t("sf.loaded2", name=name or sid, n=n))
        for x in notes:
            st.info(tx.engine_msg(x))
        mode = "pc" if not M.public_deploy() else "public"
        if rerun:
            if st.button(t("sf.open"), key=f"sf_open_{key}", type="primary"):
                nav.go("summary", sid, mode)
                st.rerun()
        else:
            st.button(t("sf.open"), key="sf_open", on_click=nav.go, args=("summary", sid, mode), type="primary")
