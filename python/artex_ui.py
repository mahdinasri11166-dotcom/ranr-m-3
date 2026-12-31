# -*- coding: utf-8 -*-
"""Professional advanced ARTEX operations console UI."""
from __future__ import annotations

import json
from typing import Any

try:
    import customtkinter as ctk
    _HAS_CTK = True
except Exception:
    ctk = None  # type: ignore
    _HAS_CTK = False

try:
    from tkinter import messagebox
except Exception:
    messagebox = None  # type: ignore

from ui_theme import ui as theme_ui, font as theme_font

UI: dict = {}
ui_font = None


def bind_ui(ui_dict: dict, font_fn) -> None:
    global UI, ui_font
    UI = ui_dict
    ui_font = font_fn


def _f(size=13, weight=None):
    if ui_font:
        return ui_font(size, weight) if weight else ui_font(size)
    return theme_font(size, weight) if weight else theme_font(size)


def format_artex_snap(snap: dict, sid: str | None = None) -> str:
    if not isinstance(snap, dict):
        return str(snap)
    lines = [
        "════════════════════════════════════",
        "  ARTEX · گزارش نشست",
        "════════════════════════════════════",
    ]
    if snap.get("error"):
        lines.append("خطا: " + str(snap.get("error")))
    lines.append("session : " + str(snap.get("session_id") or sid or "—"))
    lines.append("وضعیت  : " + str(snap.get("status") or "—"))
    lines.append("هدف    : " + str(snap.get("goal") or "—"))
    lines.append("Target : " + str(snap.get("target") or "—"))
    dry = snap.get("dry_run")
    if dry is None:
        dry = (snap.get("scope") or {}).get("dry_run")
    lines.append("Dry-run : " + str(dry))
    qlen = snap.get("queue_len")
    if qlen is None:
        qlen = len(snap.get("queue") or snap.get("queue_preview") or [])
    lines.append("صف / اجرا: %s / %s" % (qlen, snap.get("executed_count", 0)))
    phases = snap.get("phase_summary") or (snap.get("exploration") or {}).get("phases") or []
    if phases:
        lines.append("── فازها ──")
        for ph in phases:
            if not isinstance(ph, dict):
                continue
            if "done" in ph:
                lines.append("  • %s: %s/%s  %s" % (ph.get("name"), ph.get("done"), ph.get("total"), ph.get("kinds")))
            else:
                lines.append("  • %s: %s" % (ph.get("name") or ph.get("id"), ph.get("kinds")))
    q = snap.get("queue") or snap.get("queue_preview") or []
    if q:
        lines.append("── صف intent ──")
        for it in q[:14]:
            if isinstance(it, dict):
                lines.append(
                    "  [%s] %s → %s (%s)"
                    % (it.get("state") or "queued", it.get("kind"), it.get("tool"), it.get("reason") or "")
                )
    ag = snap.get("asset_graph") or {}
    if ag:
        lines.append(
            "گراف: nodes=%s edges=%s"
            % (ag.get("node_count", len(ag.get("nodes") or [])), ag.get("edge_count", len(ag.get("edges") or [])))
        )
    exp = snap.get("exploration") or {}
    findings = exp.get("findings") or snap.get("findings") or []
    if exp.get("findings_count") or findings:
        lines.append("یافته‌ها: %s" % (exp.get("findings_count") or len(findings)))
        for f in list(findings)[:6]:
            if isinstance(f, dict):
                lines.append("  · " + str(f.get("summary") or f.get("title") or f.get("id") or f)[:120])
    if snap.get("path"):
        lines.append("فایل: " + str(snap.get("path")))
    return "\n".join(lines)


def format_artex_event(row: dict) -> str:
    if not isinstance(row, dict):
        return str(row)
    ev = row.get("event") or "?"
    ts = str(row.get("ts") or "")[-8:]
    extra = {k: v for k, v in row.items() if k not in ("ts", "event")}
    brief = ""
    if extra:
        brief = " | " + ", ".join("%s=%s" % (k, v) for k, v in list(extra.items())[:6])
    return "● %s  %s%s" % (ts, ev, brief)


class ArtexUIMixin:
    def _build_artex_page(self):
        if not _HAS_CTK:
            return
        fr = ctk.CTkFrame(self.main, fg_color="transparent")
        self.pages["artex"] = fr
        fr.grid_columnconfigure(0, weight=1)
        fr.grid_rowconfigure(4, weight=1)
        self._artex_sid = getattr(self, "_artex_sid", None)
        self._artex_auto_refresh = False
        self._artex_poll_id = None

        # ── Hero ──
        hero = ctk.CTkFrame(fr, fg_color=theme_ui("card"), corner_radius=18, border_width=1, border_color=theme_ui("border_soft"))
        hero.grid(row=0, column=0, sticky="ew", pady=(0, 8))
        top = ctk.CTkFrame(hero, fg_color="transparent")
        top.pack(fill="x", padx=16, pady=(14, 4))
        ctk.CTkLabel(top, text="ARTEX Pro", font=_f(22, "bold"), text_color=theme_ui("accent")).pack(side="right")
        ctk.CTkLabel(top, text="خودران چندلایه · Critic · Risk · Evidence", font=_f(12), text_color=theme_ui("muted")).pack(side="right", padx=10)
        self._artex_live_badge = ctk.CTkLabel(
            top, text="IDLE", font=_f(11, "bold"), text_color="#052e16",
            fg_color="#64748b", corner_radius=999, width=88, height=26,
        )
        self._artex_live_badge.pack(side="left", padx=4)
        self._artex_risk_badge = ctk.CTkLabel(
            top, text="risk: —", font=_f(10, "bold"), text_color="#e2e8f0",
            fg_color="#334155", corner_radius=999, width=110, height=26,
        )
        self._artex_risk_badge.pack(side="left", padx=4)
        ctk.CTkLabel(
            hero,
            text="Strategic→Tactical→Critic · صف اولویت‌دار · Coverage% · Dry-run · HITL — بدون تأیید شما ابزار اجرا نمی‌شود",
            text_color=theme_ui("muted"), font=_f(12),
        ).pack(anchor="e", padx=16, pady=(0, 12))

        # ── Metrics ──
        metrics = ctk.CTkFrame(fr, fg_color="transparent")
        metrics.grid(row=1, column=0, sticky="ew", pady=(0, 8))
        for i in range(6):
            metrics.grid_columnconfigure(i, weight=1)
        self._artex_m_queue = self._artex_metric(metrics, 0, "صف", "0")
        self._artex_m_exec = self._artex_metric(metrics, 1, "اجرا شده", "0")
        self._artex_m_status = self._artex_metric(metrics, 2, "وضعیت", "—")
        self._artex_m_nodes = self._artex_metric(metrics, 3, "گره گراف", "0")
        self._artex_m_find = self._artex_metric(metrics, 4, "یافته", "0")
        self._artex_m_cov = self._artex_metric(metrics, 5, "پوشش", "0%")

        # progress under metrics
        self._artex_progress = ctk.CTkProgressBar(fr, height=6, corner_radius=3, progress_color=theme_ui("accent"))
        self._artex_progress.grid(row=1, column=0, sticky="sew", padx=4, pady=(0, 2))
        self._artex_progress.set(0)
        try:
            self._artex_progress.grid_remove()
        except Exception:
            pass

        # ── Main split: controls | console tabs ──
        body = ctk.CTkFrame(fr, fg_color="transparent")
        body.grid(row=2, column=0, sticky="nsew", pady=(4, 0))
        body.grid_columnconfigure(0, weight=2)
        body.grid_columnconfigure(1, weight=3)
        body.grid_rowconfigure(0, weight=1)
        fr.grid_rowconfigure(2, weight=1)

        # Left control column
        left = ctk.CTkFrame(body, fg_color=theme_ui("card"), corner_radius=16, border_width=1, border_color=theme_ui("border_soft"))
        left.grid(row=0, column=0, sticky="nsew", padx=(0, 8))

        ctk.CTkLabel(left, text="قالب‌های آماده", font=_f(13, "bold")).pack(anchor="e", padx=12, pady=(12, 4))
        tpl_row = ctk.CTkFrame(left, fg_color="transparent")
        tpl_row.pack(fill="x", padx=8, pady=2)
        for text, cmd, color in (
            ("local_health", self._artex_quick_local, theme_ui("accent")),
            ("osint_only", self._artex_quick_osint, theme_ui("accent2")),
            ("full_lab", self._artex_quick_full, theme_ui("accent3")),
            ("dns_focus", self._artex_quick_dns, "#38bdf8"),
        ):
            b = ctk.CTkButton(
                tpl_row, text=text, width=78, height=30, corner_radius=8, font=_f(11),
                fg_color=color, text_color="#0a0a0a", command=cmd,
            )
            b.pack(side="left", padx=2, pady=2)

        form = ctk.CTkFrame(left, fg_color="transparent")
        form.pack(fill="x", padx=10, pady=8)
        ctk.CTkLabel(form, text="قالب", text_color=theme_ui("muted"), font=_f(11)).pack(anchor="e")
        self._artex_tpl = ctk.CTkOptionMenu(
            form,
            values=[
                "", "local_health", "ops_hardening", "osint_only", "intel_osint", "email_intel",
                "passive_recon", "dns_focus", "network_lab", "web_lab", "api_surface",
                "quick_recon", "threat_intel", "full_lab", "adaptive_lab", "rag_research",
            ],
            width=220, fg_color=theme_ui("panel2"), button_color=theme_ui("panel2"),
        )
        self._artex_tpl.set("")
        self._artex_tpl.pack(anchor="e", pady=2)
        ctk.CTkLabel(form, text="هدف عملیات", text_color=theme_ui("muted"), font=_f(11)).pack(anchor="e", pady=(6, 0))
        self._artex_goal = ctk.CTkEntry(form, width=240, placeholder_text="مثلاً بررسی سلامت / OSINT دامنه", fg_color=theme_ui("input_bg"))
        self._artex_goal.pack(anchor="e", pady=2)
        ctk.CTkLabel(form, text="Target", text_color=theme_ui("muted"), font=_f(11)).pack(anchor="e", pady=(6, 0))
        self._artex_target = ctk.CTkEntry(form, width=240, placeholder_text="127.0.0.1 یا example.com", fg_color=theme_ui("input_bg"))
        self._artex_target.pack(anchor="e", pady=2)

        opts = ctk.CTkFrame(left, fg_color="transparent")
        opts.pack(fill="x", padx=10, pady=4)
        self._artex_dry = ctk.CTkCheckBox(opts, text="Dry-run (شبیه‌سازی)", text_color=theme_ui("accent2"))
        self._artex_dry.select()
        self._artex_dry.pack(side="right", padx=4)
        self._artex_auto = ctk.CTkCheckBox(opts, text="رفرش خودکار", text_color=theme_ui("muted"), command=self._artex_toggle_auto)
        self._artex_auto.pack(side="right", padx=4)

        # action buttons grid
        actions = ctk.CTkFrame(left, fg_color="transparent")
        actions.pack(fill="x", padx=8, pady=8)
        specs = [
            ("① ایجاد", self._artex_create, theme_ui("accent2"), "#0c4a6e"),
            ("② شروع", self._artex_start, theme_ui("accent"), "#052e16"),
            ("توقف", self._artex_stop, theme_ui("danger"), "#fff"),
            ("مکث", self._artex_pause, theme_ui("warn"), "#111"),
            ("ادامه", self._artex_resume, theme_ui("ok"), "#052e16"),
            ("وضعیت", self._artex_refresh, theme_ui("panel2"), theme_ui("text")),
            ("گزارش", self._artex_export, theme_ui("accent3"), "#1e1b4b"),
            ("نشست‌ها", self._artex_list, theme_ui("panel2"), theme_ui("text")),
            ("Kill", self._artex_kill, "#7f1d1d", "#fecaca"),
            ("راهنما", self._artex_show_help, theme_ui("panel"), theme_ui("text")),
        ]
        try:
            from ui_widgets import bind_button_feedback
        except Exception:
            def bind_button_feedback(b, flash=None, press_ms=70, command=None):
                if command:
                    b.configure(command=command)
                return b
        for i, (text, cmd, bg, fg) in enumerate(specs):
            r, c = divmod(i, 5)
            b = ctk.CTkButton(actions, text=text, command=None, width=72, height=32, corner_radius=8,
                              fg_color=bg, text_color=fg, hover_color=bg, font=_f(11, "bold"))
            bind_button_feedback(b, flash=bg, press_ms=70, command=cmd)
            b.grid(row=r, column=c, padx=2, pady=2)

        self._artex_sid_lbl = ctk.CTkLabel(left, text="session: —", text_color=theme_ui("muted"), font=_f(11))
        self._artex_sid_lbl.pack(anchor="e", padx=12, pady=(4, 4))

        # phase chips
        ctk.CTkLabel(left, text="فازها", font=_f(12, "bold")).pack(anchor="e", padx=12, pady=(4, 2))
        self._artex_phase_box = ctk.CTkTextbox(left, height=90, font=_f(11), fg_color=theme_ui("panel2"), wrap="word")
        self._artex_phase_box.pack(fill="x", padx=10, pady=(0, 10))
        self._artex_phase_box.insert("1.0", "پس از ایجاد نشست، فازها اینجا دیده می‌شوند.")
        self._artex_phase_box.configure(state="disabled")

        # Right: tabbed console
        right = ctk.CTkFrame(body, fg_color=theme_ui("card"), corner_radius=16, border_width=1, border_color=theme_ui("border_soft"))
        right.grid(row=0, column=1, sticky="nsew")
        right.grid_rowconfigure(1, weight=1)
        right.grid_columnconfigure(0, weight=1)

        tabs = ctk.CTkFrame(right, fg_color="transparent")
        tabs.grid(row=0, column=0, sticky="ew", padx=8, pady=(10, 4))
        self._artex_tab = ctk.StringVar(value="events")
        for tid, tlabel in (
            ("events", "رویدادها"),
            ("timeline", "خط‌زمان"),
            ("report", "گزارش"),
            ("graph", "گراف"),
            ("findings", "یافته‌ها"),
            ("critic", "Critic"),
            ("help", "راهنما"),
        ):
            ctk.CTkButton(
                tabs, text=tlabel, width=72, height=28, corner_radius=8, font=_f(11),
                fg_color=theme_ui("accent") if tid == "events" else theme_ui("panel2"),
                text_color="#052e16" if tid == "events" else theme_ui("text"),
                command=lambda x=tid: self._artex_show_tab(x),
            ).pack(side="right", padx=2)

        self._artex_box = ctk.CTkTextbox(right, font=_f(12), fg_color=theme_ui("panel2"), wrap="word")
        self._artex_box.grid(row=1, column=0, sticky="nsew", padx=10, pady=(0, 10))
        self._artex_box.insert(
            "1.0",
            "ARTEX Pro — کنسول عملیات خودران\n"
            "۱) قالب امن (local_health / ops_hardening) + Dry-run\n"
            "۲) ایجاد نشست → بررسی فازها و صف\n"
            "۳) شروع با تأیید انسان برای هر ابزار\n"
            "۴) تب Critic / خط‌زمان / گراف / یافته‌ها\n"
            "۵) گزارش JSON+MD+HTML · Kill در اضطرار\n",
        )
        try:
            self._bind_clipboard(self._artex_box)
        except Exception:
            pass

        # bottom tip
        tip = ctk.CTkLabel(
            fr,
            text="نکته: Dry-run فقط شبیه‌سازی است · برای هدف واقعی Target را در whitelist بگذارید · Kill همه کارگران را قطع می‌کند",
            text_color=theme_ui("muted"), font=_f(11),
        )
        tip.grid(row=3, column=0, sticky="ew", pady=6)

    def _artex_metric(self, parent, col, label, value):
        tile = ctk.CTkFrame(parent, fg_color=theme_ui("card"), corner_radius=12, border_width=1, border_color=theme_ui("border_soft"))
        tile.grid(row=0, column=col, sticky="ew", padx=3)
        ctk.CTkLabel(tile, text=label, text_color=theme_ui("muted"), font=_f(11)).pack(anchor="e", padx=10, pady=(8, 0))
        val = ctk.CTkLabel(tile, text=value, text_color=theme_ui("accent"), font=_f(16, "bold"))
        val.pack(anchor="e", padx=10, pady=(2, 8))
        return val

    def _artex_set_live(self, status: str) -> None:
        st = (status or "—").lower()
        color = "#64748b"
        label = (status or "IDLE")[:10].upper()
        if "run" in st:
            color, label = "#a3e635", "RUNNING"
        elif "pause" in st:
            color, label = "#fbbf24", "PAUSED"
        elif "stop" in st or "kill" in st:
            color, label = "#f87171", "STOPPED"
        elif "creat" in st:
            color, label = "#38bdf8", "READY"
        try:
            self._artex_live_badge.configure(text=label, fg_color=color)
        except Exception:
            pass

    def _set_metrics(self, queue="0", executed="0", status="—", nodes="0", findings="0", coverage="0%", risk=None):
        try:
            self._artex_m_queue.configure(text=str(queue if queue is not None else "0"))
            self._artex_m_exec.configure(text=str(executed if executed is not None else "0"))
            self._artex_m_status.configure(text=str(status or "—")[:14])
            self._artex_m_nodes.configure(text=str(nodes if nodes is not None else "0"))
            self._artex_m_find.configure(text=str(findings if findings is not None else "0"))
            try:
                self._artex_m_cov.configure(text=str(coverage or "0%"))
            except Exception:
                pass
            self._artex_set_live(str(status or ""))
            if risk is not None:
                try:
                    posture = str((risk or {}).get("posture") or "—")
                    colors = {
                        "elevated": "#b91c1c",
                        "watch": "#b45309",
                        "dry-run": "#1d4ed8",
                        "nominal": "#15803d",
                    }
                    self._artex_risk_badge.configure(
                        text=f"risk: {posture}",
                        fg_color=colors.get(posture, "#334155"),
                    )
                except Exception:
                    pass
            try:
                q = int(queue or 0)
                e = int(executed or 0)
                total = max(q + e, 1)
                self._artex_progress.grid()
                self._artex_progress.set(min(1.0, e / total))
            except Exception:
                pass
        except Exception:
            pass

    def _artex_log(self, text: str) -> None:
        try:
            self._artex_box.configure(state="normal")
            self._artex_box.insert("end", str(text) + "\n")
            self._artex_box.see("end")
        except Exception:
            pass

    def _artex_show_tab(self, tab: str) -> None:
        self._artex_tab.set(tab)
        if tab == "help":
            self._artex_show_help()
            return
        if tab == "timeline":
            self._artex_show_timeline()
            return
        if tab == "critic":
            self._artex_show_critic()
            return
        if tab == "report":
            self._artex_refresh()
            return
        if tab == "graph":
            self._artex_show_graph()
            return
        if tab == "findings":
            self._artex_show_findings()
            return
        # events: keep box as is
        self._artex_log("── تب رویدادها ──")

    def _artex_update_phases(self, phases) -> None:
        try:
            self._artex_phase_box.configure(state="normal")
            self._artex_phase_box.delete("1.0", "end")
            if not phases:
                self._artex_phase_box.insert("1.0", "—")
            else:
                lines = []
                for ph in phases:
                    if not isinstance(ph, dict):
                        continue
                    if "done" in ph:
                        lines.append("%s  %s/%s\n%s" % (ph.get("name"), ph.get("done"), ph.get("total"), ph.get("kinds")))
                    else:
                        lines.append("%s\n%s" % (ph.get("name") or ph.get("id"), ph.get("kinds")))
                self._artex_phase_box.insert("1.0", "\n\n".join(lines))
            self._artex_phase_box.configure(state="disabled")
        except Exception:
            pass

    def _artex_show_help(self):
        msg = (
            "ARTEX Pro — راهنمای عملیات\n\n"
            "معماری: Strategic Planner → Tactical Intents → Critic Coverage\n"
            "ایمنی: Human-in-the-loop (تأیید هر ابزار) · Dry-run · Kill\n\n"
            "۱) قالب امن: local_health / ops_hardening + Dry-run\n"
            "۲) هدف + Target (whitelist برای هدف واقعی)\n"
            "۳) ایجاد → فازها و صف اولویت‌دار\n"
            "۴) شروع با تأیید · تب Critic برای شکاف پوشش\n"
            "۵) خط‌زمان · گراف · یافته · گزارش JSON/MD/HTML\n"
            "۶) مکث / توقف / Kill\n\n"
            "قالب‌های جدید: api_surface · passive_recon · email_intel · ops_hardening\n"
            "docs/ARTEX_GUIDE.md"
        )
        try:
            self._artex_box.configure(state="normal")
            self._artex_box.delete("1.0", "end")
            self._artex_box.insert("1.0", msg)
        except Exception:
            self._artex_log(msg)
        if messagebox:
            try:
                messagebox.showinfo("راهنمای ARTEX", msg)
            except Exception:
                pass

    def _artex_show_graph(self):
        if not self._artex_sid:
            self._artex_log("⚠ session خالی است")
            return
        try:
            from artex_engine import session_status
            snap = session_status(self._artex_sid)
            ag = snap.get("asset_graph") or {}
            lines = ["══ گراف دارایی ══", "nodes=%s edges=%s" % (ag.get("node_count"), ag.get("edge_count"))]
            for n in (ag.get("nodes") or [])[:40]:
                if isinstance(n, dict):
                    lines.append("• [%s] %s" % (n.get("type"), n.get("value") or n.get("id")))
                else:
                    lines.append("• %s" % n)
            for e in (ag.get("edges") or [])[:30]:
                if isinstance(e, dict):
                    lines.append("  %s -%s→ %s" % (e.get("src"), e.get("rel"), e.get("dst")))
            self._artex_box.configure(state="normal")
            self._artex_box.delete("1.0", "end")
            self._artex_box.insert("1.0", "\n".join(lines))
        except Exception as e:
            self._artex_log(str(e))

    def _artex_show_findings(self):
        if not self._artex_sid:
            self._artex_log("⚠ session خالی است")
            return
        try:
            from artex_engine import session_status
            snap = session_status(self._artex_sid)
            exp = snap.get("exploration") or {}
            findings = exp.get("findings") or snap.get("findings") or []
            lines = ["══ یافته‌ها (%d) ══" % len(findings)]
            for f in findings[:50]:
                if isinstance(f, dict):
                    lines.append("- %s | %s | %s" % (f.get("id"), f.get("status"), f.get("summary") or f.get("title") or ""))
                else:
                    lines.append("- %s" % f)
            if not findings:
                lines.append("(هنوز یافته‌ای ثبت نشده)")
            self._artex_box.configure(state="normal")
            self._artex_box.delete("1.0", "end")
            self._artex_box.insert("1.0", "\n".join(lines))
        except Exception as e:
            self._artex_log(str(e))

    def _artex_show_timeline(self):
        if not self._artex_sid:
            self._artex_log("⚠ session خالی است")
            return
        try:
            from artex_engine import session_status
            snap = session_status(self._artex_sid)
            rows = snap.get("timeline") or snap.get("history_tail") or []
            lines = ["══ خط‌زمان عملیات ══", "session: %s" % (snap.get("session_id") or self._artex_sid)]
            for r in rows[-40:]:
                if isinstance(r, dict):
                    lines.append("%s  ·  %s  %s" % (
                        r.get("ts") or "",
                        r.get("event") or r.get("type") or "event",
                        json.dumps(r.get("detail") or {k: v for k, v in r.items() if k not in ("ts", "event", "type", "time")}, ensure_ascii=False)[:120],
                    ))
                else:
                    lines.append(str(r)[:160])
            if len(lines) <= 2:
                lines.append("(هنوز رویدادی نیست — پس از شروع پر می‌شود)")
            self._artex_box.configure(state="normal")
            self._artex_box.delete("1.0", "end")
            self._artex_box.insert("1.0", "\n".join(lines))
        except Exception as e:
            self._artex_log(str(e))

    def _artex_show_critic(self):
        if not self._artex_sid:
            self._artex_log("⚠ session خالی است")
            return
        try:
            from artex_engine import session_status
            snap = session_status(self._artex_sid)
            exp = snap.get("exploration") or {}
            cov = exp.get("coverage") or {}
            risk = snap.get("risk_summary") or exp.get("risk_summary") or {}
            lines = [
                "══ Critic / Coverage ══",
                "posture: %s | coverage: %s%% | high_findings: %s" % (
                    risk.get("posture"), risk.get("coverage_pct"), risk.get("high_findings"),
                ),
                "queue_risk: %s" % json.dumps(risk.get("queue_risk") or {}, ensure_ascii=False),
                "",
                "covered: %s" % ", ".join(cov.get("covered") or []) or "—",
                "failed:  %s" % ", ".join(cov.get("failed") or []) or "—",
                "gaps:    %s" % ", ".join(cov.get("gaps") or []) or "—",
                "suggest: %s" % ", ".join(cov.get("suggest_refill") or []) or "—",
                "avg_score: %s | target_type: %s" % (cov.get("avg_score"), cov.get("target_type")),
            ]
            critic = exp.get("critic") or []
            if critic:
                lines.append("")
                lines.append("── critic log ──")
                for c in critic[-12:]:
                    lines.append(str(c)[:200])
            self._artex_box.configure(state="normal")
            self._artex_box.delete("1.0", "end")
            self._artex_box.insert("1.0", "\n".join(lines))
        except Exception as e:
            self._artex_log(str(e))

    def _artex_toggle_auto(self):
        try:
            self._artex_auto_refresh = bool(self._artex_auto.get())
        except Exception:
            self._artex_auto_refresh = False
        if self._artex_auto_refresh:
            self._artex_log("↻ رفرش خودکار روشن")
            self._artex_schedule_poll()
        else:
            self._artex_log("↻ رفرش خودکار خاموش")
            self._artex_cancel_poll()

    def _artex_schedule_poll(self):
        self._artex_cancel_poll()
        if not getattr(self, "_artex_auto_refresh", False):
            return
        try:
            self._artex_poll_id = self.after(2000, self._artex_poll_tick)
        except Exception:
            pass

    def _artex_cancel_poll(self):
        pid = getattr(self, "_artex_poll_id", None)
        if pid:
            try:
                self.after_cancel(pid)
            except Exception:
                pass
        self._artex_poll_id = None

    def _artex_poll_tick(self):
        try:
            if self._artex_sid and getattr(self, "_artex_auto_refresh", False):
                self._artex_refresh(silent=True)
        except Exception:
            pass
        self._artex_schedule_poll()

    def _artex_quick_local(self):
        self._artex_tpl.set("local_health")
        self._artex_goal.delete(0, "end")
        self._artex_goal.insert(0, "بررسی سلامت محلی")
        self._artex_target.delete(0, "end")
        self._artex_target.insert(0, "127.0.0.1")
        try:
            self._artex_dry.select()
        except Exception:
            pass
        self._artex_create()
        self._artex_log("◆ local_health (Dry-run)")

    def _artex_quick_osint(self):
        self._artex_tpl.set("osint_only")
        self._artex_goal.delete(0, "end")
        self._artex_goal.insert(0, "جمع‌آوری OSINT محدود")
        self._artex_target.delete(0, "end")
        self._artex_target.insert(0, "example.com")
        try:
            self._artex_dry.select()
        except Exception:
            pass
        self._artex_create()
        self._artex_log("◆ osint_only (Dry-run)")

    def _artex_quick_full(self):
        self._artex_tpl.set("full_lab")
        self._artex_goal.delete(0, "end")
        self._artex_goal.insert(0, "لاب کامل مرحله‌ای")
        self._artex_target.delete(0, "end")
        self._artex_target.insert(0, "127.0.0.1")
        try:
            self._artex_dry.select()
        except Exception:
            pass
        self._artex_create()
        self._artex_log("◆ full_lab (Dry-run)")

    def _artex_quick_dns(self):
        self._artex_tpl.set("dns_focus")
        self._artex_goal.delete(0, "end")
        self._artex_goal.insert(0, "تمرکز DNS و دامنه")
        self._artex_target.delete(0, "end")
        self._artex_target.insert(0, "example.com")
        try:
            self._artex_dry.select()
        except Exception:
            pass
        self._artex_create()
        self._artex_log("◆ dns_focus (Dry-run)")

    def _artex_create(self):
        try:
            from artex_engine import create_session, set_dry_run, session_status
            goal = (self._artex_goal.get() or "").strip()
            target = (self._artex_target.get() or "").strip()
            tpl = self._artex_tpl.get() or None
            if tpl == "":
                tpl = None
            if not goal and not tpl:
                self._artex_log("⚠ هدف یا قالب را مشخص کنید.")
                if messagebox:
                    messagebox.showwarning("ARTEX", "هدف یا قالب را پر کنید.")
                return
            snap = create_session(goal=goal or (tpl or "session"), target=target, template=tpl)
            self._artex_sid = snap.get("session_id")
            dry = False
            try:
                dry = bool(self._artex_dry.get())
            except Exception:
                pass
            if dry:
                set_dry_run(self._artex_sid, True)
                snap = session_status(self._artex_sid)
            try:
                self._artex_sid_lbl.configure(text="session: " + str(self._artex_sid))
            except Exception:
                pass
            findings = 0
            try:
                findings = (snap.get("exploration") or {}).get("findings_count") or 0
            except Exception:
                pass
            self._set_metrics(
                snap.get("queue_len"),
                snap.get("executed_count"),
                snap.get("status"),
                (snap.get("asset_graph") or {}).get("node_count", 0),
                findings,
            )
            self._artex_update_phases(snap.get("phase_summary") or [])
            self._artex_log(format_artex_snap(snap, self._artex_sid))
            self._artex_log("✓ نشست ساخته شد. «شروع» را بزنید." + (" (Dry-run)" if dry else ""))
        except Exception as e:
            self._artex_log("خطا ایجاد: " + str(e))

    def _artex_approval(self, tool: str, args: dict) -> bool:
        if messagebox is None:
            return True
        try:
            return bool(messagebox.askyesno("تأیید ابزار ARTEX", "%s\n%s" % (tool, json.dumps(args, ensure_ascii=False)[:500])))
        except Exception:
            return False

    def _artex_observe(self, row: dict) -> None:
        def ui():
            self._artex_log(format_artex_event(row if isinstance(row, dict) else {"event": str(row)}))
        try:
            self.after(0, ui)
        except Exception:
            pass

    def _artex_start(self):
        if not self._artex_sid:
            self._artex_log("⚠ ابتدا «ایجاد» یا شروع سریع.")
            if messagebox:
                messagebox.showwarning("ARTEX", "اول نشست بسازید.")
            return
        if messagebox and not messagebox.askyesno(
            "شروع ARTEX",
            "نشست شروع شود؟\nهر ابزار جدا تأیید می‌شود (مگر Dry-run).",
        ):
            return
        try:
            from artex_engine import get_session, session_status
            s = get_session(self._artex_sid)
            if not s:
                self._artex_log("✗ نشست پیدا نشد")
                return
            r = s.start(confirm=True, approval_fn=self._artex_approval, observe_fn=self._artex_observe)
            if isinstance(r, dict) and r.get("ok"):
                self._artex_log("▶ اجرا شروع شد")
                self._artex_log(format_artex_snap({**r, "session_id": self._artex_sid}, self._artex_sid))
                self._set_metrics(status=str(r.get("status") or "running"))
                try:
                    self._artex_auto.select()
                    self._artex_auto_refresh = True
                    self._artex_schedule_poll()
                except Exception:
                    pass
            else:
                self._artex_log(format_artex_snap(r if isinstance(r, dict) else {"error": str(r)}, self._artex_sid))

            def _later():
                try:
                    snap = session_status(self._artex_sid)
                    self._apply_snap(snap)
                except Exception:
                    pass
            try:
                self.after(900, _later)
            except Exception:
                pass
        except Exception as e:
            self._artex_log("خطا شروع: " + str(e))

    def _apply_snap(self, snap: dict) -> None:
        if not isinstance(snap, dict):
            return
        findings = 0
        try:
            findings = (snap.get("exploration") or {}).get("findings_count") or len(snap.get("findings") or [])
        except Exception:
            pass
        risk = snap.get("risk_summary") or (snap.get("exploration") or {}).get("risk_summary") or {}
        cov = "0%"
        try:
            pct = risk.get("coverage_pct")
            if pct is None:
                c = (snap.get("exploration") or {}).get("coverage") or {}
                planned = len(c.get("covered") or []) + len(c.get("gaps") or []) + len(c.get("failed") or [])
                pct = round(100.0 * len(c.get("covered") or []) / planned, 1) if planned else 0
            cov = f"{pct}%"
        except Exception:
            pass
        self._set_metrics(
            snap.get("queue_len"),
            snap.get("executed_count"),
            snap.get("status"),
            (snap.get("asset_graph") or {}).get("node_count", 0),
            findings,
            coverage=cov,
            risk=risk,
        )
        self._artex_update_phases(snap.get("phase_summary") or [])

    def _artex_stop(self):
        if not self._artex_sid:
            return
        from artex_engine import stop_session
        r = stop_session(self._artex_sid)
        self._artex_log("■ توقف")
        self._artex_log(format_artex_snap(r if isinstance(r, dict) else {"status": str(r)}, self._artex_sid))
        self._set_metrics(status="stopped")
        self._artex_cancel_poll()

    def _artex_pause(self):
        if not self._artex_sid:
            return
        from artex_engine import pause_session
        r = pause_session(self._artex_sid)
        self._artex_log("❚❚ مکث: " + json.dumps(r, ensure_ascii=False)[:400])
        self._set_metrics(status="paused")

    def _artex_resume(self):
        if not self._artex_sid:
            return
        if messagebox and not messagebox.askyesno("ادامه", "ادامه نشست؟"):
            return
        from artex_engine import resume_session
        r = resume_session(self._artex_sid, confirm=True)
        self._artex_log("▶ ادامه: " + json.dumps(r, ensure_ascii=False)[:400])
        self._set_metrics(status="running")

    def _artex_refresh(self, silent: bool = False):
        if not self._artex_sid:
            if not silent:
                self._artex_log("⚠ session خالی است.")
            return
        from artex_engine import session_status
        snap = session_status(self._artex_sid)
        self._apply_snap(snap)
        if not silent:
            self._artex_log(format_artex_snap(snap, self._artex_sid))

    def _artex_export(self):
        if not self._artex_sid:
            self._artex_log("⚠ ابتدا نشست بسازید.")
            return
        try:
            from artex_engine import export_session_report
            r = export_session_report(self._artex_sid)
            self._artex_log("📄 گزارش:")
            if isinstance(r, dict):
                for k in ("path", "md_path", "html_path", "report_path", "json_path"):
                    if r.get(k):
                        self._artex_log("  %s: %s" % (k, r.get(k)))
                self._artex_log(format_artex_snap(r, self._artex_sid))
            else:
                self._artex_log(str(r)[:800])
        except Exception as e:
            self._artex_log("خطا گزارش: " + str(e))

    def _artex_list(self):
        try:
            from artex_engine import list_sessions
            r = list_sessions()
            sessions = (r or {}).get("sessions") or []
            self._artex_log("── نشست‌ها (%d) ──" % len(sessions))
            for s in sessions[:25]:
                if isinstance(s, dict):
                    self._artex_log(
                        "  %s | %s | %s | exec=%s"
                        % (s.get("session_id"), s.get("status"), s.get("goal"), s.get("executed_count"))
                    )
        except Exception as e:
            self._artex_log("خطا list: " + str(e))

    def _artex_kill(self):
        if messagebox and not messagebox.askyesno("Kill", "همه نشست‌های در حال اجرا قطع شوند؟"):
            return
        try:
            from artex_engine import kill_all
            r = kill_all()
            self._artex_log("☠ Kill: " + json.dumps(r, ensure_ascii=False)[:500])
            self._set_metrics(status="killed")
            self._artex_cancel_poll()
        except Exception as e:
            self._artex_log("خطا kill: " + str(e))
