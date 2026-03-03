#!/usr/bin/env python3
"""Generate a polished DOCX version of the PRD with diagrams and tables."""

import os
from io import BytesIO
from PIL import Image, ImageDraw, ImageFont
from docx import Document
from docx.shared import Inches, Pt, Cm, RGBColor, Emu
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.enum.table import WD_TABLE_ALIGNMENT
from docx.enum.style import WD_STYLE_TYPE
from docx.oxml.ns import qn, nsdecls
from docx.oxml import parse_xml

OUT_DIR = os.path.dirname(os.path.abspath(__file__))
DOCX_PATH = os.path.join(OUT_DIR, "PRD_Multi_Agent_Campaign_Platform.docx")

# ── Colour palette ──
SF_BLUE = RGBColor(1, 118, 211)
SF_DARK = RGBColor(3, 45, 96)
SLACK_PURPLE = RGBColor(74, 21, 75)
DC_BLUE = RGBColor(1, 118, 211)
SVC_DARK = RGBColor(26, 26, 46)
WHITE = RGBColor(255, 255, 255)
GRAY = RGBColor(100, 116, 139)
BLACK = RGBColor(0, 0, 0)

# ── Pillow helpers ──
def _try_font(size, bold=False):
    for name in [
        "/System/Library/Fonts/Helvetica.ttc",
        "/System/Library/Fonts/SFNSText.ttf",
        "/Library/Fonts/Arial.ttf",
        "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
    ]:
        try:
            return ImageFont.truetype(name, size)
        except (OSError, IOError):
            continue
    return ImageFont.load_default()

FONT_S = _try_font(13)
FONT_M = _try_font(15)
FONT_L = _try_font(18)
FONT_XL = _try_font(22)
FONT_TITLE = _try_font(11)
FONT_BOLD = _try_font(15)
FONT_ICON = _try_font(24)

def _rounded_rect(draw, xy, fill, radius=14):
    x0, y0, x1, y1 = xy
    draw.rounded_rectangle(xy, radius=radius, fill=fill)

def _center_text(draw, text, font, y, width, fill):
    bbox = draw.textbbox((0, 0), text, font=font)
    tw = bbox[2] - bbox[0]
    draw.text(((width - tw) // 2, y), text, font=font, fill=fill)

def _draw_arrow_down(draw, x, y1, y2, color=(1, 118, 211)):
    draw.line([(x, y1), (x, y2 - 8)], fill=color, width=2)
    draw.polygon([(x - 6, y2 - 10), (x + 6, y2 - 10), (x, y2)], fill=color)

def _draw_arrow_right(draw, x1, y, x2, color=(46, 132, 74), dash=False):
    draw.line([(x1, y), (x2 - 8, y)], fill=color, width=2)
    draw.polygon([(x2 - 10, y - 5), (x2 - 10, y + 5), (x2, y)], fill=color)


# ── Diagram 1: Architecture ──
def generate_architecture_diagram():
    W, H = 900, 620
    img = Image.new("RGB", (W, H), (248, 250, 252))
    d = ImageDraw.Draw(img)

    # Title
    _center_text(d, "PLATFORM ARCHITECTURE", FONT_L, 8, W, (3, 45, 96))

    # Slack layer
    _rounded_rect(d, (20, 42, W - 20, 220), (74, 21, 75))
    d.text((32, 48), "SLACK WORKSPACE", font=FONT_M, fill=(232, 213, 233))

    cards_slack = [
        ("#campaign-room", "Marketing Strategy Agent\nSegmentation & Activation Agent\nOrchestration Strategy Agent", "Campaign Manager"),
        ("#segment-approval", "Segment Approval Agent", "Sr. Marketing Manager"),
        ("#content-review", "Content Approval Agent", "Sr. Content Specialist"),
    ]
    cw = 270
    for i, (title, agents, human) in enumerate(cards_slack):
        cx = 35 + i * (cw + 10)
        _rounded_rect(d, (cx, 72, cx + cw, 210), (94, 41, 95))
        d.text((cx + 10, 78), title, font=FONT_BOLD, fill=(255, 255, 255))
        d.text((cx + 10, 100), agents, font=FONT_S, fill=(200, 180, 200))
        d.text((cx + 10, 185), f"👤 {human}", font=FONT_S, fill=(180, 160, 180))

    # Connector arrows
    _draw_arrow_down(d, W // 2 - 20, 222, 270)
    _draw_arrow_down(d, W // 2 + 20, 270, 222, color=(1, 118, 211))
    _center_text(d, "Bidirectional Sync — REST APIs + Shared State Store", FONT_S, 248, W, (1, 118, 211))

    # Data Cloud layer
    _rounded_rect(d, (20, 278, W - 20, 430), (3, 45, 96))
    d.text((32, 284), "DATA CLOUD / DATA 360 — Visual UI", font=FONT_M, fill=(180, 214, 247))

    cards_dc = [
        ("Campaign Builder", "Brief capture, config"),
        ("Segment Builder", "Rules, analytics, inspect"),
        ("Content Studio", "Consent, enrichment, gen"),
        ("Flow Canvas", "Journey, events, splits"),
    ]
    dcw = 198
    for i, (title, sub) in enumerate(cards_dc):
        cx = 35 + i * (dcw + 10)
        _rounded_rect(d, (cx, 310, cx + dcw, 395), (4, 65, 116))
        d.text((cx + 10, 316), title, font=FONT_BOLD, fill=(255, 255, 255))
        d.text((cx + 10, 340), sub, font=FONT_S, fill=(150, 190, 230))

    d.text((32, 405), "Each page includes an embedded Agent Panel — same agents as Slack", font=FONT_S, fill=(120, 170, 220))

    # Connector
    _draw_arrow_down(d, W // 2, 432, 470)

    # Shared services
    _rounded_rect(d, (20, 478, W - 20, 600), (26, 26, 46))
    d.text((32, 484), "SHARED SERVICES", font=FONT_M, fill=(148, 163, 184))

    svcs = ["State Store", "LLM Client (Claude Opus 4)", "Salesforce Client (SOQL)", "Data Cloud Client", "Synthetic Data Engine (60 profiles)"]
    sx = 35
    for svc in svcs:
        bbox = d.textbbox((0, 0), svc, font=FONT_S)
        sw = bbox[2] - bbox[0] + 24
        _rounded_rect(d, (sx, 520, sx + sw, 555), (46, 46, 66), radius=8)
        d.text((sx + 12, 526), svc, font=FONT_S, fill=(148, 163, 184))
        sx += sw + 10

    buf = BytesIO()
    img.save(buf, format="PNG", dpi=(150, 150))
    buf.seek(0)
    return buf


# ── Diagram 2: E2E Process Flow ──
def generate_e2e_flow():
    W, H = 960, 420
    img = Image.new("RGB", (W, H), (248, 250, 252))
    d = ImageDraw.Draw(img)

    _center_text(d, "END-TO-END AGENT ORCHESTRATION — SLACK ↔ DATA 360", FONT_L, 6, W, (3, 45, 96))

    phases = [
        ("1 · Campaign", (74, 21, 75), [
            ("🧠", "Marketing Strategy Agent", "Slack"),
            ("👤", "Campaign Manager", "Provides brief"),
            ("📋", "Campaign Builder", "Data 360"),
        ]),
        ("2 · Segmentation", (1, 118, 211), [
            ("🔍", "Segmentation Agent", "Slack + Data 360"),
            ("👥", "Segment Builder", "Rules · Analytics"),
            ("👤", "Campaign Manager", "Edits rules"),
        ]),
        ("3 · Approval", (254, 147, 57), [
            ("✅", "Approval Agent", "Slack #seg-approval"),
            ("👤", "Sr. Mktg Manager", "Approves / Rejects"),
        ]),
        ("4+5 · Consent & Content", (46, 132, 74), [
            ("✏️", "Content Agent", "Slack #content-review"),
            ("🎨", "Content Studio", "Consent · Gen"),
            ("👤", "Sr. Content Spec.", "Reviews & approves"),
        ]),
        ("6 · Orchestration", (156, 39, 176), [
            ("🧭", "Orchestration Agent", "Slack + Data 360"),
            ("🗺️", "Flow Canvas", "Journey · Splits"),
            ("👤", "Campaign Manager", "Approves → LIVE"),
        ]),
    ]

    pw = 152
    gap = 12
    arrow_w = 22
    total = len(phases) * pw + (len(phases) - 1) * (gap + arrow_w)
    start_x = (W - total) // 2

    x = start_x
    for idx, (label, color, cards) in enumerate(phases):
        _rounded_rect(d, (x, 40, x + pw, 68), color, radius=6)
        _center_text(d, label, FONT_S, 46, pw, (255, 255, 255))
        d.text(((x + pw // 2) - len(label) * 3, 46), "", font=FONT_S)
        bbox = d.textbbox((0, 0), label, font=FONT_S)
        tw = bbox[2] - bbox[0]
        d.text((x + (pw - tw) // 2, 46), label, font=FONT_S, fill=(255, 255, 255))

        cy = 78
        for icon, name, role in cards:
            is_human = "👤" in icon or name.startswith("Sr.") or name == "Campaign Manager"
            bg = (255, 248, 225) if is_human else (227, 242, 253)
            border = (255, 224, 130) if is_human else (144, 202, 249)
            _rounded_rect(d, (x + 4, cy, x + pw - 4, cy + 55), bg, radius=8)
            d.text((x + 12, cy + 4), name, font=FONT_S, fill=(50, 50, 50))
            d.text((x + 12, cy + 24), role, font=FONT_TITLE, fill=(120, 120, 120))
            cy += 62

        if idx < len(phases) - 1:
            ax = x + pw + gap // 2
            ay = 40 + (cy - 40) // 2
            _draw_arrow_right(d, ax, ay, ax + arrow_w, color=(46, 132, 74))

        x += pw + gap + arrow_w

    # Enterprise context bar
    _rounded_rect(d, (20, H - 60, W - 20, H - 10), (26, 26, 46), radius=10)
    ctx_items = ["Shared State Store", "Claude Opus 4 LLM", "Data Cloud SOQL", "60 Enriched Profiles", "Audit Trail", "Bidirectional Sync"]
    cx = 40
    d.text((cx, H - 52), "ENTERPRISE CONTEXT:", font=FONT_S, fill=(200, 210, 230))
    cx += 175
    for item in ctx_items:
        bbox = d.textbbox((0, 0), item, font=FONT_TITLE)
        iw = bbox[2] - bbox[0] + 16
        _rounded_rect(d, (cx, H - 48, cx + iw, H - 22), (46, 46, 66), radius=6)
        d.text((cx + 8, H - 44), item, font=FONT_TITLE, fill=(148, 163, 184))
        cx += iw + 8

    buf = BytesIO()
    img.save(buf, format="PNG", dpi=(150, 150))
    buf.seek(0)
    return buf


# ── Diagram 3: Journey Phases ──
def generate_journey_diagram():
    W, H = 900, 850
    img = Image.new("RGB", (W, H), (248, 250, 252))
    d = ImageDraw.Draw(img)

    _center_text(d, "COMPLETE CAMPAIGN JOURNEY — PHASED WORKFLOW", FONT_L, 6, W, (3, 45, 96))

    phases = [
        ("Phase 1", "Campaign Creation", "#campaign-room", (74, 21, 75), [
            "Campaign Manager shares brief with Marketing Strategy Agent",
            "Agent opens structured modal — captures budget, occasion, frequency",
            "Agent searches Data Cloud for matching segments",
        ], "HANDOFF → Segmentation & Activation Agent"),
        ("Phase 2", "Segmentation", "#campaign-room + Data 360", (1, 118, 211), [
            "Agent recommends inclusion/exclusion rules (LLM-grounded)",
            "LLM evaluates 60 profiles semantically → determines members",
            "Campaign Manager edits rules, reviews analytics pie charts",
            "Preview & inspect consistent in Slack and Data 360",
        ], "HANDOFF → Segment Approval Agent (cross-channel)"),
        ("Phase 3", "Segment Approval", "#segment-approval", (254, 147, 57), [
            "Approval Agent posts segment details with LLM recommendation",
            "Sr. Marketing Manager reviews and clicks Approve/Reject",
            "Audit trail updated — notification posted to #campaign-room",
        ], "HANDOFF → Segmentation Agent → initiates Activation"),
        ("Phase 4", "Consent", "#campaign-room + Data 360", (46, 132, 74), [
            "Segmentation Agent initiates activation workflow",
            "LLM generates channel consent % (Email, WhatsApp, SMS, Push)",
            "Campaign Manager confirms consent configuration",
        ], "HANDOFF → Content Approval Agent (cross-channel)"),
        ("Phase 5", "Content", "#content-review + Data 360", (234, 0, 30), [
            "Content Agent presents enrichment field selection",
            "LLM generates personalised content + SVG offer image",
            "Sr. Content Specialist reviews (read-only) and approves",
        ], "HANDOFF → Orchestration Strategy Agent"),
        ("Phase 6", "Orchestration", "#campaign-room + Data 360", (156, 39, 176), [
            "Agent generates multi-channel journey flow from strategy",
            "Campaign Manager configures events, decision splits",
            "Campaign Manager approves flow → Activation Complete",
        ], None),
    ]

    y = 36
    lw = 150
    for num, name, chan, color, steps, handoff in phases:
        rh = 28 + len(steps) * 22
        _rounded_rect(d, (20, y, 20 + lw, y + rh), color, radius=10)
        d.text((30, y + 6), num, font=FONT_TITLE, fill=(220, 220, 220))
        d.text((30, y + 20), name, font=FONT_BOLD, fill=(255, 255, 255))
        d.text((30, y + 42), chan, font=FONT_TITLE, fill=(200, 200, 220))

        _rounded_rect(d, (20 + lw, y, W - 20, y + rh), (255, 255, 255), radius=10)
        d.rectangle((20 + lw, y, 24 + lw, y + rh), fill=color)

        for si, step in enumerate(steps):
            sy = y + 10 + si * 22
            _rounded_rect(d, (lw + 30, sy, W - 30, sy + 20), (245, 247, 250), radius=6)
            d.text((lw + 38, sy + 2), step, font=FONT_S, fill=(50, 50, 50))

        y += rh + 4

        if handoff:
            _rounded_rect(d, (W // 2 - 200, y, W // 2 + 200, y + 22), (232, 244, 253), radius=12)
            _center_text(d, f"⬇ {handoff}", FONT_S, y + 3, W, (1, 118, 211))
            y += 28

    buf = BytesIO()
    img.save(buf, format="PNG", dpi=(150, 150))
    buf.seek(0)
    return buf


# ── DOCX helpers ──
def set_cell_shading(cell, color_hex):
    shading = parse_xml(f'<w:shd {nsdecls("w")} w:fill="{color_hex}"/>')
    cell._tc.get_or_add_tcPr().append(shading)

def add_styled_table(doc, headers, rows, col_widths=None):
    table = doc.add_table(rows=1 + len(rows), cols=len(headers))
    table.alignment = WD_TABLE_ALIGNMENT.CENTER
    table.style = "Table Grid"

    for i, h in enumerate(headers):
        cell = table.rows[0].cells[i]
        cell.text = h
        for p in cell.paragraphs:
            for run in p.runs:
                run.bold = True
                run.font.color.rgb = WHITE
                run.font.size = Pt(9)
        set_cell_shading(cell, "032D60")

    for ri, row in enumerate(rows):
        for ci, val in enumerate(row):
            cell = table.rows[ri + 1].cells[ci]
            cell.text = str(val)
            for p in cell.paragraphs:
                for run in p.runs:
                    run.font.size = Pt(9)
            if ri % 2 == 1:
                set_cell_shading(cell, "F0F4F8")

    if col_widths:
        for ri, row_obj in enumerate(table.rows):
            for ci, w in enumerate(col_widths):
                row_obj.cells[ci].width = Inches(w)
    return table

def add_heading(doc, text, level=1):
    h = doc.add_heading(text, level=level)
    for run in h.runs:
        run.font.color.rgb = SF_DARK
    return h

def add_body(doc, text):
    p = doc.add_paragraph(text)
    p.style.font.size = Pt(11)
    return p

def add_bullet(doc, text, bold_prefix=None):
    p = doc.add_paragraph(style="List Bullet")
    if bold_prefix:
        run = p.add_run(bold_prefix)
        run.bold = True
        run.font.size = Pt(11)
        run = p.add_run(text)
        run.font.size = Pt(11)
    else:
        run = p.add_run(text)
        run.font.size = Pt(11)
    return p

def add_quote(doc, text):
    p = doc.add_paragraph()
    p.style = doc.styles["Intense Quote"]
    run = p.add_run(text)
    run.italic = True
    run.font.size = Pt(12)
    run.font.color.rgb = SF_DARK
    return p


# ── Main document builder ──
def build_docx():
    doc = Document()

    style = doc.styles["Normal"]
    style.font.name = "Calibri"
    style.font.size = Pt(11)
    style.font.color.rgb = RGBColor(51, 51, 51)

    for level in range(1, 4):
        hs = doc.styles[f"Heading {level}"]
        hs.font.color.rgb = SF_DARK

    # ── Title page ──
    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    run = p.add_run("\n\n\nProduct Requirements Document")
    run.font.size = Pt(32)
    run.font.color.rgb = SF_DARK
    run.bold = True

    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    run = p.add_run("Multi-Agent Campaign Orchestration Platform\nSlack + Salesforce Data Cloud / Data 360")
    run.font.size = Pt(16)
    run.font.color.rgb = GRAY

    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    run = p.add_run("\nVersion 1.0  •  February 25, 2026  •  Campaign Platform Engineering")
    run.font.size = Pt(11)
    run.font.color.rgb = GRAY

    doc.add_page_break()

    # ── TOC ──
    add_heading(doc, "Table of Contents", level=1)
    toc_items = [
        "1. Executive Summary",
        "2. Business Impact & Competitive Differentiation",
        "3. Problem Statement",
        "4. Solution Architecture",
        "5. Agents",
        "   End-to-End Process Flow",
        "6. End-to-End Workflow Detail",
        "7. Data Model",
        "8. Non-Functional Requirements",
        "9. MuleSoft Agent Fabric Integration",
        "10. Success Metrics",
        "11. Glossary",
    ]
    for item in toc_items:
        p = doc.add_paragraph(item)
        p.paragraph_format.space_after = Pt(2)
        for run in p.runs:
            run.font.size = Pt(12)
            run.font.color.rgb = SF_BLUE

    doc.add_page_break()

    # ── 1. Executive Summary ──
    add_heading(doc, "1. Executive Summary", level=1)
    add_body(doc, "This document describes a multi-agent AI platform that orchestrates an end-to-end marketing campaign workflow — from campaign brief creation through audience segmentation, content personalisation, consent management, and journey orchestration. The platform demonstrates seamless interoperability between Slack (as the conversational collaboration layer) and Salesforce Data Cloud / Data 360 (as the visual analytics and configuration layer), with intelligent handoffs occurring between five specialised AI agents and three human stakeholder roles.")
    add_body(doc, "Every action taken in Slack is reflected in Data Cloud and vice versa. Agents delegate work to each other autonomously, escalate decisions to the appropriate human in the loop, and maintain a shared audit trail across both surfaces.")

    # ── 2. Business Impact ──
    add_heading(doc, "2. Business Impact & Competitive Differentiation", level=1)

    add_heading(doc, "2.1 Bringing Campaign Orchestration into the Flow of Work", level=2)
    add_body(doc, "Modern marketing teams operate under relentless pressure — shorter campaign cycles, growing channel complexity, and an explosion of customer data. Yet the tools they rely on force them out of their natural workflow: they leave their collaboration platform to build segments in one system, switch to another for content approvals, and open yet another to configure journey flows. Each context switch introduces latency, errors, and lost institutional knowledge.")
    add_body(doc, "This product eliminates that friction by embedding the entire campaign lifecycle — from brief to live journey — directly inside Slack, the platform where marketing teams already communicate, make decisions, and coordinate. Business users never leave the flow of work. They converse with intelligent agents that understand enterprise context, manipulate visual builders that stay bidirectionally synchronised, and approve workflows with a single click — all without opening a separate application.")
    add_body(doc, "The result is not merely incremental efficiency. It is a structural transformation of how marketing campaigns are conceived, refined, and launched:")
    add_bullet(doc, " — agents handle rule recommendation, audience evaluation, content generation, and journey orchestration autonomously, escalating only the decisions that require human judgement", "Time-to-activation drops from days to minutes")
    add_bullet(doc, " — every agent action, human decision, and approval is logged in a shared audit trail visible in both Slack and Data Cloud, creating a persistent campaign memory", "Institutional knowledge is captured, not lost")
    add_bullet(doc, " — Campaign Managers, Marketing Managers, and Content Specialists interact with LLM-powered agents through natural language, not query builders or code editors", "Non-technical business users gain AI superpowers")
    add_bullet(doc, " — agents route work across channels and stakeholders in real time, with full context preserved at every transition", "Cross-functional handoffs happen instantly")

    add_heading(doc, "2.2 Slack as a First-Class Salesforce Surface", level=2)
    add_body(doc, "Slack's acquisition by Salesforce positioned it as the connective tissue of the Customer 360 platform. This product realises that vision in a concrete, high-impact domain:")
    add_bullet(doc, " — Slack is already where teams discuss campaigns, share creative assets, and seek approvals. Agents meet employees where they are, not where the software wants them to be", "Native to the employee's daily workspace")
    add_bullet(doc, " — every agent action is grounded in real customer data from the Salesforce Data Cloud org, enriched with AI-generated insights. The platform doesn't just display data — it reasons over it", "Deep integration with Data Cloud")
    add_bullet(doc, " — Slack and Data 360 are not separate tools linked by notifications. They are two surfaces of a single application, sharing state, agents, and outcomes in real time", "Bidirectional interoperability")
    add_bullet(doc, " — agents never make consequential decisions alone. They recommend, generate, and present — but humans approve segments, sign off on content, and green-light journey flows", "Human-in-the-loop by design")

    add_heading(doc, "2.3 Competitive Differentiation for Salesforce CRM", level=2)
    add_body(doc, "This platform positions Salesforce distinctly ahead of competitors in several dimensions:")
    add_styled_table(doc,
        ["Dimension", "Salesforce + This Product", "Typical CRM Competitors"],
        [
            ["Agent-native workflow", "Five specialised AI agents orchestrate the full campaign lifecycle with autonomous handoffs", "Bolt-on AI assistants that answer questions but don't do work"],
            ["Conversational + Visual parity", "Slack (conversational) and Data 360 (visual) share the same agents, same state, same outcomes", "Separate chat integrations with no state sync to the CRM"],
            ["Enterprise-grounded AI", "Every LLM call is grounded in Data Cloud tables + enriched synthetic data — no hallucinated analytics", "Generic AI models with superficial CRM context"],
            ["In-the-flow-of-work execution", "Campaign Managers never leave Slack; every phase is actionable from within the conversation", "Requires opening 3-4 separate tools to complete a campaign"],
            ["Cross-stakeholder orchestration", "Agents route work across channels and roles automatically", "Manual handoffs via email or task assignment"],
            ["MuleSoft Agent Fabric ready", "All agents registrable in the Agent Registry with A2A protocol cards", "No standardised agent interoperability framework"],
            ["Audit & governance", "Every human and agent action logged with actor, role, and timestamp — visible in both surfaces", "Fragmented audit trails across disconnected tools"],
        ],
        col_widths=[1.8, 2.6, 2.6]
    )

    add_heading(doc, "2.4 Strategic Value Proposition", level=2)
    add_quote(doc, '"What if your CRM didn\'t just store customer data — but actively orchestrated the work of the people who use it, right where they already collaborate?"')
    add_body(doc, "This product transforms Salesforce from a system of record into a system of action — one where AI agents and human experts collaborate in real time, grounded in enterprise truth, to deliver campaigns at the speed of conversation. It leverages Salesforce's unique asset portfolio: Data Cloud for context, Slack for collaboration, MuleSoft for agent fabric, and AI for orchestration.")

    # ── 3. Problem Statement ──
    add_heading(doc, "3. Problem Statement", level=1)
    add_body(doc, "Enterprise marketing campaigns involve multiple stakeholders (Campaign Managers, Marketing Managers, Content Specialists), multiple systems (CRM, data platforms, messaging channels), and multi-step approval workflows. Today these are stitched together manually, leading to:")
    add_bullet(doc, " — stakeholders context-switch between tools and lose track of workflow state", "Fragmented handoffs")
    add_bullet(doc, " — segment analytics in one tool differ from another", "Inconsistent data")
    add_bullet(doc, " — humans wait for notifications they never receive", "Slow approvals")
    add_bullet(doc, " — decisions are lost in chat history or email threads", "No audit trail")
    add_body(doc, "This platform solves these by creating a unified agent network where AI agents route work, maintain state, and bridge the gap between conversational (Slack) and visual (Data Cloud) interfaces.")

    # ── 4. Solution Architecture ──
    add_heading(doc, "4. Solution Architecture", level=1)
    add_heading(doc, "4.1 High-Level Components", level=2)
    arch_img = generate_architecture_diagram()
    doc.add_picture(arch_img, width=Inches(6.5))
    doc.paragraphs[-1].alignment = WD_ALIGN_PARAGRAPH.CENTER

    add_heading(doc, "4.2 Technology Stack", level=2)
    add_styled_table(doc,
        ["Layer", "Technology"],
        [
            ["Backend", "Python / Flask"],
            ["Slack Integration", "Slack Bolt SDK (Socket Mode + HTTP)"],
            ["LLM", "Anthropic Claude Opus 4"],
            ["Data Platform", "Salesforce Data Cloud (sftutor org)"],
            ["Frontend", "Jinja2 templates, Chart.js, vanilla JS"],
            ["Hosting", "Heroku"],
            ["State", "File-backed JSON store"],
        ],
        col_widths=[2.0, 5.0]
    )

    # ── 5. Agents ──
    add_heading(doc, "5. Agents", level=1)
    add_heading(doc, "5.1 Agent Inventory", level=2)
    add_styled_table(doc,
        ["#", "Agent Name", "Primary Channel", "Human Counterpart"],
        [
            ["1", "Marketing Strategy Agent", "#campaign-room", "Campaign Manager"],
            ["2", "Segmentation & Activation Agent", "#campaign-room", "Campaign Manager"],
            ["3", "Segment Approval Agent", "#segment-approval", "Sr. Marketing Manager"],
            ["4", "Content Approval Agent", "#content-review", "Sr. Content Specialist"],
            ["5", "Orchestration Strategy Agent", "#campaign-room", "Campaign Manager"],
        ],
        col_widths=[0.4, 2.5, 2.0, 2.1]
    )

    add_heading(doc, "5.2 Agent Capabilities", level=2)
    agents_detail = [
        ("5.2.1 Marketing Strategy Agent", "First agent in the chain. Receives the campaign brief from the Campaign Manager and translates it into actionable next steps.", "Parse campaign brief, search existing segments in Data Cloud, present matching segments, open campaign modal for structured data capture."),
        ("5.2.2 Segmentation & Activation Agent", "The workhorse agent. Manages the entire segment lifecycle and routes to downstream activation workflows.", "Rule Recommendation, Rule Interpretation (NL → exclusion rules), Member Evaluation (60 profiles via LLM), Analytics, Inspect, Preview, Slice Drill-down, Save/Send for Approval, Activation routing, Overlap Analysis."),
        ("5.2.3 Segment Approval Agent", "Validates the segment from a marketing strategy perspective before activation.", "Review rules/audience/overlap, LLM-powered approval recommendation with confidence score, approve/reject buttons for Sr. Marketing Manager."),
        ("5.2.4 Content Approval Agent", "Manages content personalisation from enrichment field selection through LLM-generated content and approval.", "Consent Management, Content Enrichment, Content Generation (text + SVG offer image), Content Approval (read-only for specialist), Dynamic Insights."),
        ("5.2.5 Orchestration Strategy Agent", "Generates and manages the multi-channel journey flow — the final step before campaign launch.", "Flow Generation (LLM), Flow Rendering (interactive canvas), Event Configuration, Channel Affinity Splits, Flow Approval."),
    ]
    for title, purpose, skills in agents_detail:
        add_heading(doc, title, level=3)
        p = doc.add_paragraph()
        run = p.add_run("Purpose: ")
        run.bold = True
        run.font.size = Pt(11)
        run = p.add_run(purpose)
        run.font.size = Pt(11)
        p = doc.add_paragraph()
        run = p.add_run("Skills: ")
        run.bold = True
        run.font.size = Pt(11)
        run = p.add_run(skills)
        run.font.size = Pt(11)

    # ── E2E Process Flow ──
    doc.add_page_break()
    add_heading(doc, "End-to-End Process Flow", level=1)
    add_body(doc, "The diagram below shows the complete campaign lifecycle across Slack and Data 360, with all five agents, three human roles, six process phases, and the shared enterprise context layer.")
    e2e_img = generate_e2e_flow()
    doc.add_picture(e2e_img, width=Inches(6.5))
    doc.paragraphs[-1].alignment = WD_ALIGN_PARAGRAPH.CENTER

    # ── 6. End-to-End Workflow Detail ──
    add_heading(doc, "6. End-to-End Workflow Detail", level=1)
    add_heading(doc, "6.1 Complete Campaign Journey", level=2)
    journey_img = generate_journey_diagram()
    doc.add_picture(journey_img, width=Inches(6.5))
    doc.paragraphs[-1].alignment = WD_ALIGN_PARAGRAPH.CENTER

    add_heading(doc, "6.2 Handoff Patterns", level=2)
    add_heading(doc, "Agent-to-Agent Handoffs", level=3)
    add_styled_table(doc,
        ["From", "To", "Trigger", "Data Passed"],
        [
            ["Marketing Strategy", "Segmentation & Activation", "Campaign created", "Campaign ID, brief"],
            ["Segmentation & Activation", "Approval", '"Send for Approval" clicked', "Segment ID, rules, count"],
            ["Approval", "Segmentation & Activation", "Approve/Reject completed", "Updated segment status"],
            ["Segmentation & Activation", "Content Approval", "Consent confirmed", "Activation ID, consent data"],
            ["Content Approval", "Orchestration Strategy", "Content approved", "Activation ID"],
            ["Orchestration Strategy", "(Terminal)", "Flow approved", "Activation complete"],
        ],
        col_widths=[1.8, 1.8, 1.8, 1.6]
    )

    add_heading(doc, "Human-Agent Handoffs", level=3)
    add_styled_table(doc,
        ["Interaction", "Human Role", "Direction", "Surface"],
        [
            ["Provide campaign brief", "Campaign Manager", "Human → Agent", "Slack #campaign-room"],
            ["Edit segment rules", "Campaign Manager", "Human ↔ Agent", "Data Cloud Segment Builder"],
            ["Approve/reject segment", "Sr. Marketing Manager", "Human → Agent", "Slack or Data Cloud"],
            ["Select enrichment fields", "Campaign Manager", "Human → Agent", "Data Cloud Content Studio"],
            ["Approve/reject content", "Sr. Content Specialist", "Human → Agent", "Slack or Data Cloud"],
            ["Provide orchestration strategy", "Campaign Manager", "Human → Agent", "Slack #campaign-room"],
            ["Configure flow events", "Campaign Manager", "Human ↔ Agent", "Data Cloud Flow Canvas"],
            ["Approve journey flow", "Campaign Manager", "Human → Agent", "Slack or Data Cloud"],
        ],
        col_widths=[2.0, 1.6, 1.3, 2.1]
    )

    add_heading(doc, "6.3 Bidirectional Slack ↔ Data Cloud Interoperability", level=2)
    add_styled_table(doc,
        ["Action", "Slack", "Data Cloud"],
        [
            ["Save segment", "Button → agent saves to state", "Button → API POST → agent notified in Slack"],
            ["Send for approval", "Button → cross-channel post", "Button → API POST → same cross-channel post"],
            ["Approve/Reject", "Button → agent updates state", "Button → API POST → agent posts confirmation"],
            ["Inspect person", "Button → agent responds in thread", "Agent panel → API POST → result in panel"],
            ["View analytics", "Agent posts bar charts", "Chart.js pie charts"],
            ["Generate content", "Agent generates via LLM", "API POST → LLM generates"],
            ["Approve flow", "Button → agent completes", "Button → API POST → agent notified"],
        ],
        col_widths=[1.5, 2.5, 3.0]
    )
    add_body(doc, "After any action in Data Cloud, the user is automatically navigated back to the originating Slack channel with a confirmation message.")

    # ── 7. Data Model ──
    add_heading(doc, "7. Data Model", level=1)
    add_heading(doc, "7.1 Entities", level=2)
    add_styled_table(doc,
        ["Entity", "Key Fields", "Lifecycle"],
        [
            ["Campaign", "id, brief, budget, occasion, frequency, status, audit_trail", "Created → Active"],
            ["Segment", "id, name, rules, member_count, evaluated_members, status, audit_trail", "Creating → Draft → Pending → Active/Rejected"],
            ["Activation", "id, segment_id, status, consent, content, orchestration, audit_trail", "Draft → Consent → Content → Orchestration → Complete"],
            ["Orchestration", "activation_id, steps, status, strategy_prompt", "Draft → Approved"],
        ],
        col_widths=[1.3, 3.5, 2.2]
    )

    add_heading(doc, "7.2 Synthetic Data Engine", level=2)
    add_body(doc, "The platform generates deterministic, hash-seeded synthetic data for 60 customer profiles across five data categories:")
    add_styled_table(doc,
        ["Category", "Key Attributes"],
        [
            ["Clickstream", "Sessions (30d), pages/session, bounce rate, categories browsed, cart abandonment rate"],
            ["Psychographics", "Lifestyle segment, personality traits, interests, price sensitivity, decision style"],
            ["Brand Affinity", "Top brands with affinity scores, product categories, cross-sell propensity"],
            ["Channel Affinity", "Preferred channel, response rates, best contact time, contact frequency"],
            ["AI Insights", "Purchase propensity, churn risk, CLV, sentiment, engagement trend, next best action"],
        ],
        col_widths=[1.5, 5.5]
    )

    add_heading(doc, "7.3 LLM Grounding", level=2)
    add_body(doc, "Every LLM call is grounded in a combination of:")
    add_bullet(doc, " — queried via SOQL through DataCloudClient", "Real Data Cloud tables")
    add_bullet(doc, " — formatted by format_population_insights_for_llm()", "Synthetic enrichment data")
    add_bullet(doc, " — domain-specific instructions per agent capability", "System prompts")

    # ── 8. NFR ──
    add_heading(doc, "8. Non-Functional Requirements", level=1)
    add_styled_table(doc,
        ["Requirement", "Target"],
        [
            ["Consistency", "Identical results in Slack and Data Cloud for all operations"],
            ["Latency", "LLM-powered operations complete within 15 seconds"],
            ["State Durability", "All state persisted to file-backed JSON store"],
            ["Audit Trail", "Every human and agent action logged with actor, role, and timestamp"],
            ["Graceful Degradation", "App functions with fallback data when LLM API is unavailable"],
            ["Embedding", "Data Cloud UI embeddable in Salesforce Lightning via iframe"],
        ],
        col_widths=[2.0, 5.0]
    )

    # ── 9. MuleSoft ──
    add_heading(doc, "9. MuleSoft Agent Fabric Integration", level=1)
    add_heading(doc, "9.1 Overview", level=2)
    add_body(doc, "To operationalise this multi-agent network at enterprise scale, all five agents can be registered in the MuleSoft Agent Fabric Agent Registry within Anypoint Exchange. This enables:")
    add_bullet(doc, " — any team or system can find and reuse these agents", "Centralised discovery")
    add_bullet(doc, " — an Agent Broker can dynamically route campaign workflow tasks", "Broker orchestration")
    add_bullet(doc, " — Flex Gateway policies enforce PII detection, rate limiting, and authentication", "Governance")
    add_bullet(doc, " — Agent Visualizer provides a real-time map of agent interactions", "Observability")

    add_heading(doc, "9.2 Agent Registration Metadata (A2A Agent Cards)", level=2)
    add_styled_table(doc,
        ["Field", "Description", "Example"],
        [
            ["protocolVersion", "A2A protocol version", '"0.3.0"'],
            ["name", "Human-readable agent name", '"Marketing Strategy Agent"'],
            ["description", "What the agent does", "Full natural language description"],
            ["url", "Endpoint URL", "${agentregistry.url}/agent-name"],
            ["version", "Agent version", '"1.0.0"'],
            ["provider", "Organisation name and URL", "{organization, url}"],
            ["capabilities", "Streaming, push, state history", "Boolean flags"],
            ["skills", "Array of distinct capabilities", "See per-agent cards"],
            ["securitySchemes", "Authentication methods", "API key, OAuth, Slack tokens"],
        ],
        col_widths=[1.6, 2.4, 3.0]
    )

    add_heading(doc, "9.3 Agent Cards", level=2)
    agent_cards = [
        ("Marketing Strategy Agent", ["parse-campaign-brief", "capture-campaign-parameters", "discover-segments"]),
        ("Segmentation & Activation Agent", ["recommend-rules", "evaluate-members", "segment-analytics", "inspect-person", "send-for-approval", "activate-segment"]),
        ("Segment Approval Agent", ["validate-segment", "approve-segment", "reject-segment"]),
        ("Content Approval Agent", ["analyse-consent", "generate-content", "approve-content"]),
        ("Orchestration Strategy Agent", ["generate-flow", "configure-event", "approve-flow"]),
    ]
    for agent_name, skills in agent_cards:
        add_heading(doc, agent_name, level=3)
        add_body(doc, f"Skills: {', '.join(skills)}")

    add_heading(doc, "9.5 Discovery Summary", level=2)
    add_styled_table(doc,
        ["Metadata", "Purpose"],
        [
            ["Agent Card (A2A)", "Identity, description, version, provider, capabilities"],
            ["Skills", "Discoverable capabilities with IDs, descriptions, examples, tags"],
            ["Input/Output Modes", "MIME types the agent accepts and produces"],
            ["Endpoint URL", "Where the broker can reach the agent"],
            ["Security Schemes", "How to authenticate (API key, OAuth, Slack token)"],
            ["Tags", "Categorisation for search and filtering in Exchange"],
            ["Network Topology", "Which agents connect to which (links in YAML)"],
            ["LLM Configuration", "Which model powers the agent's intelligence"],
            ["Governance Policies", "PII detection, rate limiting, prompt decoration"],
        ],
        col_widths=[2.0, 5.0]
    )

    # ── 10. Success Metrics ──
    add_heading(doc, "10. Success Metrics", level=1)
    add_styled_table(doc,
        ["Metric", "Target"],
        [
            ["End-to-end campaign workflow completion", "Brief → Approved Journey in < 30 minutes"],
            ["Slack ↔ Data Cloud consistency", "100% — identical data on both surfaces"],
            ["Segment member evaluation accuracy", "LLM returns 50+ qualifying members from 60 profiles"],
            ["Agent handoff success rate", "100% — no dropped context between agents"],
            ["Human approval turnaround", "< 5 minutes from notification to action"],
            ["Audit trail completeness", "Every action (agent + human) logged with timestamp"],
        ],
        col_widths=[3.0, 4.0]
    )

    # ── 11. Glossary ──
    add_heading(doc, "11. Glossary", level=1)
    add_styled_table(doc,
        ["Term", "Definition"],
        [
            ["A2A", "Agent-to-Agent protocol — open standard for agent interoperability"],
            ["Agent Card", "JSON metadata describing an agent's identity, capabilities, and skills"],
            ["Agent Broker", "MuleSoft's intelligent routing service that orchestrates multi-agent workflows"],
            ["Agent Registry", "Centralised catalog (Anypoint Exchange) for discovering enterprise agents"],
            ["Agent Fabric", "MuleSoft's platform for managing the complete agentic lifecycle"],
            ["Flex Gateway", "MuleSoft's high-performance gateway for applying policies to agent traffic"],
            ["Evaluated Members", "Customer profiles determined by LLM to qualify for a segment"],
            ["Enriched Profile", "Customer profile combining Data Cloud data with synthetic enrichment data"],
            ["Pivot Data", "Distribution counts for a given attribute across segment members"],
            ["Handoff", "Transfer of workflow control from one agent to another, or between agent and human"],
        ],
        col_widths=[1.8, 5.2]
    )

    doc.save(DOCX_PATH)
    print(f"✅ DOCX saved to: {DOCX_PATH}")


if __name__ == "__main__":
    build_docx()
