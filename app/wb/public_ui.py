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
    st.caption("가정 하의 추정 내재가치(예시)이며 투자 권유가 아닙니다. 출처: DART 전자공시·한국은행 ECOS·사용자 입력 시세.")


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


def _calc_body(back: str | None = None) -> None:
    import pandas as pd

    from app.lib.calc import DEFAULTS, calculate
    from app.lib.common import DART, load, md, meta, pct
    from app.wb import components as ui
    from app.wb import kit
    from app.wb import workhead as W
    from app.wb.i18n import lang, t

    W.page_head(t("calc.title"), t("calc.sub"))
    if back:
        st.markdown(t("calc.back", m=back))
    D = DEFAULTS
    cg, cm = t("calc.col.growth"), t("calc.col.margin")
    with st.container(key="calcrow"):
        left, right = st.columns([3, 2], gap="medium")
    with left:
        with ui.card("calc_path", kit.esc(t("calc.path"))):
            c = st.columns(2)
            rev0 = c[0].number_input(t("calc.in.rev0"), value=D["revenue0"], min_value=0.0, step=100.0, key="calc_rev0")
            first = c[1].number_input(
                t("calc.in.first"), value=D["first_year"], min_value=2000, max_value=2100, step=1, key="calc_first"
            )
            path = pd.DataFrame({cg: [g * 100 for g in D["growth"]], cm: [m * 100 for m in D["margin"]]})
            # the old key 'path' in Korean; the English column names get their own editor state
            path = st.data_editor(path, num_rows="dynamic", width="stretch", key="path" if lang() == "ko" else f"path_{lang()}")
            path = path.dropna()
            c = st.columns(3)
            dna = c[0].number_input(t("calc.in.dna"), value=D["dna_pct"] * 100, step=0.5, key="calc_dna")
            capex = c[1].number_input(t("calc.in.capex"), value=D["capex_pct"] * 100, step=0.5, key="calc_capex")
            nwc = c[2].number_input(t("calc.in.nwc"), value=D["nwc_pct"] * 100, step=1.0, key="calc_nwc")
        with ui.card("calc_disc", kit.esc(t("calc.disc"))):
            c = st.columns(4)
            rf = c[0].number_input(t("calc.in.rf"), value=D["rf"] * 100, step=0.1, key="calc_rf")
            mrp = c[1].number_input(t("calc.in.mrp"), value=D["mrp"] * 100, step=0.5, key="calc_mrp")
            bu = c[2].number_input(t("calc.in.bu"), value=D["beta_u"], step=0.05, key="calc_bu")
            srp = c[3].number_input(t("calc.in.srp"), value=D["srp"] * 100, step=0.5, key="calc_srp")
            c = st.columns(4)
            de = c[0].number_input(t("calc.in.de"), value=D["de"], min_value=0.0, step=0.05, key="calc_de")
            kd = c[1].number_input(t("calc.in.kd"), value=D["kd"] * 100, step=0.25, key="calc_kd")
            tax = c[2].number_input(t("calc.in.tax"), value=D["tax"] * 100, step=1.0, key="calc_tax")
            g = c[3].number_input(t("calc.in.g"), value=D["g"] * 100, step=0.25, key="calc_g")
            c = st.columns(4)
            exm = c[0].number_input(t("calc.in.exm"), value=D["exit_multiple"], min_value=0.0, step=0.5, key="calc_exm")
            mid = c[1].checkbox(t("calc.in.mid"), value=D["mid_year"], key="calc_mid")
            nd = c[2].number_input(t("calc.in.nd"), value=D["net_debt"], step=10.0, key="calc_nd")
            sh = c[3].number_input(t("calc.in.sh"), value=D["shares"], min_value=0.0, step=1000.0, key="calc_sh")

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
                st.error(t("calc.err", e=e))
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
                lab = row.label.replace("하위 25%", "1사분위 이하").replace("상위 25%", "3사분위 이상")
                st.markdown(t("calc.cagr.line", x=pct(x), band=lab))
                st.markdown(
                    t("calc.cagr.ach")
                    + " · ".join(t("calc.cagr.h", h=h, v=pct(row[f"h{h}_median"]), n=row[f"h{h}_n"]) for h in (1, 2, 3))
                )

    if r:
        with ui.card("calc_sens", kit.esc(t("calc.sens"))):
            gr = pd.DataFrame(
                [[r["grid"][(dw, gg)] for gg in inp["g_values"]] for dw in inp["wacc_steps"]],
                index=[pct(r["wacc"] + dw, 2) for dw in inp["wacc_steps"]],
                columns=[pct(gg, 1) for gg in inp["g_values"]],
            )
            gr.index.name = "WACC \\ g"
            st.dataframe(gr.style.format("{:,.1f}", na_rep="WACC ≤ g"), width="stretch")
        with ui.card("calc_fcff", kit.esc(t("calc.fcff")) + kit.tip(t("calc.formula"))):
            names = {
                "label": t("calc.fcff.year"),
                "ebit": "EBIT",
                "tax": t("calc.fcff.tax"),
                "nopat": "NOPAT",
                "dna": "D&A",
                "capex": "CAPEX",
                "dnwc": "ΔNWC",
                "fcff": "FCFF",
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
    # the old footer (app/lib/common.footer): disclaimer + sources, the same Korean text by key
    m = meta()
    st.divider()
    st.caption(t("calc.foot.disc"))
    st.caption(
        t(
            "calc.foot.src",
            dart=DART,
            scope=md(m["data_scope"]),
            asof=m["as_of"],
            mu=m["methodology_url"],
            du=m["data_notice_url"],
            commit=m["internal_commit"],
        )
    )


def _calc_css() -> str:
    """The calculator's result cells and its two columns stacking below 1100 px (scoped under its own containers)."""
    from app.wb import tokens as K

    v = K.V4
    return f"""
.st-key-calcrow .kv-cres, .st-key-card_calc_res .kv-cres {{ display: grid; grid-template-columns: repeat(2, minmax(0, 1fr)); gap: 12px 16px; }}
.kv-cres > div {{ display: flex; flex-direction: column; gap: 2px; min-width: 0; }}
.kv-cres .k {{ font-size: 12px; line-height: 1.4; color: {v["text_2"]}; }}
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
    from app.wb import nav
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
    up = st.file_uploader(t("sf.upload"), type=["json"], key="sf_up", help=t("sf.upload_tip"))
    if up is not None and st.session_state.get("sf_done") != up.file_id:
        try:
            with M.LOCK:
                s, notes = SF.load(up.getvalue())
            st.session_state["sf_done"] = up.file_id
            st.success(t("sf.loaded", sid=s["session_id"], n=len(s["versions"]) - 1))
            for n in notes:
                st.info(n)
            st.button(
                t("sf.open"),
                key="sf_open",
                on_click=nav.go,
                args=("summary", s["session_id"], "pc" if not M.public_deploy() else "public"),
                type="primary",
            )
        except SF.SessionFileError as e:
            st.error(t("sf.fail", e=e))  # the reason is the engine's sentence (Korean until R4)
        except ValueError as e:
            st.error(t("sf.fail", e=e))
