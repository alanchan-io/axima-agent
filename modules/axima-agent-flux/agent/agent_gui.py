# -*- coding: utf-8 -*-
"""Axima Agent 现代图形界面 / Modern Axima Agent GUI

基于 tkinter 标准库的零依赖桌面界面，风格参考 Claude Desktop / Codex CLI / DSH Desktop。
A dependency-free tkinter desktop UI inspired by Claude Desktop / Codex CLI / DSH Desktop.

布局 / Layout:
  - 左侧边栏：应用名、三个独立 Agent、会话列表、新对话 / Sidebar: brand, 3 agents, sessions, new chat
  - 顶部工具栏：当前 Agent / 模型 / 后端状态、字符统计、设置入口 / Toolbar: model, backend, stats, settings
  - 主对话区：气泡消息、时间戳、可折叠工具卡片、简易 Markdown / Chat: bubbles, tool cards, markdown
  - 底部输入区：多行输入、Ctrl+Enter 发送、停止按钮 / Composer: multiline input, Ctrl+Enter, stop
  - 设置页：后端、API、阈值、多 Agent、MCP JSON / Settings: backend, API, threshold, multi-agent, MCP

线程模型 / Threading:
  worker 在后台线程运行模型与工具调用，结果通过 queue.Queue 传递；
  UI 更新全部在主线程由 poll_queue() 通过 after() 完成，保证线程安全。
  The worker runs model/tool calls in a background thread and pushes results to a
  queue; all UI updates happen on the main thread via poll_queue() + after().

启动 / Launch:
  py agent/offline_agent.py --gui
  py agent/offline_agent.py --gui --scenario daily --model qwen3.5:4b
  py agents/run.py coding --gui
"""
import json
import os
import queue
import re
import sys
import threading
from datetime import datetime

import tkinter as tk
from tkinter import ttk

from config import load_config, save_config, get_model
from model_provider import chat as provider_chat, test_connection
from offline_agent import (compress_history, history_chars, parse_tool_call,
                           run_tool, COMPRESS_THRESHOLD,
                           build_mcp_manager, mcp_tool_names)
from scenarios import get_scenario, list_scenarios
from session_manager import SessionManager
from mcp_client import MCPManager

# ---------------------------------------------------------------------------
# 主题与字体 / Theme and fonts
# ---------------------------------------------------------------------------
BG = "#1a1a1a"          # 主背景 / main background
BG_SIDE = "#202020"     # 侧边栏 / sidebar
BG_PANEL = "#252526"    # 工具栏 / 输入区 / toolbar and composer
BUBBLE_USER = "#354457" # 用户气泡（相对浅色）/ user bubble (lighter)
BUBBLE_AGENT = "#262626"# Agent 气泡（深色）/ agent bubble (darker)
TOOL_BG = "#2b2b2b"     # 工具卡片 / tool card
CODE_BG = "#141414"     # 代码块 / code block
FG_TEXT = "#e8e8e8"     # 主文字 / primary text
FG_MUTED = "#9a9a9a"    # 次要文字 / secondary text
ACCENT = "#d97757"      # 强调色（Claude 橙）/ accent (Claude terracotta)
ACCENT_DIM = "#5a3a2e"  # 强调色暗调 / dimmed accent
OK_COLOR = "#7ec8a0"    # 成功 / success
ERR_COLOR = "#e07a7a"   # 错误 / error

FONT_UI = ("Microsoft YaHei", 10)
FONT_BOLD = ("Microsoft YaHei", 10, "bold")
FONT_SMALL = ("Microsoft YaHei", 9)
FONT_TITLE = ("Microsoft YaHei", 13, "bold")
FONT_MONO = ("Consolas", 10)

# 需要用户确认的高风险工具 / High-risk tools requiring user confirmation
RISKY_TOOLS = {"write_file", "append_file", "run_cmd", "web_api"}

# Agent 侧边栏图标 / Sidebar agent icons
AGENT_ICONS = {"daily": "●", "coding": "◆", "office": "▤"}

VERSION = "v3.0"


def _load_agent_config(key):
    """从 agents/loader.py 加载完整独立 Agent 定义，失败返回 None。
    Load a full independent agent definition via agents/loader.py; None on failure.

    独立 Agent 的 system_prompt 由身份 + workflow.md + rules.md 组装，
    比 scenarios.get_scenario() 的简单提示词更完整。
    An independent agent's system_prompt assembles identity + workflow + rules,
    which is richer than the plain prompt from scenarios.get_scenario().
    """
    try:
        root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
        agents_dir = os.path.join(root, "agents")
        if agents_dir not in sys.path:
            sys.path.insert(0, agents_dir)
        from loader import load_agent
        return load_agent(key)
    except Exception:
        return None


class AgentGUI:
    """Axima Agent 主窗口 / Main Axima Agent window."""

    def __init__(self, root, model="qwen3.5:4b", scenario="coding", agent_cfg=None,
                 session_base_dir=None, mcp_config=None):
        """构造界面 / Build the GUI.

        Args:
            root: tkinter 根窗口 / tkinter root window.
            model: 命令行模型覆盖 / CLI model override.
            scenario: 场景键（daily/coding/office）/ scenario key.
            agent_cfg: 独立 Agent 定义，优先于场景 / independent agent definition.
            session_base_dir: 会话目录注入（测试用）/ injectable session dir for tests.
            mcp_config: MCP 服务器配置注入（测试用）/ injectable MCP server configs.
        """
        self.root = root
        self.cfg = load_config()
        if model and model != "qwen3.5:4b":
            # 命令行模型覆盖 / CLI model override
            if self.cfg["backend"] == "api":
                self.cfg["api_model"] = model
            else:
                self.cfg["ollama_model"] = model

        # MCP 接入：构建管理器并把 mcp__ 工具加入允许列表 / Build MCP manager and allowlist tools
        servers = mcp_config if mcp_config is not None else self.cfg.get("mcp_servers", [])
        self.mcp_manager = build_mcp_manager({"mcp_servers": servers})
        self.mcp_tools = mcp_tool_names(self.mcp_manager)

        # 独立 Agent 定义（若提供则优先）/ independent agent definition takes priority
        if agent_cfg is None:
            agent_cfg = _load_agent_config(scenario)
        self.agent_cfg = agent_cfg
        self.scenario_key = (agent_cfg.get("id") or scenario) if agent_cfg else scenario
        if agent_cfg:
            self.system_prompt = agent_cfg["system_prompt"]
            self.allowed_tools = list(agent_cfg["tools"])
        else:
            scenario_cfg = get_scenario(scenario)
            self.system_prompt = scenario_cfg["system"]
            self.allowed_tools = list(scenario_cfg["tools"])
        if self.mcp_tools:
            self.allowed_tools = self.allowed_tools + self.mcp_tools

        self.messages = [{"role": "system", "content": self.system_prompt}]

        # 会话管理：统一格式，支持自动保存与崩溃恢复 / Session manager with unified format
        self.session_manager = SessionManager(base_dir=session_base_dir)
        self.session_entries = []
        self.msg_queue = queue.Queue()
        self.busy = False
        self.stop_flag = False
        self.compressed = False

        # 线程间确认握手 / Inter-thread confirmation handshake
        self._confirm_event = threading.Event()
        self._confirm_result = "deny"
        self._local_allow = set()
        self._init_confirm_manager()

        # 兼容旧测试与调用方的基础变量 / legacy-compatible variables
        self.scenario_var = tk.StringVar(value=self.scenario_key)
        self.status_var = tk.StringVar(value="就绪 / Ready")
        self.token_var = tk.StringVar(value="")
        self.agent_name_var = tk.StringVar(value=self._current_agent_name())
        self.model_var = tk.StringVar(value=get_model(self.cfg))
        self.backend_var_toolbar = tk.StringVar(value=self.cfg.get("backend", "ollama"))

        self.message_texts = []   # 已渲染气泡文本，用于窗口缩放 / bubble texts for resize
        self.bubble_chars = 64    # 气泡默认宽度（字符）/ default bubble width in chars
        self.session_files = []

        self.root.title("Axima Agent — 离线智能体 / Offline Agent")
        self.root.geometry("1120x760")
        self.root.minsize(880, 600)
        self.root.configure(bg=BG)
        # 关闭时结束会话并停止 MCP / Finish session and stop MCP on window close
        self.root.protocol("WM_DELETE_WINDOW", self.on_close)

        self._setup_style()
        self._build_layout()

        self._load_session_list()
        self._update_token_stats()
        self.poll_queue()

    # ------------------------------------------------------------------
    # 样式与布局 / Style and layout
    # ------------------------------------------------------------------
    def _setup_style(self):
        """配置 ttk 暗色主题 / Configure the dark ttk theme."""
        style = ttk.Style()
        try:
            style.theme_use("clam")
        except tk.TclError:
            pass
        style.configure("TFrame", background=BG)
        style.configure("TLabel", background=BG, foreground=FG_TEXT, font=FONT_UI)
        style.configure("TButton", background=BG_PANEL, foreground=FG_TEXT,
                        font=FONT_UI, borderwidth=1, padding=(8, 4))
        style.map("TButton",
                  background=[("active", ACCENT_DIM), ("disabled", "#2a2a2a")],
                  foreground=[("disabled", "#666666")])
        style.configure("TNotebook", background=BG, borderwidth=0, tabmargins=(4, 4, 0, 0))
        style.configure("TNotebook.Tab", background=BG_PANEL, foreground=FG_MUTED,
                        font=FONT_UI, padding=(14, 7), borderwidth=0)
        style.map("TNotebook.Tab",
                  background=[("selected", BG)],
                  foreground=[("selected", ACCENT)])
        style.configure("TEntry", fieldbackground=BG_PANEL, foreground=FG_TEXT,
                        insertcolor=FG_TEXT, borderwidth=1)
        style.configure("TCombobox", fieldbackground=BG_PANEL, foreground=FG_TEXT,
                        background=BG_PANEL, borderwidth=1)
        style.configure("TCheckbutton", background=BG, foreground=FG_TEXT, font=FONT_UI)
        style.configure("Vertical.TScrollbar", background=BG_PANEL, troughcolor=BG,
                        borderwidth=0, arrowcolor=FG_MUTED)

    def _build_layout(self):
        """搭建侧边栏 + 主区域的整体布局 / Build sidebar and main area."""
        # 左侧边栏 / left sidebar
        sidebar = tk.Frame(self.root, bg=BG_SIDE, width=220)
        sidebar.pack(side=tk.LEFT, fill=tk.Y)
        sidebar.pack_propagate(False)

        self._build_sidebar(sidebar)

        # 右侧主区域 / right main area
        main = tk.Frame(self.root, bg=BG)
        main.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
        self._build_toolbar(main)

        self.notebook = ttk.Notebook(main)
        self.notebook.pack(fill=tk.BOTH, expand=True, padx=8, pady=(0, 8))

        self.chat_frame = tk.Frame(self.notebook, bg=BG)
        self.settings_frame = tk.Frame(self.notebook, bg=BG)
        self.notebook.add(self.chat_frame, text="对话 / Chat")
        self.notebook.add(self.settings_frame, text="设置 / Settings")

        self._build_chat_tab()
        self._build_settings_tab()

    def _build_sidebar(self, parent):
        """构建左侧边栏：品牌、Agent、会话、新对话 / Build sidebar: brand, agents, sessions, new chat."""
        brand = tk.Frame(parent, bg=BG_SIDE)
        brand.pack(fill=tk.X, padx=14, pady=(16, 12))
        tk.Label(brand, text="Axima Agent", bg=BG_SIDE, fg=FG_TEXT,
                 font=FONT_TITLE, anchor="w").pack(fill=tk.X)
        tk.Label(brand, text="可验证上下文压缩智能体 / Verifiable context compression " + VERSION,
                 bg=BG_SIDE, fg=FG_MUTED, font=FONT_SMALL, anchor="w",
                 wraplength=190, justify=tk.LEFT).pack(fill=tk.X, pady=(2, 0))

        # Agent 列表 / agent list
        tk.Label(parent, text="智能体 / AGENTS", bg=BG_SIDE, fg=FG_MUTED,
                 font=FONT_SMALL, anchor="w").pack(fill=tk.X, padx=14, pady=(4, 4))
        self.agent_buttons = {}
        for key, name, description in list_scenarios():
            icon = AGENT_ICONS.get(key, "●")
            btn = tk.Button(
                parent, text=" %s  %s\n    %s" % (icon, name, description),
                bg=BG_PANEL, fg=FG_TEXT, activebackground=ACCENT_DIM,
                activeforeground=FG_TEXT, relief=tk.FLAT, bd=0,
                anchor="w", justify=tk.LEFT, font=FONT_SMALL,
                wraplength=190, command=lambda k=key: self.switch_agent(k),
            )
            btn.pack(fill=tk.X, padx=8, pady=2)
            btn.bind("<MouseWheel>", self._on_mousewheel)
            self.agent_buttons[key] = btn

        # 会话列表 / session list
        tk.Label(parent, text="会话 / SESSIONS", bg=BG_SIDE, fg=FG_MUTED,
                 font=FONT_SMALL, anchor="w").pack(fill=tk.X, padx=14, pady=(14, 4))
        list_frame = tk.Frame(parent, bg=BG_SIDE)
        list_frame.pack(fill=tk.BOTH, expand=True, padx=8, pady=2)
        self.session_listbox = tk.Listbox(
            list_frame, bg=BG_PANEL, fg=FG_TEXT, selectbackground=ACCENT_DIM,
            selectforeground=FG_TEXT, font=FONT_SMALL, relief=tk.FLAT,
            bd=0, highlightthickness=0, activestyle="none")
        self.session_listbox.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
        session_scroll = ttk.Scrollbar(list_frame, orient=tk.VERTICAL,
                                       command=self.session_listbox.yview)
        session_scroll.pack(side=tk.RIGHT, fill=tk.Y)
        self.session_listbox.config(yscrollcommand=session_scroll.set)
        self.session_listbox.bind("<<ListboxSelect>>", self.on_session_select)
        self.session_listbox.bind("<MouseWheel>", self._on_mousewheel)

        # 底部按钮 / bottom buttons
        bottom = tk.Frame(parent, bg=BG_SIDE)
        bottom.pack(fill=tk.X, padx=8, pady=(6, 14))
        tk.Button(bottom, text="保存会话 / Save", bg=BG_PANEL, fg=FG_MUTED,
                  activebackground=ACCENT_DIM, activeforeground=FG_TEXT,
                  relief=tk.FLAT, bd=0, font=FONT_SMALL,
                  command=self.save_session).pack(fill=tk.X, pady=2)
        self.new_chat_btn = tk.Button(
            bottom, text="＋  新对话 / New Chat", bg=ACCENT_DIM, fg=FG_TEXT,
            activebackground=ACCENT, activeforeground="#1a1a1a",
            relief=tk.FLAT, bd=0, font=FONT_SMALL,
            command=self.new_chat)
        self.new_chat_btn.pack(fill=tk.X, pady=2)

    def _build_toolbar(self, parent):
        """构建顶部工具栏 / Build the top toolbar."""
        toolbar = tk.Frame(parent, bg=BG_PANEL)
        toolbar.pack(fill=tk.X, padx=8, pady=8)

        tk.Label(toolbar, textvariable=self.agent_name_var, bg=BG_PANEL,
                 fg=ACCENT, font=FONT_BOLD).pack(side=tk.LEFT, padx=(12, 8), pady=8)
        tk.Label(toolbar, textvariable=self.model_var, bg=BG_PANEL,
                 fg=FG_TEXT, font=FONT_SMALL).pack(side=tk.LEFT, padx=4)
        tk.Label(toolbar, text="·", bg=BG_PANEL, fg=FG_MUTED,
                 font=FONT_SMALL).pack(side=tk.LEFT)
        tk.Label(toolbar, textvariable=self.backend_var_toolbar, bg=BG_PANEL,
                 fg=FG_MUTED, font=FONT_SMALL).pack(side=tk.LEFT, padx=4)

        tk.Label(toolbar, textvariable=self.token_var, bg=BG_PANEL,
                 fg=FG_MUTED, font=FONT_SMALL).pack(side=tk.LEFT, padx=16)

        tk.Label(toolbar, textvariable=self.status_var, bg=BG_PANEL,
                 fg=OK_COLOR, font=FONT_SMALL).pack(side=tk.RIGHT, padx=8)
        ttk.Button(toolbar, text="设置 / Settings",
                   command=self.open_settings).pack(side=tk.RIGHT, padx=6, pady=6)

    def _build_chat_tab(self):
        """构建对话页：消息画布与输入区 / Build the chat tab: canvas and composer."""
        canvas_area = tk.Frame(self.chat_frame, bg=BG)
        canvas_area.pack(fill=tk.BOTH, expand=True, padx=8, pady=(8, 2))

        self.chat_canvas = tk.Canvas(canvas_area, bg=BG, highlightthickness=0, bd=0)
        self.chat_scrollbar = ttk.Scrollbar(canvas_area, orient=tk.VERTICAL,
                                            command=self.chat_canvas.yview)
        self.chat_canvas.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
        self.chat_scrollbar.pack(side=tk.RIGHT, fill=tk.Y)
        self.chat_canvas.configure(yscrollcommand=self.chat_scrollbar.set)

        self.chat_inner = tk.Frame(self.chat_canvas, bg=BG)
        self.canvas_window = self.chat_canvas.create_window(
            (0, 0), window=self.chat_inner, anchor="nw")
        self.chat_inner.bind("<Configure>", self._on_inner_configure)
        self.chat_canvas.bind("<Configure>", self._on_canvas_configure)
        self.chat_canvas.bind("<MouseWheel>", self._on_mousewheel)
        self.chat_canvas.bind("<Button-4>", self._on_mousewheel)
        self.chat_canvas.bind("<Button-5>", self._on_mousewheel)

        composer = tk.Frame(self.chat_frame, bg=BG_PANEL)
        composer.pack(fill=tk.X, padx=8, pady=(2, 8))

        row = tk.Frame(composer, bg=BG_PANEL)
        row.pack(fill=tk.X, padx=8, pady=(8, 2))
        self.input = tk.Text(row, height=3, font=FONT_UI, bg=BG, fg=FG_TEXT,
                             insertbackground=FG_TEXT, relief=tk.FLAT, bd=1,
                             wrap=tk.WORD, highlightthickness=1,
                             highlightbackground="#3a3a3a")
        self.input.pack(side=tk.LEFT, fill=tk.BOTH, expand=True, padx=(0, 8))
        self.input.bind("<Control-Return>", lambda event: self.send())
        # Enter 保持换行 / Enter keeps its default newline behavior

        btn_col = tk.Frame(row, bg=BG_PANEL)
        btn_col.pack(side=tk.RIGHT, fill=tk.Y)
        self.send_btn = ttk.Button(btn_col, text="发送 / Send", command=self.send)
        self.send_btn.pack(fill=tk.X, pady=(0, 4), ipady=4)
        self.stop_btn = ttk.Button(btn_col, text="停止 / Stop",
                                   command=self.stop_requested, state=tk.DISABLED)
        self.stop_btn.pack(fill=tk.X, ipady=4)

        tk.Label(composer, text="Ctrl+Enter 发送 / 发送中断 · Enter 换行 / newline",
                 bg=BG_PANEL, fg=FG_MUTED, font=FONT_SMALL,
                 anchor="w").pack(fill=tk.X, padx=10, pady=(0, 6))

        self._add_bubble("sys", "场景 / Scenario: %s\n输入消息开始对话 / Type a message to begin."
                         % get_scenario(self.scenario_key)["name"])

    def _build_settings_tab(self):
        """构建设置页 / Build the settings tab."""
        canvas = tk.Canvas(self.settings_frame, bg=BG, highlightthickness=0, bd=0)
        scrollbar = ttk.Scrollbar(self.settings_frame, orient=tk.VERTICAL,
                                  command=canvas.yview)
        canvas.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
        scrollbar.pack(side=tk.RIGHT, fill=tk.Y)
        canvas.configure(yscrollcommand=scrollbar.set)
        f = tk.Frame(canvas, bg=BG)
        canvas.create_window((0, 0), window=f, anchor="nw")
        f.bind("<Configure>", lambda e: canvas.configure(scrollregion=canvas.bbox("all")))
        canvas.bind("<MouseWheel>", self._on_mousewheel)

        tk.Label(f, text="设置 / Settings", bg=BG, fg=ACCENT,
                 font=FONT_TITLE).grid(row=0, column=0, columnspan=2, sticky="w", pady=(8, 14))

        rows = [
            ("后端 / Backend", "backend_var", ("ollama", "api")),
            ("Ollama 模型 / Model", "ollama_model_var", None),
            ("API 地址 / API base", "api_base_var", None),
            ("API Key", "api_key_var", None),
            ("API 模型 / API model", "api_model_var", None),
            ("网站 / Website", "website_var", None),
        ]
        defaults = {
            "backend_var": self.cfg.get("backend", "ollama"),
            "ollama_model_var": self.cfg.get("ollama_model", "qwen3.5:4b"),
            "api_base_var": self.cfg.get("api_base_url", ""),
            "api_key_var": self.cfg.get("api_key", ""),
            "api_model_var": self.cfg.get("api_model", ""),
            "website_var": self.cfg.get("website", ""),
        }
        for i, (label, attr, values) in enumerate(rows, start=1):
            tk.Label(f, text=label, bg=BG, fg=FG_TEXT,
                     font=FONT_UI).grid(row=i, column=0, sticky="w", padx=(8, 12), pady=4)
            var = tk.StringVar(value=defaults[attr])
            setattr(self, attr, var)
            if values:
                widget = ttk.Combobox(f, textvariable=var, values=list(values),
                                      state="readonly", width=46)
            elif attr == "api_key_var":
                widget = ttk.Entry(f, textvariable=var, width=48, show="*")
            else:
                widget = ttk.Entry(f, textvariable=var, width=48)
            widget.grid(row=i, column=1, sticky="w", pady=4)

        # 压缩阈值 / compression threshold
        tk.Label(f, text="压缩阈值 / Compress threshold", bg=BG, fg=FG_TEXT,
                 font=FONT_UI).grid(row=7, column=0, sticky="w", padx=(8, 12), pady=4)
        self.compress_var = tk.StringVar(
            value=str(self.cfg.get("compress_threshold", COMPRESS_THRESHOLD)))
        ttk.Entry(f, textvariable=self.compress_var, width=48).grid(
            row=7, column=1, sticky="w", pady=4)

        # 多 Agent 开关 / multi-agent toggle
        tk.Label(f, text="多 Agent / Multi-agent", bg=BG, fg=FG_TEXT,
                 font=FONT_UI).grid(row=8, column=0, sticky="w", padx=(8, 12), pady=4)
        # multi_var 在对话与设置间共享 / multi_var is shared between tabs
        if not hasattr(self, "multi_var"):
            self.multi_var = tk.BooleanVar(value=self.cfg.get("multi_agent", False))
        ttk.Checkbutton(f, text="启用多智能体协作 / Enable collaboration",
                        variable=self.multi_var,
                        command=self.on_multi_toggle).grid(row=8, column=1, sticky="w", pady=4)

        # MCP 服务器 JSON / MCP server JSON
        tk.Label(f, text="MCP 服务器 (JSON) / MCP servers", bg=BG, fg=FG_TEXT,
                 font=FONT_UI).grid(row=9, column=0, sticky="nw", padx=(8, 12), pady=4)
        self.mcp_text = tk.Text(f, height=7, width=52, font=FONT_MONO, bg=BG,
                                fg=FG_TEXT, insertbackground=FG_TEXT, relief=tk.FLAT,
                                bd=1, highlightthickness=1, highlightbackground="#3a3a3a")
        self.mcp_text.insert("1.0", json.dumps(self.cfg.get("mcp_servers", []),
                                               ensure_ascii=False, indent=2))
        self.mcp_text.grid(row=9, column=1, sticky="w", pady=4)

        btn_frame = tk.Frame(f, bg=BG)
        btn_frame.grid(row=10, column=0, columnspan=2, sticky="w", padx=8, pady=14)
        ttk.Button(btn_frame, text="保存 / Save", command=self.save_settings).pack(
            side=tk.LEFT, padx=4)
        ttk.Button(btn_frame, text="测试连接 / Test", command=self.test_connection).pack(
            side=tk.LEFT, padx=4)

        self.settings_status = tk.StringVar(value="")
        self.settings_status_label = tk.Label(
            f, textvariable=self.settings_status, bg=BG, fg=OK_COLOR,
            font=FONT_SMALL)
        self.settings_status_label.grid(row=11, column=0, columnspan=2,
                                        sticky="w", padx=8, pady=(0, 20))

    # ------------------------------------------------------------------
    # 主题辅助 / Helpers for theming, bubbles and markdown
    # ------------------------------------------------------------------
    def _on_inner_configure(self, event):
        """消息容器尺寸变化时更新滚动区域 / Update scroll region on inner resize."""
        self.chat_canvas.configure(scrollregion=self.chat_canvas.bbox("all"))

    def _on_canvas_configure(self, event):
        """画布缩放时调整内容宽度与气泡宽度 / Resize content and bubbles."""
        self.chat_canvas.itemconfig(self.canvas_window, width=event.width)
        self.bubble_chars = max(24, int((event.width - 48) / 7))
        for text in self.message_texts:
            try:
                text.config(width=self.bubble_chars)
                self._autoheight(text)
            except tk.TclError:
                pass

    def _on_mousewheel(self, event):
        """滚轮滚动消息区 / Scroll the chat area with the mouse wheel."""
        num = getattr(event, "num", None)
        if num in (4, 5):
            self.chat_canvas.yview_scroll(-1 if num == 4 else 1, "units")
        else:
            delta = getattr(event, "delta", 0)
            if delta:
                self.chat_canvas.yview_scroll(int(-1 * (delta / 120)), "units")
        return "break"

    def _bind_scroll(self, widget):
        """为子控件绑定滚轮滚动 / Bind mouse-wheel scrolling to a child widget."""
        widget.bind("<MouseWheel>", self._on_mousewheel)
        widget.bind("<Button-4>", self._on_mousewheel)
        widget.bind("<Button-5>", self._on_mousewheel)

    @staticmethod
    def _autoheight(widget):
        """按显示行数自动调整 Text 高度 / Auto-size a Text widget to its display lines."""
        try:
            lines = widget.count("1.0", "end", "displaylines")[0]
        except Exception:
            lines = int(widget.index("end-1c").split(".")[0])
        widget.config(height=max(1, lines))

    def _configure_markdown_tags(self, widget):
        """定义 Markdown 文本标签样式 / Define markdown text tag styles."""
        widget.tag_config("h1", font=("Microsoft YaHei", 14, "bold"),
                          foreground=ACCENT, spacing1=6, spacing3=4)
        widget.tag_config("h2", font=("Microsoft YaHei", 12, "bold"),
                          foreground=ACCENT, spacing1=5, spacing3=3)
        widget.tag_config("h3", font=FONT_BOLD, foreground=FG_TEXT,
                          spacing1=4, spacing3=2)
        widget.tag_config("bold", font=FONT_BOLD, foreground=FG_TEXT)
        widget.tag_config("list", foreground=FG_TEXT, lmargin1=14, lmargin2=14)
        widget.tag_config("quote", foreground=FG_MUTED, lmargin1=14, lmargin2=14)
        widget.tag_config("code", font=FONT_MONO, background=CODE_BG,
                          foreground="#a9d5a9", lmargin1=10, lmargin2=10,
                          spacing1=2, spacing3=2)
        widget.tag_config("code_inline", font=FONT_MONO, background=CODE_BG,
                          foreground="#e5b567")

    def _insert_inline(self, widget, segment, tags=()):
        """插入带行内 Markdown（粗体 / 行内代码）的文本 / Insert inline markdown."""
        pattern = re.compile(r"(\*\*.+?\*\*|`[^`]+`)")
        pos = 0
        for match in pattern.finditer(segment):
            if match.start() > pos:
                widget.insert("end", segment[pos:match.start()], tags)
            token = match.group(0)
            if token.startswith("**"):
                widget.insert("end", token[2:-2], tags + ("bold",))
            else:
                widget.insert("end", token[1:-1], tags + ("code_inline",))
            pos = match.end()
        if pos < len(segment):
            widget.insert("end", segment[pos:], tags)

    def _render_markdown(self, widget, content):
        """将简易 Markdown 渲染到 Text 控件 / Render lightweight markdown into a Text."""
        widget.config(state=tk.NORMAL)
        widget.delete("1.0", "end")
        lines = (content or "").replace("\r\n", "\n").split("\n")
        in_code = False
        for line in lines:
            stripped = line.strip()
            if stripped.startswith("```"):
                in_code = not in_code
                continue
            if in_code:
                widget.insert("end", line + "\n", ("code",))
                continue
            heading = re.match(r"^(#{1,3})\s+(.*)$", line)
            if heading:
                self._insert_inline(widget, heading.group(2),
                                    ("h%d" % len(heading.group(1)),))
                widget.insert("end", "\n")
                continue
            if re.match(r"^\s*[-*+]\s+", line) or re.match(r"^\s*\d+\.\s+", line):
                self._insert_inline(widget, line, ("list",))
                widget.insert("end", "\n")
                continue
            if stripped.startswith(">"):
                self._insert_inline(widget, line, ("quote",))
                widget.insert("end", "\n")
                continue
            self._insert_inline(widget, line)
            widget.insert("end", "\n")
        widget.config(state=tk.DISABLED)
        self._autoheight(widget)

    def _add_bubble(self, role, content, timestamp=None):
        """添加一条气泡消息 / Add a chat bubble message."""
        ts = timestamp or datetime.now().strftime("%H:%M:%S")
        container = tk.Frame(self.chat_inner, bg=BG)
        container.pack(fill=tk.X, padx=8, pady=4)

        if role == "sys":
            label = tk.Label(container, text=(content or "").strip(), bg=BG,
                             fg=FG_MUTED, font=FONT_SMALL, wraplength=720,
                             justify=tk.CENTER)
            label.pack(anchor="center", pady=2)
            self._bind_scroll(label)
        else:
            is_user = role == "user"
            bubble_bg = BUBBLE_USER if is_user else BUBBLE_AGENT
            bubble = tk.Frame(container, bg=bubble_bg, padx=10, pady=7,
                              highlightbackground="#3a3a3a", highlightthickness=1)
            bubble.pack(side=tk.RIGHT if is_user else tk.LEFT, anchor="n", padx=4)

            text = tk.Text(bubble, wrap="word", width=self.bubble_chars, height=1,
                           bg=bubble_bg, fg=FG_TEXT, font=FONT_UI, bd=0,
                           highlightthickness=0, insertbackground=FG_TEXT)
            self._configure_markdown_tags(text)
            self._render_markdown(text, content)
            text.pack(fill=tk.BOTH)
            self.message_texts.append(text)
            self._bind_scroll(text)

            meta = tk.Label(bubble,
                            text=("你 / You" if is_user else "Agent") + "  ·  " + ts,
                            bg=bubble_bg, fg=FG_MUTED, font=FONT_SMALL)
            meta.pack(side=tk.BOTTOM, anchor="e" if is_user else "w", pady=(4, 0))
            self._bind_scroll(meta)

        self._scroll_to_bottom()

    def _add_tool_card(self, name, preview, detail):
        """添加可折叠的工具调用卡片 / Add a collapsible tool-call card."""
        card = tk.Frame(self.chat_inner, bg=TOOL_BG,
                        highlightbackground="#3a3a3a", highlightthickness=1)
        card.pack(fill=tk.X, padx=40, pady=3, anchor="w")
        state = {"open": False}
        detail_frame = tk.Frame(card, bg=TOOL_BG)

        detail_text = tk.Text(detail_frame, wrap="word", height=6, bg=CODE_BG,
                              fg=FG_MUTED, font=FONT_MONO, bd=0,
                              highlightthickness=0)
        detail_text.insert("1.0", detail or "")
        detail_text.config(state=tk.DISABLED)
        detail_text.pack(fill=tk.X, padx=8, pady=(0, 8))
        self._bind_scroll(detail_text)

        def toggle():
            """展开 / 折叠详情 / Expand or collapse the detail."""
            state["open"] = not state["open"]
            arrow = "▾" if state["open"] else "▸"
            header.config(text="  %s  %s  ·  %s" % (arrow, name, preview))
            if state["open"]:
                detail_frame.pack(fill=tk.X)
            else:
                detail_frame.pack_forget()
            self._scroll_to_bottom()

        header = tk.Button(card, text="", bg=TOOL_BG, fg=ACCENT,
                           activebackground=ACCENT_DIM, activeforeground=FG_TEXT,
                           relief=tk.FLAT, bd=0, anchor="w", justify=tk.LEFT,
                           font=FONT_SMALL, command=toggle)
        header.pack(fill=tk.X, pady=2)
        self._bind_scroll(header)
        toggle()

    def clear_chat(self):
        """清空消息画布 / Clear the chat canvas."""
        for child in list(self.chat_inner.winfo_children()):
            child.destroy()
        self.message_texts = []
        self.chat_canvas.yview_moveto(0)

    def _render_messages(self):
        """从 self.messages 重绘全部消息 / Redraw all messages from self.messages."""
        self.clear_chat()
        self._add_bubble("sys", "场景 / Scenario: %s" % get_scenario(self.scenario_key)["name"])
        for message in self.messages:
            role = message.get("role")
            if role == "system":
                continue
            self._add_bubble("user" if role == "user" else "agent",
                             message.get("content", ""))

    def _scroll_to_bottom(self):
        """自动滚动到底部 / Auto-scroll to the bottom."""
        try:
            self.root.update_idletasks()
            self.chat_canvas.yview_moveto(1.0)
        except tk.TclError:
            pass

    def append_text(self, text):
        """兼容旧接口的纯文本追加 / Plain-text append for backward compatibility."""
        self._add_bubble("sys", text)

    # ------------------------------------------------------------------
    # 会话 / Sessions
    # ------------------------------------------------------------------
    def _session_dir(self):
        """返回会话目录（兼容旧接口）/ Return the sessions directory (legacy-compatible)."""
        return self.session_manager.base_dir

    def _load_session_list(self):
        """从 SessionManager 加载会话列表 / Load the session list from SessionManager."""
        sessions = self.session_manager.list_sessions()
        self.session_entries = sessions
        self.session_files = [os.path.basename(s["path"]) for s in sessions]
        self.session_listbox.delete(0, tk.END)
        for item in sessions:
            self.session_listbox.insert(tk.END, item["name"])

    def _load_session(self, name):
        """通过 SessionManager 加载会话消息 / Load session messages via SessionManager."""
        data = self.session_manager.load(name)
        if not data:
            return None
        messages = list(data.get("messages", []))
        if not messages or messages[0].get("role") != "system":
            messages = [{"role": "system", "content": self.system_prompt}] + messages
        return messages

    def on_session_select(self, event):
        """点击会话条目时加载该会话 / Load the selected session."""
        if self.busy:
            return
        selection = self.session_listbox.curselection()
        if not selection:
            return
        index = selection[0]
        sessions = getattr(self, "session_entries", [])
        if index >= len(sessions):
            return
        try:
            messages = self._load_session(sessions[index]["name"])
            if not messages:
                return
            self.messages = messages
            self.compressed = False
            self._render_messages()
            self.status_var.set("已加载会话 / Session loaded")
        except Exception as error:
            self._add_bubble("sys", "[加载失败 / Load failed] %s\n" % error)

    def _session_meta(self, interrupted=True):
        """构造会话元数据 / Build session metadata for auto-save."""
        return {
            "scenario": self.scenario_key,
            "model": get_model(self.cfg),
            "backend": self.cfg.get("backend", "ollama"),
            "tools": list(self.allowed_tools),
            "interrupted": interrupted,
        }

    def _save_session(self, name=None):
        """通过 SessionManager 保存具名会话 / Save a named session via SessionManager."""
        name = name or datetime.now().strftime("%Y%m%d-%H%M%S")
        return self.session_manager.save(name, self.messages, self._session_meta(False))

    def _auto_save(self):
        """每轮对话后自动保存，标记进行中 / Auto-save each turn, marking it in progress."""
        try:
            return self.session_manager.auto_save(self.messages, self._session_meta(True))
        except Exception:
            return None

    def recover_session(self):
        """恢复最近未正常结束的会话 / Recover the most recent interrupted session."""
        data = self.session_manager.recover_latest()
        if not data:
            return False
        messages = list(data.get("messages", []))
        if not messages or messages[0].get("role") != "system":
            messages = [{"role": "system", "content": self.system_prompt}] + messages
        self.messages = messages
        self.compressed = False
        self._render_messages()
        self.status_var.set("已恢复会话 / Session recovered")
        return True

    def save_session(self):
        """保存当前会话 / Save the current session."""
        try:
            path = self._save_session()
            self._load_session_list()
            self._add_bubble("sys", "[会话已保存 / Session saved] %s\n"
                             % os.path.basename(path))
        except Exception as error:
            self._add_bubble("sys", "[保存失败 / Save failed] %s\n" % error)

    def on_close(self):
        """窗口关闭：结束会话并停止 MCP 服务器 / Finish session and stop MCP on close."""
        try:
            self.session_manager.finish()
        except Exception:
            pass
        if self.mcp_manager:
            try:
                self.mcp_manager.stop_all()
            except Exception:
                pass
        self.root.destroy()

    def new_chat(self):
        """开始新对话 / Start a new chat."""
        if self.busy:
            return
        self.messages = [{"role": "system", "content": self.system_prompt}]
        self.compressed = False
        self.clear_chat()
        self._add_bubble("sys", "新对话已开始 / New chat started. "
                         "场景 / Scenario: %s" % get_scenario(self.scenario_key)["name"])
        self.status_var.set("就绪 / Ready")

    # ------------------------------------------------------------------
    # 场景 / Agent 切换 / Scenario and agent switching
    # ------------------------------------------------------------------
    def _current_agent_name(self):
        """返回当前 Agent 显示名 / Return the current agent display name."""
        if self.agent_cfg and self.agent_cfg.get("name"):
            return self.agent_cfg["name"]
        return get_scenario(self.scenario_key)["name"]

    def _highlight_agent(self):
        """高亮当前 Agent 按钮 / Highlight the active agent button."""
        for key, button in self.agent_buttons.items():
            active = key == self.scenario_key
            button.config(bg=ACCENT_DIM if active else BG_PANEL,
                          fg=FG_TEXT if active else FG_MUTED)

    def switch_agent(self, key):
        """点击侧边栏 Agent / Click a sidebar agent."""
        self.scenario_var.set(key)
        self.on_scenario_change(None)

    def on_scenario_change(self, event):
        """切换场景并更新提示词、工具与 Agent / Switch scenario and update prompt/tools.

        切换时重新加载完整独立 Agent（含 workflow/rules），
        保留 agent_cfg 不被清空，避免丢掉独立工作流。
        Reload the full independent agent (workflow/rules) on switch and keep
        agent_cfg populated so the workflow is not lost.
        """
        valid_keys = [k for k, _, _ in list_scenarios()]
        key = self.scenario_var.get()
        if key not in valid_keys:
            key = "coding"
            self.scenario_var.set(key)
        agent_cfg = _load_agent_config(key)
        self.scenario_key = key
        if agent_cfg:
            self.agent_cfg = agent_cfg
            self.system_prompt = agent_cfg["system_prompt"]
            self.allowed_tools = list(agent_cfg["tools"])
            name = agent_cfg.get("name") or get_scenario(key)["name"]
        else:
            self.agent_cfg = None
            scenario_cfg = get_scenario(key)
            self.system_prompt = scenario_cfg["system"]
            self.allowed_tools = list(scenario_cfg["tools"])
            name = scenario_cfg["name"]
        if self.mcp_tools:
            self.allowed_tools = self.allowed_tools + self.mcp_tools
        if self.messages and self.messages[0].get("role") == "system":
            self.messages[0] = {"role": "system", "content": self.system_prompt}
        self.agent_name_var.set(name)
        self._highlight_agent()
        self.append_text("\n[场景已切换 / Scenario switched] %s\n" % name)

    # ------------------------------------------------------------------
    # 设置 / Settings
    # ------------------------------------------------------------------
    def open_settings(self):
        """切换到设置页 / Switch to the settings tab."""
        self.notebook.select(self.settings_frame)

    def save_settings(self):
        """保存设置 / Save settings."""
        self.cfg["backend"] = self.backend_var.get()
        self.cfg["ollama_model"] = self.ollama_model_var.get()
        self.cfg["api_base_url"] = self.api_base_var.get()
        self.cfg["api_key"] = self.api_key_var.get()
        self.cfg["api_model"] = self.api_model_var.get()
        self.cfg["website"] = self.website_var.get()
        self.cfg["multi_agent"] = self.multi_var.get()
        try:
            self.cfg["compress_threshold"] = int(self.compress_var.get())
        except ValueError:
            pass
        raw_mcp = self.mcp_text.get("1.0", tk.END).strip()
        if raw_mcp:
            try:
                self.cfg["mcp_servers"] = json.loads(raw_mcp)
            except ValueError:
                self.settings_status.set("MCP JSON 无效 / Invalid MCP JSON")
                return
        else:
            self.cfg["mcp_servers"] = []
        save_config(self.cfg)
        self.model_var.set(get_model(self.cfg))
        self.backend_var_toolbar.set(self.cfg["backend"])
        self.settings_status.set("已保存 / Saved")

    def test_connection(self):
        """保存并测试后端连接 / Save and test backend connectivity."""
        self.save_settings()
        if "无效" in self.settings_status.get() or "Invalid" in self.settings_status.get():
            return
        ok, message = test_connection(self.cfg)
        self.settings_status.set(("OK: " if ok else "FAIL: ") + message)
        self.settings_status_label.config(fg=OK_COLOR if ok else ERR_COLOR)

    def on_multi_toggle(self):
        """多 Agent 开关变化 / Multi-agent toggle changed."""
        self.cfg["multi_agent"] = self.multi_var.get()
        save_config(self.cfg)

    def _update_token_stats(self):
        """更新字符统计与压缩状态 / Update character and compression stats."""
        count = history_chars(self.messages)
        threshold = self.cfg.get("compress_threshold", COMPRESS_THRESHOLD)
        state = "已压缩 / done" if self.compressed else "未压缩 / idle"
        self.token_var.set("字符 / Chars: %d / %d  ·  压缩 / Compress: %s"
                           % (count, threshold, state))

    # ------------------------------------------------------------------
    # 权限确认 / Permission confirmation
    # ------------------------------------------------------------------
    def _init_confirm_manager(self):
        """尝试接入 axima-guard 的 ConfirmManager / Try to wire in axima-guard ConfirmManager."""
        self.confirm_manager = None
        try:
            base = os.path.dirname(os.path.dirname(os.path.dirname(
                os.path.abspath(__file__))))
            guard_dir = os.path.join(base, "axima", "axima-guard")
            if guard_dir not in sys.path:
                sys.path.insert(0, guard_dir)
            from confirm import ConfirmManager
            self.confirm_manager = ConfirmManager(prompter=self._gui_prompter)
        except Exception:
            # 未安装 axima-guard 时退化为内存白名单 / fall back to in-memory allowlist
            self.confirm_manager = None

    def _gui_prompter(self, action, detail):
        """ConfirmManager 的 GUI 提示器 / GUI prompter for ConfirmManager."""
        return self._request_confirm(action, detail)

    def _request_confirm(self, action, detail):
        """后台线程请求主线程弹窗，阻塞至用户决定 / Request dialog from worker and block."""
        self._confirm_result = "deny"
        self._confirm_event.clear()
        self.msg_queue.put(("confirm", (action, detail)))
        # 模型调用无法精确中断，弹窗等待设有上限 / bounded wait; model calls cannot be aborted precisely
        self._confirm_event.wait(timeout=300)
        return self._confirm_result

    def _confirm_tool(self, tool_name, detail):
        """工具确认：优先 ConfirmManager，否则本地白名单 / Confirm a tool via manager or local cache."""
        if self.confirm_manager is not None:
            return self.confirm_manager.confirm(tool_name, detail)
        key = tool_name + "::" + detail[:120]
        if key in self._local_allow:
            return True, "always"
        choice = self._request_confirm(tool_name, detail)
        if choice == "always":
            self._local_allow.add(key)
        return choice != "deny", choice

    def _show_confirm_dialog(self, action, detail):
        """在主线程显示模态权限弹窗 / Show the modal permission dialog on the main thread."""
        result = {"value": "deny"}
        dialog = tk.Toplevel(self.root)
        dialog.title("权限确认 / Permission Confirmation")
        dialog.configure(bg=BG_PANEL)
        dialog.transient(self.root)
        dialog.resizable(False, False)
        dialog.protocol("WM_DELETE_WINDOW", lambda: self._choose_confirm(result, dialog, "deny"))

        tk.Label(dialog, text="⚠  高风险操作确认 / Risky action", bg=BG_PANEL,
                 fg=ACCENT, font=FONT_BOLD).pack(anchor="w", padx=16, pady=(14, 6))
        tk.Label(dialog, text="操作 / Action: " + str(action), bg=BG_PANEL,
                 fg=FG_TEXT, font=FONT_UI, wraplength=380,
                 justify=tk.LEFT).pack(anchor="w", padx=16)
        tk.Label(dialog, text="详情 / Detail:\n" + str(detail)[:400], bg=BG_PANEL,
                 fg=FG_MUTED, font=FONT_SMALL, wraplength=380,
                 justify=tk.LEFT).pack(anchor="w", padx=16, pady=(6, 12))

        buttons = tk.Frame(dialog, bg=BG_PANEL)
        buttons.pack(fill=tk.X, padx=16, pady=(0, 14))
        tk.Button(buttons, text="允许一次 / Allow once", bg=ACCENT_DIM, fg=FG_TEXT,
                  activebackground=ACCENT, relief=tk.FLAT, bd=0, font=FONT_SMALL,
                  command=lambda: self._choose_confirm(result, dialog, "once")).pack(
                      side=tk.LEFT, padx=4, ipady=4)
        tk.Button(buttons, text="拒绝 / Deny", bg=BG, fg=FG_MUTED,
                  activebackground="#3a3a3a", relief=tk.FLAT, bd=0, font=FONT_SMALL,
                  command=lambda: self._choose_confirm(result, dialog, "deny")).pack(
                      side=tk.LEFT, padx=4, ipady=4)
        tk.Button(buttons, text="永远允许 / Always", bg=BG, fg=FG_MUTED,
                  activebackground="#3a3a3a", relief=tk.FLAT, bd=0, font=FONT_SMALL,
                  command=lambda: self._choose_confirm(result, dialog, "always")).pack(
                      side=tk.LEFT, padx=4, ipady=4)

        dialog.update_idletasks()
        x = self.root.winfo_x() + (self.root.winfo_width() - dialog.winfo_width()) // 2
        y = self.root.winfo_y() + (self.root.winfo_height() - dialog.winfo_height()) // 2
        dialog.geometry("+%d+%d" % (max(x, 0), max(y, 0)))
        dialog.grab_set()
        dialog.wait_window(dialog)
        self._confirm_result = result["value"]
        self._confirm_event.set()

    def _choose_confirm(self, result, dialog, value):
        """记录选择并关闭弹窗 / Record the choice and close the dialog."""
        result["value"] = value
        dialog.destroy()

    # ------------------------------------------------------------------
    # 消息发送与后台处理 / Sending and worker
    # ------------------------------------------------------------------
    def send(self):
        """发送当前输入 / Send the current input."""
        if self.busy:
            return
        text = self.input.get("1.0", tk.END).strip()
        if not text:
            return
        self.input.delete("1.0", tk.END)
        self._add_bubble("user", text)
        self.messages.append({"role": "user", "content": text, "turn": len(self.messages)})
        self.busy = True
        self.stop_flag = False
        self.send_btn.config(state=tk.DISABLED)
        self.stop_btn.config(state=tk.NORMAL)
        self.status_var.set("处理中 / Processing...")
        multi = self.multi_var.get() if hasattr(self, "multi_var") else False
        threading.Thread(target=self.worker, args=(text, multi), daemon=True).start()

    def stop_requested(self):
        """请求中止当前生成 / Request stopping the current generation."""
        if not self.busy:
            return
        self.stop_flag = True
        self.stop_btn.config(state=tk.DISABLED)
        self.status_var.set("正在停止 / Stopping...")

    def worker(self, user_text, multi):
        """后台线程：模型调用、工具循环与压缩 / Background model, tool and compression loop."""
        try:
            if multi:
                self._worker_multi(user_text)
            else:
                self._worker_single()
        except Exception as error:
            self.msg_queue.put(("sys", "[错误 / Error] %s\n" % error))
        finally:
            self.msg_queue.put(("done", ""))

    def _run_tool_with_confirm(self, tool_name, args):
        """执行工具；高风险工具先弹窗确认 / Run a tool, confirming high-risk ones first."""
        if tool_name in RISKY_TOOLS:
            detail = json.dumps(args or {}, ensure_ascii=False)[:400]
            try:
                allowed, _ = self._confirm_tool(tool_name, detail)
            except Exception as error:
                allowed = False
                self.msg_queue.put(("sys", "[确认错误 / Confirm error] %s\n" % error))
            if not allowed:
                self.msg_queue.put(("sys", "[已拒绝 / Denied] %s\n" % tool_name))
                return "denied by user: " + tool_name
        return run_tool(tool_name, args or {}, self.allowed_tools, self.mcp_manager)

    def _worker_single(self):
        """单 Agent 工具循环（含压缩）/ Single-agent tool loop with compression."""
        threshold = self.cfg.get("compress_threshold", COMPRESS_THRESHOLD)
        if history_chars(self.messages) > threshold:
            self.messages, result = compress_history(self.messages)
            if result:
                self.compressed = True
                self.msg_queue.put(("sys", "[压缩 / Compressed] %d -> %d 字符 / chars\n"
                                    % (result.get("original_chars", 0),
                                       result.get("compressed_chars", 0))))

        tool_rounds = 0
        while tool_rounds < 5 and not self.stop_flag:
            reply = provider_chat(self.cfg, self.messages, num_predict=1024)
            if self.stop_flag:
                return
            self.msg_queue.put(("agent", reply + "\n"))
            tool = parse_tool_call(reply)
            if tool is None:
                self.messages.append({"role": "assistant", "content": reply})
                break
            name = tool.get("tool", "")
            args = tool.get("args", {})
            tool_result = self._run_tool_with_confirm(name, args)
            if self.stop_flag:
                return
            preview = str(tool_result).replace("\n", " ")[:120]
            self.msg_queue.put(("tool", {"name": name, "preview": preview,
                                         "detail": str(tool_result)}))
            self.messages.append({"role": "assistant", "content": reply})
            self.messages.append({"role": "user",
                                  "content": "[工具结果 / Tool result] " + tool_result})
            tool_rounds += 1
        else:
            if self.stop_flag:
                return
            self.messages.append({"role": "user", "content": "已达到工具调用上限，请总结。"})
            final = provider_chat(self.cfg, self.messages, num_predict=512)
            self.msg_queue.put(("agent", "\n=== 汇总 / Summary ===\n" + final + "\n"))
            self.messages.append({"role": "assistant", "content": final})

    def _worker_multi(self, task):
        """多 Agent 协作：分派子智能体并汇总 / Multi-agent dispatch and synthesis."""
        from multi_agent import run_subagent
        keys = [key for key, _, _ in list_scenarios()]
        results = []
        for key in keys:
            if self.stop_flag:
                return
            name = get_scenario(key)["name"]
            self.msg_queue.put(("sys", "[子智能体 / Sub-agent] %s ...\n" % name))
            result = run_subagent(key, task, get_model(self.cfg))
            if self.stop_flag:
                return
            results.append(result)
            self.msg_queue.put(("agent", "[%s] %s\n" % (name, result["reply"][:300])))
        if self.stop_flag:
            return
        combined = "\n\n".join(
            "[%s] %s" % (get_scenario(item["scenario"])["name"], item["reply"])
            for item in results if item["reply"]
        )
        self.messages.append({"role": "user", "content": "综合以下专家回答: " + combined})
        final = provider_chat(self.cfg, self.messages, num_predict=400)
        self.msg_queue.put(("agent", "\n=== 汇总 / Summary ===\n" + final + "\n"))
        self.messages.append({"role": "assistant", "content": final})

    def poll_queue(self):
        """主线程轮询队列并更新 UI / Poll the queue on the main thread and update UI."""
        try:
            while True:
                item = self.msg_queue.get_nowait()
                kind = item[0]
                payload = item[1] if len(item) > 1 else ""
                if kind == "done":
                    self.busy = False
                    self.send_btn.config(state=tk.NORMAL)
                    self.stop_btn.config(state=tk.DISABLED)
                    self.status_var.set("已停止 / Stopped" if self.stop_flag
                                        else "就绪 / Ready")
                    # 每轮对话后自动保存 / Auto-save after every turn
                    self._auto_save()
                elif kind == "agent":
                    self._add_bubble("agent", payload)
                elif kind == "tool":
                    if isinstance(payload, dict):
                        self._add_tool_card(payload.get("name", "tool"),
                                            payload.get("preview", ""),
                                            payload.get("detail", ""))
                    else:
                        self._add_bubble("sys", payload)
                elif kind == "confirm":
                    self._show_confirm_dialog(payload[0], payload[1])
                else:
                    self._add_bubble("sys", payload)
        except queue.Empty:
            pass
        self._update_token_stats()
        self.root.after(100, self.poll_queue)


def test_gui_fixes():
    """无界面构造测试：MCP 构建、SessionManager 加载、切换 Agent 保留工作流。
    Headless construction tests: MCP wiring, SessionManager load, workflow retention.

    运行 / Run: py -c "import sys; sys.path.insert(0,'agent'); import agent_gui; agent_gui.test_gui_fixes()"
    """
    import tempfile
    from unittest.mock import patch

    try:
        import tkinter as tk
    except ImportError:
        print("[SKIP] GUI 修复测试 / GUI fix tests (tkinter unavailable)")
        return

    # 1) MCP：构建 MCPManager，mcp__ 工具进入允许列表，run_tool 收到 mcp_manager。
    # Build MCPManager, allowlist mcp__ tools, and forward mcp_manager to run_tool.
    with tempfile.TemporaryDirectory() as base:
        with patch.object(sys.modules[__name__], "mcp_tool_names",
                          return_value=["mcp__compress_context"]):
            root = tk.Tk()
            root.withdraw()
            app = AgentGUI(root, scenario="coding", session_base_dir=base,
                           mcp_config=[{"name": "fake", "command": "nonexistent_cmd_xyz"}])
            assert isinstance(app.mcp_manager, MCPManager), "MCPManager not constructed"
            assert "mcp__compress_context" in app.allowed_tools, "MCP tool not allowlisted"
            with patch.object(sys.modules[__name__], "run_tool", return_value="ok") as mocked:
                app._run_tool_with_confirm("mcp__compress_context", {})
            assert mocked.call_args[0][3] is app.mcp_manager, "mcp_manager not forwarded"
            app.on_close()
    print("[PASS] MCP 构建与转发 / MCP construction and forwarding")

    # 2) SessionManager：保存/加载/自动保存/恢复格式统一。
    # Unified format across save/load/auto-save/recovery.
    with tempfile.TemporaryDirectory() as base:
        mgr = SessionManager(base)
        mgr.save("seed", [{"role": "system", "content": "s"},
                          {"role": "user", "content": "hello"}], {"interrupted": False})
        root = tk.Tk()
        root.withdraw()
        app = AgentGUI(root, scenario="coding", session_base_dir=base, mcp_config=[])
        loaded = app._load_session("seed")
        assert loaded and loaded[-1]["content"] == "hello", "session load failed"
        app._auto_save()
        recovered = mgr.recover_latest()
        assert recovered and recovered["meta"]["interrupted"] is True, "recover_latest failed"
        assert app.recover_session() is True, "recover_session failed"
        app.on_close()
        assert mgr.recover_latest() is None, "finish() did not clear interrupted flag"
    print("[PASS] SessionManager 加载与恢复 / SessionManager load and recovery")

    # 3) 切换 Agent：保留完整独立工作流，agent_cfg 不被清空。
    # Switching agents keeps the full workflow and does not clear agent_cfg.
    with tempfile.TemporaryDirectory() as base:
        root = tk.Tk()
        root.withdraw()
        app = AgentGUI(root, scenario="coding", session_base_dir=base, mcp_config=[])
        assert app.agent_cfg is not None, "initial agent definition missing"
        app.scenario_var.set("coding")
        app.on_scenario_change(None)
        assert app.agent_cfg is not None, "agent_cfg cleared on switch"
        assert "# 工作流 / Workflow" in app.system_prompt, "workflow heading missing"
        assert "理解需求" in app.system_prompt, "workflow content missing after switch"
        # 从独立 Agent 启动再切换同样保留工作流 / Same when launched with an agent_cfg
        agent_cfg = _load_agent_config("coding")
        app2 = AgentGUI(root, agent_cfg=agent_cfg, session_base_dir=base, mcp_config=[])
        app2.scenario_var.set("daily")
        app2.on_scenario_change(None)
        assert app2.agent_cfg is not None, "agent_cfg cleared on independent-agent switch"
        assert "# 工作流 / Workflow" in app2.system_prompt, "workflow lost on switch"
        app.on_close()
    print("[PASS] 切换 Agent 保留工作流 / workflow retained on agent switch")


def launch_gui(model="qwen3.5:4b", scenario="coding"):
    """启动图形界面 / Launch the GUI."""
    root = tk.Tk()
    AgentGUI(root, model=model, scenario=scenario)
    root.mainloop()


def launch_gui_with_agent(agent_cfg, model=None):
    """用独立 Agent 定义启动 GUI / Launch GUI with an independent agent definition."""
    root = tk.Tk()
    AgentGUI(root, model=model or "qwen3.5:4b",
             scenario=agent_cfg.get("id", "coding"), agent_cfg=agent_cfg)
    root.mainloop()


if __name__ == "__main__":
    launch_gui()
