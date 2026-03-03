# Product Requirements Document (PRD)

## Multi-Agent Campaign Orchestration Platform — Slack + Salesforce Data Cloud/Data 360

**Version:** 1.0
**Date:** February 25, 2026
**Author:** Campaign Platform Engineering
**Status:** Living Document

---

## 1. Executive Summary

This document describes a multi-agent AI platform that orchestrates an end-to-end marketing campaign workflow — from campaign brief creation through audience segmentation, content personalisation, consent management, and journey orchestration. The platform demonstrates seamless interoperability between **Slack** (as the conversational collaboration layer) and **Salesforce Data Cloud / Data 360** (as the visual analytics and configuration layer), with intelligent handoffs occurring between five specialised AI agents and three human stakeholder roles.

Every action taken in Slack is reflected in Data Cloud and vice versa. Agents delegate work to each other autonomously, escalate decisions to the appropriate human in the loop, and maintain a shared audit trail across both surfaces.

---

## 2. Problem Statement

Enterprise marketing campaigns involve multiple stakeholders (Campaign Managers, Marketing Managers, Content Specialists), multiple systems (CRM, data platforms, messaging channels), and multi-step approval workflows. Today these are stitched together manually, leading to:

- **Fragmented handoffs** — stakeholders context-switch between tools and lose track of workflow state
- **Inconsistent data** — segment analytics in one tool differ from another
- **Slow approvals** — humans wait for notifications they never receive
- **No audit trail** — decisions are lost in chat history or email threads

This platform solves these by creating a **unified agent network** where AI agents route work, maintain state, and bridge the gap between conversational (Slack) and visual (Data Cloud) interfaces.

---

## 3. Solution Architecture

### 3.1 High-Level Components

```
┌──────────────────────────────────────────────────────────────┐
│                    SLACK WORKSPACE                            │
│  ┌─────────────┐  ┌─────────────┐  ┌───────────────────┐    │
│  │ #campaign-   │  │ #segment-   │  │ #content-review   │    │
│  │  room        │  │  approval   │  │                   │    │
│  │              │  │             │  │                   │    │
│  │ Marketing    │  │ Approval    │  │ Content Approval  │    │
│  │ Strategy     │  │ Agent       │  │ Agent             │    │
│  │ Agent        │  │             │  │                   │    │
│  │              │  │ Human:      │  │ Human:            │    │
│  │ Segmentation │  │ Marketing   │  │ Sr. Content       │    │
│  │ & Activation │  │ Manager     │  │ Specialist        │    │
│  │ Agent        │  │             │  │                   │    │
│  │              │  └─────────────┘  └───────────────────┘    │
│  │ Orchestration│                                            │
│  │ Strategy     │                                            │
│  │ Agent        │                                            │
│  │              │                                            │
│  │ Human:       │                                            │
│  │ Campaign Mgr │                                            │
│  └─────────────┘                                             │
└───────────────────────────┬──────────────────────────────────┘
                            │  Bidirectional sync via
                            │  REST APIs + State Store
                            │
┌───────────────────────────▼──────────────────────────────────┐
│              DATA CLOUD / DATA 360 WEB UI                    │
│  ┌──────────┐ ┌────────────┐ ┌─────────┐ ┌──────────────┐   │
│  │ Campaign │ │ Segment    │ │ Content │ │ Orchestration│   │
│  │ Builder  │ │ Builder    │ │ Studio  │ │ Flow Canvas  │   │
│  │          │ │            │ │         │ │              │   │
│  │          │ │ Analytics  │ │ Consent │ │              │   │
│  │          │ │ Inspect    │ │ Mgmt    │ │              │   │
│  └──────────┘ └────────────┘ └─────────┘ └──────────────┘   │
│                                                              │
│  Embedded Agent Panel (per page) ← same agents as Slack      │
└──────────────────────────────────────────────────────────────┘
                            │
                            ▼
          ┌─────────────────────────────┐
          │   SHARED SERVICES            │
          │  • State Store (JSON-backed) │
          │  • LLM Client (Claude Opus)  │
          │  • Salesforce Client (SOQL)  │
          │  • Data Cloud Client         │
          │  • Synthetic Data Engine     │
          └─────────────────────────────┘
```

### 3.2 Technology Stack

| Layer | Technology |
|-------|-----------|
| Backend | Python / Flask |
| Slack Integration | Slack Bolt SDK (Socket Mode + HTTP) |
| LLM | Anthropic Claude Opus 4 |
| Data Platform | Salesforce Data Cloud (sftutor org) |
| Frontend | Jinja2 templates, Chart.js, vanilla JS |
| Hosting | Heroku |
| State | File-backed JSON store |

---

## 4. Agents

### 4.1 Agent Inventory

| # | Agent Name | ID | Role | Primary Channel | Human Counterpart |
|---|-----------|-----|------|-----------------|-------------------|
| 1 | Marketing Strategy Agent | `marketing_strategy` | Campaign brief intake, objective parsing, segment discovery | `#campaign-room` | Campaign Manager |
| 2 | Segmentation & Activation Agent | `segmentation_activation` | Segment creation, rule recommendation, analytics, inspect, activation routing | `#campaign-room` | Campaign Manager |
| 3 | Segment Approval Agent | `approval` | Segment validation, approve/reject with LLM recommendation | `#segment-approval` | Senior Marketing Manager |
| 4 | Content Approval Agent | `content_approval` | Consent management, content enrichment, personalised content generation, content approval | `#content-review` | Senior Content Specialist |
| 5 | Orchestration Strategy Agent | `orchestration_strategy` | Journey flow generation, multi-channel orchestration, flow approval | `#campaign-room` | Campaign Manager |

### 4.2 Agent Capabilities Detail

#### 4.2.1 Marketing Strategy Agent

**Purpose:** First agent in the chain. Receives the campaign brief from the Campaign Manager and translates it into actionable next steps.

**Skills:**
- Parse campaign brief (objective, target audience, budget, occasion, frequency)
- Search existing segments in Data Cloud that match the brief
- Present matching segments or trigger new segment creation
- Open campaign modal for structured data capture

**Inputs:** Natural language campaign brief, structured modal responses
**Outputs:** Campaign object, segment recommendations, handoff to Segmentation Agent

---

#### 4.2.2 Segmentation & Activation Agent

**Purpose:** The workhorse agent. Manages the entire segment lifecycle and routes to downstream activation workflows.

**Skills:**
- **Rule Recommendation:** LLM generates inclusion/exclusion rules grounded on Data Cloud tables + synthetic enrichment data
- **Rule Interpretation:** Natural language like "exclude frustrated customers" is parsed into structured exclusion rules
- **Member Evaluation:** LLM semantically matches 60 enriched profiles against segment rules to determine membership
- **Analytics:** Computes pivot distributions (Lifestyle, Purchase Propensity, Churn Risk, Sentiment, etc.) from actual segment members
- **Inspect:** Looks up whether a specific person is present in the LLM-evaluated segment
- **Preview:** Shows up to 10 segment members with enriched profile attributes
- **Slice Drill-down:** Clicking a pie chart slice shows matching members from the segment
- **Save / Send for Approval:** Persists segment, notifies Slack, navigates to appropriate channel
- **Activation:** Routes to Consent → Content → Orchestration sub-workflows
- **Overlap Analysis:** Identifies audience overlap with other segments using Venn diagram visualisation

**Inputs:** Campaign brief, rules (manual or LLM-generated), slider/picklist edits, person names for inspect
**Outputs:** Segment object with rules and evaluated_members, analytics charts, approval notifications

---

#### 4.2.3 Segment Approval Agent

**Purpose:** Validates the segment from a marketing strategy perspective before activation.

**Skills:**
- Review segment rules, audience size, and overlap
- LLM-powered approval recommendation with confidence score
- Present approve/reject buttons to the Senior Marketing Manager
- Route approved segments back to `#campaign-room` for activation

**Inputs:** Segment ID, rules, member count
**Outputs:** Approval/rejection with audit trail entry

---

#### 4.2.4 Content Approval Agent

**Purpose:** Manages content personalisation from enrichment field selection through LLM-generated content and approval.

**Skills:**
- **Consent Management:** LLM generates channel consent percentages (Email, WhatsApp, SMS, Push, In-App) grounded in Data Cloud
- **Content Enrichment:** Select profile attributes (Loyalty Tier, CLV, Preferred Channel, Lifestyle, Sentiment, etc.) for personalisation
- **Content Generation:** LLM generates personalised marketing content + SVG offer image for a selected contact
- **Content Approval:** Present generated content to Senior Content Specialist with read-only view; approve/reject workflow
- **Dynamic Insights:** Conversationally add new enrichment fields (e.g., "Hobbies") that are reflected in the UI

**Inputs:** Activation ID, enrichment fields, contact selection, approval actions
**Outputs:** Personalised content text + offer image, consent percentages, approval notifications

---

#### 4.2.5 Orchestration Strategy Agent

**Purpose:** Generates and manages the multi-channel journey flow — the final step before campaign launch.

**Skills:**
- **Flow Generation:** LLM generates a complete orchestration flow from a strategy prompt, including entry criteria, decision splits, wait events, and channel dispatches
- **Flow Rendering:** Interactive flow canvas with configurable nodes (rectangles for actions, rhombuses for decision splits)
- **Event Configuration:** Wait events (e.g., "Wait for WhatsApp read") with configurable event type and duration
- **Channel Affinity Splits:** Decision nodes showing percentage breakdowns across Email, WhatsApp, Push, SMS
- **Flow Approval:** Campaign Manager directly approves the flow (no separate approval chain)

**Inputs:** Strategy prompt (natural language), node edits, event type selection
**Outputs:** Orchestration flow object with steps, approval confirmation, activation completion

---

## 5. End-to-End Workflow

### 5.1 Complete Campaign Journey

```
PHASE 1: CAMPAIGN CREATION
  Campaign Manager → #campaign-room
  │
  ├─ Marketing Strategy Agent receives brief
  ├─ Agent opens structured modal (budget, occasion, frequency)
  ├─ Agent searches for matching segments in Data Cloud
  └─ HANDOFF → Segmentation & Activation Agent

PHASE 2: SEGMENTATION
  Segmentation Agent → #campaign-room + Data Cloud Segment Builder
  │
  ├─ Agent recommends inclusion/exclusion rules (LLM-grounded)
  ├─ Agent evaluates 60 profiles against rules (LLM semantic matching)
  ├─ Campaign Manager edits rules via picklists/sliders
  ├─ Analytics: pie charts computed from segment members
  ├─ Inspect: lookup in evaluated member list
  ├─ Preview: top 10 segment members with enriched profiles
  ├─ Campaign Manager clicks "Send for Approval"
  └─ HANDOFF → Segment Approval Agent (cross-channel)

PHASE 3: SEGMENT APPROVAL
  Approval Agent → #segment-approval
  │
  ├─ Agent posts segment details to approval channel
  ├─ LLM generates approval recommendation
  ├─ Senior Marketing Manager reviews and clicks Approve/Reject
  ├─ Audit trail updated
  └─ HANDOFF → back to Segmentation Agent in #campaign-room

PHASE 4: ACTIVATION — CONSENT
  Segmentation Agent → #campaign-room + Data Cloud Consent Page
  │
  ├─ Agent initiates activation workflow
  ├─ LLM generates consent percentages per channel
  ├─ Campaign Manager confirms consent configuration
  └─ HANDOFF → Content Approval Agent (cross-channel)

PHASE 5: ACTIVATION — CONTENT
  Content Approval Agent → #content-review + Data Cloud Content Studio
  │
  ├─ Agent presents enrichment field selection
  ├─ Campaign Manager selects contact from segment picklist
  ├─ LLM generates personalised content + offer image
  ├─ Campaign Manager sends for approval
  ├─ Senior Content Specialist reviews (read-only) and approves
  └─ HANDOFF → Orchestration Strategy Agent (cross-channel)

PHASE 6: JOURNEY ORCHESTRATION
  Orchestration Agent → #campaign-room + Data Cloud Flow Canvas
  │
  ├─ Agent generates multi-channel journey flow from strategy prompt
  ├─ Campaign Manager configures events, decision splits, channels
  ├─ Campaign Manager approves flow directly
  ├─ Activation marked as complete
  └─ END — All stakeholders notified across channels
```

### 5.2 Handoff Patterns

#### Agent-to-Agent Handoffs

| From | To | Trigger | Mechanism | Data Passed |
|------|----|---------|-----------|-------------|
| Marketing Strategy | Segmentation & Activation | Campaign created | `_invite_segmentation_agent()` posts to same channel | Campaign ID, brief |
| Segmentation & Activation | Approval | "Send for Approval" clicked | Cross-channel post to `#segment-approval` | Segment ID, rules, member count, audit trail |
| Approval | Segmentation & Activation | Approve/Reject completed | Cross-channel post back to `#campaign-room` | Updated segment status, audit trail |
| Segmentation & Activation | Content Approval | "Activate" → Consent confirmed | Cross-channel post to `#content-review` | Activation ID, segment name, consent data |
| Content Approval | Orchestration Strategy | Content approved | Sets `pending_action=orchestration_prompt` + posts to `#campaign-room` | Activation ID, content status |
| Orchestration Strategy | (Terminal) | Flow approved | Posts completion to `#campaign-room` | Activation complete, full audit trail |

#### Human-Agent Handoffs

| Interaction | Human Role | Direction | Surface |
|-------------|-----------|-----------|---------|
| Provide campaign brief | Campaign Manager | Human → Agent | Slack `#campaign-room` |
| Edit segment rules | Campaign Manager | Human ↔ Agent | Data Cloud Segment Builder |
| Approve/reject segment | Sr. Marketing Manager | Human → Agent | Slack `#segment-approval` or Data Cloud |
| Select enrichment fields | Campaign Manager | Human → Agent | Data Cloud Content Studio |
| Approve/reject content | Sr. Content Specialist | Human → Agent | Slack `#content-review` or Data Cloud |
| Provide orchestration strategy | Campaign Manager | Human → Agent | Slack `#campaign-room` |
| Configure flow events | Campaign Manager | Human ↔ Agent | Data Cloud Flow Canvas |
| Approve journey flow | Campaign Manager | Human → Agent | Slack or Data Cloud |

### 5.3 Bidirectional Slack ↔ Data Cloud Interoperability

Every action supports **dual-surface execution** — the same operation can be performed in Slack or Data Cloud with identical results:

| Action | Slack | Data Cloud | Sync Mechanism |
|--------|-------|------------|----------------|
| Save segment | Button → agent saves to state | Button → API POST → agent notified in Slack | `notify_segment_saved_from_datacloud()` |
| Send for approval | Button → cross-channel post | Button → API POST → same cross-channel post | `api_segment_send_for_approval()` |
| Approve/Reject | Button → agent updates state | Button → API POST → agent posts confirmation | `api_segment_approve()` / `api_segment_reject()` |
| Inspect person | Button → agent responds in thread | Agent panel → API POST → result in panel | Shared `evaluated_members` list |
| View analytics | Agent posts bar charts | Chart.js pie charts | Both computed from `segmentMembers` |
| Generate content | Agent generates via LLM | API POST → LLM generates | Same LLM endpoint |
| Approve flow | Button → agent completes | Button → API POST → agent notified | `notify_flow_sent_for_approval_from_datacloud()` |

After any action in Data Cloud, the user is automatically navigated back to the originating Slack channel with a confirmation message, maintaining context continuity.

---

## 6. Data Model

### 6.1 Entities

| Entity | Key Fields | Lifecycle |
|--------|-----------|-----------|
| **Campaign** | `id`, `brief`, `budget`, `occasion`, `frequency`, `status`, `audit_trail`, `channel` | Created → Active |
| **Segment** | `id`, `name`, `description`, `campaign_id`, `rules` (inclusion + exclusion), `member_count`, `evaluated_members`, `status`, `audit_trail` | Creating → Draft → Pending Approval → Active/Rejected |
| **Activation** | `id`, `segment_id`, `segment_name`, `member_count`, `status`, `consent`, `content`, `orchestration`, `audit_trail` | Draft → Consent → Content → Orchestration → Complete |
| **Orchestration** | `activation_id`, `steps`, `status`, `strategy_prompt` | Draft → Approved |

### 6.2 Synthetic Data Engine

The platform generates deterministic, hash-seeded synthetic data for 60 customer profiles across five data categories:

| Category | Attributes |
|----------|-----------|
| **Clickstream** | Sessions (30d), pages/session, bounce rate, categories browsed, search queries, cart abandonment rate |
| **Psychographics** | Lifestyle segment, personality traits, interests, values, media preferences, price sensitivity, innovation adoption, decision style |
| **Brand Affinity** | Top brands with affinity scores, product categories, cross-sell propensity, brand loyalty |
| **Channel Affinity** | Preferred channel, response rates by channel, best contact time, contact frequency preference |
| **AI Insights** | Purchase propensity (score + label), churn risk (score + label), CLV (value + segment), sentiment, engagement trend, next best action, discount sensitivity |

All synthetic data is seeded by `SHA-256(individual_id)` ensuring consistent, reproducible profiles across sessions and surfaces.

### 6.3 LLM Grounding

Every LLM call is grounded in a combination of:
- **Real Data Cloud tables** — queried via SOQL through `DataCloudClient`
- **Synthetic enrichment data** — formatted by `format_population_insights_for_llm()` and `format_enriched_context_for_llm()`
- **System prompts** — domain-specific instructions per agent capability (e.g., `RECOMMEND_RULES_SYSTEM`, `EVALUATE_SEGMENT_MEMBERS_SYSTEM`, `GENERATE_CONTENT_SYSTEM`, `PARSE_STRATEGY_SYSTEM`)

---

## 7. Non-Functional Requirements

| Requirement | Target |
|-------------|--------|
| **Consistency** | Identical results in Slack and Data Cloud for all operations |
| **Latency** | LLM-powered operations complete within 15 seconds |
| **State Durability** | All state persisted to file-backed JSON store |
| **Audit Trail** | Every human and agent action logged with actor, role, and timestamp |
| **Graceful Degradation** | App functions with fallback data when LLM API is unavailable |
| **Embedding** | Data Cloud UI embeddable in Salesforce Lightning via iframe (CSP configured) |

---

## 8. MuleSoft Agent Fabric Integration

### 8.1 Overview

To operationalise this multi-agent network at enterprise scale, all five agents (plus the Data Cloud UI agents that mirror them) can be registered in the **MuleSoft Agent Fabric Agent Registry** within Anypoint Exchange. This enables:

- **Centralised discovery** — any team or system can find and reuse these agents
- **Broker orchestration** — an Agent Broker can dynamically route campaign workflow tasks to the right agent
- **Governance** — Flex Gateway policies enforce PII detection, rate limiting, and authentication
- **Observability** — Agent Visualizer provides a real-time map of agent interactions

### 8.2 Agent Registration Metadata (A2A Agent Cards)

To register each agent in the MuleSoft Agent Registry, the following metadata is required per the **Agent-to-Agent (A2A) protocol specification v0.3.0**:

#### Required Agent Card Fields

| Field | Description | Example |
|-------|------------|---------|
| `protocolVersion` | A2A protocol version | `"0.3.0"` |
| `name` | Human-readable agent name | `"Marketing Strategy Agent"` |
| `description` | What the agent does | `"Receives campaign briefs, parses objectives, discovers matching segments..."` |
| `url` | Endpoint URL for interacting with the agent | `"${agentregistry.url}/marketing-strategy-agent"` |
| `version` | Agent version | `"1.0.0"` |
| `provider.organization` | Organisation name | `"Salesforce Marketing Platform"` |
| `provider.url` | Organisation URL | `"https://marketing-magic-dc.herokuapp.com"` |
| `defaultInputModes` | Supported input MIME types | `["application/json", "text/plain"]` |
| `defaultOutputModes` | Supported output MIME types | `["application/json", "text/plain"]` |
| `capabilities` | Streaming, push notifications, state history | See per-agent cards below |
| `skills` | Array of distinct capabilities the agent can perform | See per-agent cards below |
| `securitySchemes` | Authentication methods | API key, OAuth, Slack tokens |

#### Required Skill Fields (per skill)

| Field | Description |
|-------|------------|
| `id` | Unique skill identifier |
| `name` | Human-readable skill name |
| `description` | What the skill does |
| `examples` | Usage examples (natural language) |
| `inputModes` | Input MIME types for this skill |
| `outputModes` | Output MIME types for this skill |
| `tags` | Categorisation tags for discovery |

### 8.3 Agent Cards for Registration

Below are the complete A2A agent cards for each agent in this platform.

#### Agent 1: Marketing Strategy Agent

```json
{
  "protocolVersion": "0.3.0",
  "name": "Marketing Strategy Agent",
  "description": "Receives campaign briefs from stakeholders, parses marketing objectives, captures structured campaign parameters (budget, occasion, frequency), searches for matching audience segments in Salesforce Data Cloud, and hands off to the Segmentation Agent.",
  "url": "${agentregistry.url}/marketing-strategy-agent",
  "version": "1.0.0",
  "provider": {
    "organization": "Campaign Platform Engineering",
    "url": "https://marketing-magic-dc.herokuapp.com"
  },
  "defaultInputModes": ["application/json", "text/plain"],
  "defaultOutputModes": ["application/json", "text/plain"],
  "capabilities": {
    "streaming": false,
    "pushNotifications": true,
    "stateTransitionHistory": true
  },
  "securitySchemes": {
    "slackBotToken": {
      "type": "apiKey",
      "in": "header",
      "name": "Authorization",
      "description": "Slack Bot OAuth token for workspace access"
    }
  },
  "skills": [
    {
      "id": "parse-campaign-brief",
      "name": "Parse Campaign Brief",
      "description": "Interprets a natural language campaign brief to extract objectives, target audience, and key parameters.",
      "examples": [
        "Launch a summer fashion campaign targeting millennials with a $50K budget",
        "Create a re-engagement campaign for churning premium customers"
      ],
      "inputModes": ["text/plain"],
      "outputModes": ["application/json"],
      "tags": ["campaign", "marketing", "brief", "NLP"]
    },
    {
      "id": "capture-campaign-parameters",
      "name": "Capture Campaign Parameters",
      "description": "Opens a structured modal to capture budget, occasion, target segment, and frequency from the Campaign Manager.",
      "examples": [
        "Open the campaign creation form with pre-filled values from the brief"
      ],
      "inputModes": ["application/json"],
      "outputModes": ["application/json"],
      "tags": ["campaign", "modal", "structured-input"]
    },
    {
      "id": "discover-segments",
      "name": "Discover Matching Segments",
      "description": "Searches Salesforce Data Cloud for existing segments that match the campaign brief using LLM-powered semantic matching.",
      "examples": [
        "Find segments matching 'high-value fashion customers with positive sentiment'"
      ],
      "inputModes": ["application/json", "text/plain"],
      "outputModes": ["application/json"],
      "tags": ["segment", "discovery", "data-cloud", "search"]
    }
  ]
}
```

#### Agent 2: Segmentation & Activation Agent

```json
{
  "protocolVersion": "0.3.0",
  "name": "Segmentation & Activation Agent",
  "description": "Manages the complete segment lifecycle: rule recommendation via LLM, semantic member evaluation against 60 enriched profiles, interactive analytics with pie chart drill-downs, person-level inspection, audience preview, segment save/approval routing, and activation sub-workflow routing (Consent → Content → Orchestration).",
  "url": "${agentregistry.url}/segmentation-activation-agent",
  "version": "1.0.0",
  "provider": {
    "organization": "Campaign Platform Engineering",
    "url": "https://marketing-magic-dc.herokuapp.com"
  },
  "defaultInputModes": ["application/json", "text/plain"],
  "defaultOutputModes": ["application/json", "text/plain", "image/svg+xml"],
  "capabilities": {
    "streaming": false,
    "pushNotifications": true,
    "stateTransitionHistory": true
  },
  "skills": [
    {
      "id": "recommend-rules",
      "name": "Recommend Segment Rules",
      "description": "LLM generates inclusion and exclusion rules grounded on Data Cloud tables and synthetic enrichment data, based on a campaign brief.",
      "examples": [
        "Recommend rules for a high-value fashion re-engagement campaign",
        "Suggest exclusion rules to ignore recently purchased customers"
      ],
      "inputModes": ["application/json", "text/plain"],
      "outputModes": ["application/json"],
      "tags": ["segmentation", "rules", "LLM", "recommendation"]
    },
    {
      "id": "interpret-rule",
      "name": "Interpret Natural Language Rule",
      "description": "Parses natural language like 'exclude frustrated customers' into structured inclusion or exclusion rules with field, operator, value, and UI type.",
      "examples": [
        "High churn risk customers",
        "Exclude recent purchases",
        "Ignore frustrated customers"
      ],
      "inputModes": ["text/plain"],
      "outputModes": ["application/json"],
      "tags": ["segmentation", "NLP", "rules"]
    },
    {
      "id": "evaluate-members",
      "name": "Evaluate Segment Members",
      "description": "LLM semantically evaluates all 60 enriched customer profiles against segment rules to determine which qualify as segment members. Uses broad, inclusive matching.",
      "examples": [
        "Evaluate which customers match 'Churn Risk >= High AND Sentiment IN Positive, Neutral'"
      ],
      "inputModes": ["application/json"],
      "outputModes": ["application/json"],
      "tags": ["segmentation", "LLM", "evaluation", "profiles"]
    },
    {
      "id": "segment-analytics",
      "name": "Segment Analytics",
      "description": "Computes pivot distributions (Lifestyle, Purchase Propensity, Churn Risk, CLV, Sentiment, Channel, etc.) from actual segment members and renders interactive charts.",
      "examples": [
        "Show analytics for the current segment with Purchase Propensity, Churn Risk, and Sentiment pivots"
      ],
      "inputModes": ["application/json"],
      "outputModes": ["application/json", "text/plain"],
      "tags": ["analytics", "charts", "segmentation"]
    },
    {
      "id": "inspect-person",
      "name": "Inspect Person in Segment",
      "description": "Checks whether a named individual is present in the LLM-evaluated segment member list and returns their enriched profile summary.",
      "examples": [
        "Is Priya Sharma in this segment?",
        "Inspect David Kim"
      ],
      "inputModes": ["text/plain", "application/json"],
      "outputModes": ["application/json"],
      "tags": ["segmentation", "inspect", "lookup"]
    },
    {
      "id": "segment-preview",
      "name": "Preview Segment Members",
      "description": "Returns up to 10 enriched profiles from the segment member list including name, lifestyle, CLV, sentiment, channel, propensity, churn risk, and top brands.",
      "inputModes": ["application/json"],
      "outputModes": ["application/json"],
      "tags": ["segmentation", "preview", "profiles"]
    },
    {
      "id": "send-for-approval",
      "name": "Send Segment for Approval",
      "description": "Persists the segment, posts an approval request to the #segment-approval channel, and engages the Approval Agent and Senior Marketing Manager.",
      "inputModes": ["application/json"],
      "outputModes": ["application/json"],
      "tags": ["segmentation", "approval", "workflow"]
    },
    {
      "id": "activate-segment",
      "name": "Activate Segment",
      "description": "Initiates the activation sub-workflow: Consent Management → Content Personalisation → Journey Orchestration.",
      "inputModes": ["application/json"],
      "outputModes": ["application/json"],
      "tags": ["activation", "workflow", "consent", "content", "orchestration"]
    },
    {
      "id": "overlap-analysis",
      "name": "Segment Overlap Analysis",
      "description": "Analyses audience overlap between the current segment and other existing segments, presented as a Venn diagram visualisation.",
      "inputModes": ["application/json"],
      "outputModes": ["application/json", "image/svg+xml"],
      "tags": ["segmentation", "analytics", "overlap"]
    }
  ]
}
```

#### Agent 3: Segment Approval Agent

```json
{
  "protocolVersion": "0.3.0",
  "name": "Segment Approval Agent",
  "description": "Validates segment quality and appropriateness from a marketing strategy perspective. Uses LLM to generate an approval recommendation with confidence score. Presents approve/reject workflow to the Senior Marketing Manager. Routes approved segments back to the campaign channel for activation.",
  "url": "${agentregistry.url}/segment-approval-agent",
  "version": "1.0.0",
  "provider": {
    "organization": "Campaign Platform Engineering",
    "url": "https://marketing-magic-dc.herokuapp.com"
  },
  "defaultInputModes": ["application/json", "text/plain"],
  "defaultOutputModes": ["application/json", "text/plain"],
  "capabilities": {
    "streaming": false,
    "pushNotifications": true,
    "stateTransitionHistory": true
  },
  "skills": [
    {
      "id": "validate-segment",
      "name": "Validate Segment",
      "description": "LLM analyses segment rules, audience size, and overlap to generate an approval recommendation with confidence score and reasoning.",
      "examples": [
        "Validate a segment with 52 members targeting high-CLV fashion customers"
      ],
      "inputModes": ["application/json"],
      "outputModes": ["application/json"],
      "tags": ["approval", "validation", "LLM", "segmentation"]
    },
    {
      "id": "approve-segment",
      "name": "Approve Segment",
      "description": "Marks segment as Active, updates audit trail, and notifies the campaign channel that the segment is approved and ready for activation.",
      "inputModes": ["application/json"],
      "outputModes": ["application/json"],
      "tags": ["approval", "workflow", "status"]
    },
    {
      "id": "reject-segment",
      "name": "Reject Segment",
      "description": "Marks segment as Rejected with feedback, updates audit trail, and notifies the campaign channel with rejection reason.",
      "inputModes": ["application/json"],
      "outputModes": ["application/json"],
      "tags": ["approval", "rejection", "workflow"]
    }
  ]
}
```

#### Agent 4: Content Approval Agent

```json
{
  "protocolVersion": "0.3.0",
  "name": "Content Approval Agent",
  "description": "Manages the content personalisation lifecycle: channel consent analysis via LLM, enrichment field selection, personalised content generation with dynamic offer images, and content approval workflow with the Senior Content Specialist.",
  "url": "${agentregistry.url}/content-approval-agent",
  "version": "1.0.0",
  "provider": {
    "organization": "Campaign Platform Engineering",
    "url": "https://marketing-magic-dc.herokuapp.com"
  },
  "defaultInputModes": ["application/json", "text/plain"],
  "defaultOutputModes": ["application/json", "text/plain", "image/svg+xml"],
  "capabilities": {
    "streaming": false,
    "pushNotifications": true,
    "stateTransitionHistory": true
  },
  "skills": [
    {
      "id": "analyse-consent",
      "name": "Analyse Channel Consent",
      "description": "LLM generates consent percentage estimates per communication channel (Email, WhatsApp, SMS, Push Notification, In-App) grounded in Data Cloud channel affinity data.",
      "examples": [
        "Generate consent percentages for a segment of 52 high-value fashion customers"
      ],
      "inputModes": ["application/json"],
      "outputModes": ["application/json"],
      "tags": ["consent", "channels", "LLM", "compliance"]
    },
    {
      "id": "manage-enrichment",
      "name": "Manage Enrichment Fields",
      "description": "Allows selection of profile attributes for content personalisation. Supports conversational addition of new fields (e.g., 'Add Hobbies as an enrichment field').",
      "examples": [
        "Select Name, Loyalty Tier, CLV, Preferred Channel for personalisation",
        "Add Hobbies as an enrichment insight"
      ],
      "inputModes": ["application/json", "text/plain"],
      "outputModes": ["application/json"],
      "tags": ["enrichment", "personalisation", "content"]
    },
    {
      "id": "generate-content",
      "name": "Generate Personalised Content",
      "description": "LLM generates personalised marketing content and a dynamic SVG offer image based on the selected contact's enriched profile, chosen enrichment fields, and campaign context.",
      "examples": [
        "Generate content for Priya Sharma with Loyalty Tier, CLV, and Preferred Channel"
      ],
      "inputModes": ["application/json"],
      "outputModes": ["application/json", "image/svg+xml"],
      "tags": ["content", "LLM", "personalisation", "image"]
    },
    {
      "id": "submit-for-approval",
      "name": "Submit Content for Approval",
      "description": "Sends generated content to the #content-review channel for review by the Senior Content Specialist. Specialist sees read-only view with greyed-out checkboxes.",
      "inputModes": ["application/json"],
      "outputModes": ["application/json"],
      "tags": ["content", "approval", "workflow"]
    },
    {
      "id": "approve-content",
      "name": "Approve Content",
      "description": "Marks content as approved, updates activation audit trail, and triggers handoff to the Orchestration Strategy Agent.",
      "inputModes": ["application/json"],
      "outputModes": ["application/json"],
      "tags": ["content", "approval", "workflow"]
    }
  ]
}
```

#### Agent 5: Orchestration Strategy Agent

```json
{
  "protocolVersion": "0.3.0",
  "name": "Orchestration Strategy Agent",
  "description": "Generates and manages multi-channel journey orchestration flows. Translates natural language strategy prompts into structured flows with entry criteria, decision splits (purchase intent, event triggers, channel affinity), wait events, and channel dispatches (Email, WhatsApp, Push, Meta, Marketo).",
  "url": "${agentregistry.url}/orchestration-strategy-agent",
  "version": "1.0.0",
  "provider": {
    "organization": "Campaign Platform Engineering",
    "url": "https://marketing-magic-dc.herokuapp.com"
  },
  "defaultInputModes": ["application/json", "text/plain"],
  "defaultOutputModes": ["application/json", "text/plain"],
  "capabilities": {
    "streaming": false,
    "pushNotifications": true,
    "stateTransitionHistory": true
  },
  "skills": [
    {
      "id": "generate-flow",
      "name": "Generate Journey Flow",
      "description": "LLM generates a complete orchestration flow from a natural language strategy prompt. Includes entry criteria, decision splits, wait events with configurable durations, and multi-channel dispatches.",
      "examples": [
        "Create a re-engagement flow: send WhatsApp offer, wait 2 days for click, if clicked send email follow-up, if not send push notification, split by channel affinity for final dispatch",
        "Build an abandoned cart recovery journey with email → wait → push → Meta retargeting"
      ],
      "inputModes": ["text/plain", "application/json"],
      "outputModes": ["application/json"],
      "tags": ["orchestration", "journey", "LLM", "flow", "multi-channel"]
    },
    {
      "id": "configure-event",
      "name": "Configure Wait Event",
      "description": "Allows configuration of event triggers (WhatsApp click/read/reply, email open, etc.) with wait duration (hours, days, weeks). Dynamically updates downstream decision split labels.",
      "examples": [
        "Change the wait event to 'WhatsApp read' with a 3-day timeout"
      ],
      "inputModes": ["application/json"],
      "outputModes": ["application/json"],
      "tags": ["orchestration", "events", "configuration"]
    },
    {
      "id": "approve-flow",
      "name": "Approve Journey Flow",
      "description": "Campaign Manager directly approves the orchestration flow. Marks activation as complete and notifies all stakeholders across channels.",
      "inputModes": ["application/json"],
      "outputModes": ["application/json"],
      "tags": ["orchestration", "approval", "workflow"]
    }
  ]
}
```

### 8.4 Agent Network YAML for MuleSoft Agent Broker

To orchestrate all five agents through the MuleSoft Agent Broker, define the following `agent-network.yaml`:

```yaml
brokers:
  campaign-orchestration-broker:
    card:
      protocolVersion: "0.3.0"
      name: Campaign Orchestration Broker
      description: >
        Orchestrates end-to-end marketing campaign workflows across five specialised agents.
        Manages handoffs between campaign creation, audience segmentation, segment approval,
        content personalisation, and journey orchestration. Coordinates both AI agents and
        human-in-the-loop approvals across Slack and Salesforce Data Cloud.
      url: ${agentregistry.url}/campaign-orchestration-broker
      provider:
        organization: Campaign Platform Engineering
        url: https://marketing-magic-dc.herokuapp.com
      defaultInputModes:
        - application/json
        - text/plain
      defaultOutputModes:
        - application/json
        - text/plain
      skills:
        - id: run-campaign-workflow
          name: Execute Campaign Workflow
          description: >
            Orchestrates the complete campaign lifecycle: brief intake → segmentation →
            approval → consent → content → orchestration. Routes to the appropriate
            agent at each phase and manages human approval gates.
          examples:
            - "Launch a summer fashion re-engagement campaign targeting high-value millennials"
            - "Create a new campaign with WhatsApp-first strategy for churning customers"
          inputModes:
            - application/json
            - text/plain
          outputModes:
            - application/json
          tags:
            - campaign
            - orchestration
            - end-to-end
      capabilities:
        streaming: false
        pushNotifications: true
        stateTransitionHistory: true
      version: "1.0.0"

    spec:
      llm:
        ref: anthropic-claude
        configuration:
          model: claude-opus-4-20250514

      instructions:
        - >
          You are the Campaign Orchestration Broker. Your role is to coordinate
          the complete marketing campaign workflow across five specialised agents.
        - >
          Phase 1: Route campaign brief to Marketing Strategy Agent for parsing
          and segment discovery.
        - >
          Phase 2: Hand off to Segmentation & Activation Agent for rule creation,
          member evaluation, analytics, and approval routing.
        - >
          Phase 3: When segment is sent for approval, route to Segment Approval
          Agent and wait for human approval from the Senior Marketing Manager.
        - >
          Phase 4: After approval, route activation to Content Approval Agent
          for consent and content workflows, including human approval from the
          Senior Content Specialist.
        - >
          Phase 5: After content approval, route to Orchestration Strategy Agent
          for journey flow generation and Campaign Manager approval.
        - >
          Always maintain audit trail entries for every agent and human action.
          Ensure bidirectional sync between Slack and Data Cloud at each step.

      links:
        - name: marketing-strategy-agent
        - name: segmentation-activation-agent
        - name: segment-approval-agent
        - name: content-approval-agent
        - name: orchestration-strategy-agent

      maxNumberOfLoops: 50
      taskTimeoutSecs: 120

agents:
  marketing-strategy-agent:
    card:
      name: Marketing Strategy Agent
      description: Campaign brief parsing, objective extraction, segment discovery
      skills:
        - id: parse-campaign-brief
          name: Parse Campaign Brief
          tags: [campaign, NLP]
        - id: discover-segments
          name: Discover Matching Segments
          tags: [segment, discovery]

  segmentation-activation-agent:
    card:
      name: Segmentation & Activation Agent
      description: Segment rule management, LLM member evaluation, analytics, inspect, activation
      skills:
        - id: recommend-rules
          name: Recommend Segment Rules
          tags: [segmentation, LLM]
        - id: evaluate-members
          name: Evaluate Segment Members
          tags: [segmentation, LLM]
        - id: segment-analytics
          name: Segment Analytics
          tags: [analytics]
        - id: inspect-person
          name: Inspect Person
          tags: [inspect, lookup]
        - id: send-for-approval
          name: Send for Approval
          tags: [approval, workflow]
        - id: activate-segment
          name: Activate Segment
          tags: [activation]

  segment-approval-agent:
    card:
      name: Segment Approval Agent
      description: Segment validation, LLM-powered approval recommendation, approve/reject
      skills:
        - id: validate-segment
          name: Validate Segment
          tags: [validation, LLM]
        - id: approve-segment
          name: Approve Segment
          tags: [approval]

  content-approval-agent:
    card:
      name: Content Approval Agent
      description: Consent analysis, content enrichment, LLM content generation, approval
      skills:
        - id: analyse-consent
          name: Analyse Consent
          tags: [consent, compliance]
        - id: generate-content
          name: Generate Content
          tags: [content, LLM, personalisation]
        - id: approve-content
          name: Approve Content
          tags: [approval]

  orchestration-strategy-agent:
    card:
      name: Orchestration Strategy Agent
      description: Journey flow generation, event configuration, flow approval
      skills:
        - id: generate-flow
          name: Generate Journey Flow
          tags: [orchestration, LLM]
        - id: approve-flow
          name: Approve Flow
          tags: [approval]

llmProviders:
  anthropic-claude:
    type: anthropic
    connection:
      ref: anthropic-connection

connections:
  anthropic-connection:
    type: anthropic
    apiKey: ${secure::anthropic.api.key}
```

### 8.5 Discovery Summary — What MuleSoft Needs to Know About Each Agent

| Metadata | Purpose | Source |
|----------|---------|-------|
| **Agent Card (A2A)** | Identity, description, version, provider, capabilities, security | JSON file uploaded to Anypoint Exchange |
| **Skills** | Discoverable capabilities with IDs, descriptions, examples, tags | Part of Agent Card |
| **Input/Output Modes** | MIME types the agent accepts and produces | Part of Agent Card |
| **Endpoint URL** | Where the broker can reach the agent | `url` field in Agent Card |
| **Security Schemes** | How to authenticate (API key, OAuth, Slack token) | `securitySchemes` in Agent Card |
| **Tags** | Categorisation for search and filtering in Exchange | Per-skill tags |
| **Provider** | Organisation and URL for the agent's owner | `provider` in Agent Card |
| **Capabilities** | Streaming, push notifications, state history support | `capabilities` in Agent Card |
| **Protocol Version** | A2A version for interoperability | `protocolVersion` (currently `0.3.0`) |
| **Network Topology** | Which agents connect to which (links) | `agent-network.yaml` spec section |
| **LLM Configuration** | Which model powers the agent's intelligence | `llmProviders` section |
| **Instructions** | Orchestration logic for the broker | `spec.instructions` array |
| **Governance Policies** | PII detection, rate limiting, prompt decoration | Applied via Flex Gateway |

---

## 9. Success Metrics

| Metric | Target |
|--------|--------|
| End-to-end campaign workflow completion | Brief → Approved Journey in < 30 minutes |
| Slack ↔ Data Cloud consistency | 100% — identical data on both surfaces |
| Segment member evaluation accuracy | LLM returns 50+ qualifying members from 60 profiles |
| Agent handoff success rate | 100% — no dropped context between agents |
| Human approval turnaround | < 5 minutes from notification to action |
| Audit trail completeness | Every action (agent + human) logged with timestamp |

---

## 10. Glossary

| Term | Definition |
|------|-----------|
| **A2A** | Agent-to-Agent protocol — open standard for agent interoperability |
| **Agent Card** | JSON metadata describing an agent's identity, capabilities, and skills |
| **Agent Broker** | MuleSoft's intelligent routing service that orchestrates multi-agent workflows |
| **Agent Registry** | Centralised catalog (Anypoint Exchange) for discovering enterprise agents |
| **Agent Fabric** | MuleSoft's platform for managing the complete agentic lifecycle |
| **Flex Gateway** | MuleSoft's high-performance gateway for applying policies to agent traffic |
| **Evaluated Members** | The list of customer profiles determined by LLM to qualify for a segment |
| **Enriched Profile** | Customer profile combining Data Cloud data with synthetic enrichment data |
| **Pivot Data** | Distribution counts for a given attribute across segment members |
| **Handoff** | Transfer of workflow control from one agent to another, or between agent and human |

---

*This document is maintained alongside the codebase at `/PRD.md` and should be updated as new agents or capabilities are added to the platform.*
