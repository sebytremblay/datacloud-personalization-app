# Multi-Agent Architecture Process Flowchart - Description

## Overview

This flowchart illustrates a comprehensive **Marketing Automation System** built on a multi-agent architecture that leverages Large Language Models (LLMs) to orchestrate intelligent marketing campaigns. The system integrates real-time customer data, historical analytics, external APIs, and multiple activation channels to deliver personalized, context-aware marketing experiences.

## Architecture Components

### Stack A: Analytical Engine (Snowflake/GBQ)
Located on the far right of the diagram, this stack handles deep data analysis and strategic decision-making:

- **Deep Analytical Data Store**: A historical data repository that stores long-term analytical data for trend analysis and modeling
- **Marketing Strategy Agent (LLM)**: An AI-powered agent that analyzes historical data, formulates campaign strategies, and makes strategic marketing decisions

### Stack B: Engagement Engine (Salesforce Data Cloud)
The central engagement platform that orchestrates real-time customer interactions:

- **Profile 360 Temporal Graph**: A unified, time-series customer profile that aggregates data from multiple sources (IoT, social media, customer service logs) to create a comprehensive customer view
- **MCP Router / Gateway**: A central orchestration hub that routes requests between agents and external MCP (Model Context Protocol) tools
- **Activation & Content Agent (LLM)**: Builds audience segments from campaign debriefs, derives psychographic insights from Profile 360, pulls external context (weather, inventory, location) via MCP tools, and uses these inputs for segment filters, enrichment, and dynamic personalized content; it next routes to the Approval Agent for segment/content approval, and finally sends approved payloads to the Orchestration Agent
- **Approval Agent (LLM)**: Approves segment strategy from the Activation & Content Agent and validates enrichment/personalization content from MCP tools
- **Orchestration Agent (LLM)**: An AI agent that learns from campaign debriefs, uses segment + activation enrichment assets, and generates multi-channel journey orchestration flows

### Signals from Edge
Data sources positioned on the far right that feed real-time signals into the system:

- **IoT Devices**: Sensor data from connected devices
- **CS Logs**: Customer service interaction history
- **Social Media Interactions**: Engagement data from social platforms

### External Ecosystem (MCP Tools)
Located on the left side, this ecosystem provides external capabilities organized into three categories:

#### Content & Asset Generation
- **Generative Image Model API**: Creates custom images using DALL-E or Stable Diffusion for marketing content

#### Advertising Platforms
- **Google Ads MCP**: Campaign performance metrics and insights
- **Meta Ads MCP**: Facebook and Instagram advertising analytics
- **LinkedIn Ads MCP**: B2B campaign performance data

#### Business Intelligence
- **Live Inventory API**: Real-time stock and inventory status
- **Weather Data API**: Location-based weather conditions for contextual personalization

### Activation Channels
Located at the bottom, these are the delivery mechanisms for marketing content:

- **Marketing Cloud**: Email marketing platform
- **Paid Media**: Paid advertising channels
- **Social Media**: Social media marketing channels

## Data Flow and Process

### 1. Data Ingestion and Profile Building
- **Signals from Edge** (IoT, CS Logs, Social Media) send real-time data to the **Profile 360 Temporal Graph** via thick green arrows (data flow)
- **Deep Analytical Data Store** sends historical data to **Profile 360** via a dotted green arrow (Zero Copy In - BYOL)
- The **Profile 360 Temporal Graph** aggregates all customer signals into a unified temporal profile

### 2. Strategic Analysis
- **Deep Analytical Data Store** provides historical analysis and modeling to the **Marketing Strategy Agent**
- **Marketing Strategy Agent** performs a Zero-Copy Federated Query to **Profile 360** (dotted green arrow) to access customer data without data duplication
- **Marketing Strategy Agent** requests campaign performance data from advertising platforms via the **MCP Router**
- The **MCP Router** queries Google Ads, Meta Ads, and LinkedIn Ads, receiving metrics, analytics, and insights back
- Aggregated insights are returned to the **Marketing Strategy Agent** for strategic decision-making

### 3. Campaign Intent and Activation
- **Marketing Strategy Agent** sends campaign intent to the **Activation & Content Agent** via A2A Protocol (thick purple arrow)
- **Profile 360 Temporal Graph** provides deep profile resolution to the **Activation & Content Agent** (thick purple arrow)
- **Activation & Content Agent** creates audience segments from the campaign debrief and psychographic insights, enriched with MCP context for segment filters and personalization
- **Activation & Content Agent** shares segment strategy, enrichment, and personalization artifacts with the **Approval Agent** via A2A Protocol
- **Approval Agent** returns approval signals and guardrails to the **Activation & Content Agent** via A2A Protocol
- **Marketing Strategy Agent** sends campaign debriefs to the **Orchestration Agent** via A2A Protocol
- **Activation & Content Agent** provides approved, enriched audience segments and content payloads to the **Orchestration Agent** via A2A Protocol

### 4. Content Generation and Context Gathering
The **Activation & Content Agent** orchestrates multiple operations through the **MCP Router**:

- **Image Generation**: Requests custom images from the Generative Image Model API
- **Inventory Check**: Queries Live Inventory API for stock availability
- **Weather Context**: Retrieves location-based weather data from Weather Data API
- **Location Coordinates**: Retrieves geo coordinates and regional context from MCP tools
- All responses flow back through the **MCP Router** to the **Activation & Content Agent**

### 5. Content Assembly and Delivery
- **Activation & Content Agent** assembles the final marketing content (email, ads, etc.) using all gathered context
- The orchestration flow activates the appropriate channels:
  - **Marketing Cloud** for email delivery
  - **Paid Media** for advertising campaigns
  - **Social Media** for social marketing

### 6. Journey Orchestration and Multi-Channel Flow
- **Orchestration Agent** generates a multi-channel journey flow and hands off activated content to the corresponding channels
- Example orchestration prompt: "Split the audience by a decision split on Purchase Intent into two groups. Activate group 1 (higher purchase intent) to Marketing Cloud - WhatsApp using the Dispatch element to the corresponding connector. Wait for WhatsApp click event for group 1. If no event for 2 days, activate to Adtech - Meta. If there is an event, activate to Marketing Cloud - Email. Activate group 2 to TTD."

## Arrow Styles and Conventions

### Arrow Styles
- **Thick Solid Lines (4px)**: Data flow from edge sources to Profile 360
- **Thin Solid Lines (2px)**: Requests and queries between components
- **Dashed Lines (3px)**: Responses and data returns
- **Dotted Lines (1.5px)**: Zero Copy operations (federated queries, BYOL data transfer)
- **Thick Lines (4px)**: Major protocol interactions (A2A Protocol, Deep Profile Resolve, Channel Activation)

### Arrow Colors (Match Destination Component)
- **Orange**: Arrows to/from MCP Router
- **Green**: Arrows to/from Profile 360 and Data Sources
- **Purple**: Arrows to/from LLM Agents
- **Cyan**: Arrows to/from Business Intelligence APIs
- **Blue**: Arrows to/from Data Store and Ad Platforms
- **Pink**: Arrows to/from Content Generation APIs
- **Gray**: Arrows to Activation Channels

## Key Technologies and Patterns

### Zero-Copy Architecture
The system implements zero-copy data sharing patterns:
- **Zero Copy In (BYOL)**: Direct data transfer from Deep Analytical Data Store to Profile 360 without duplication
- **Zero-Copy Federated Query**: Direct query access from Marketing Strategy Agent to Profile 360 without data movement

### Agent-to-Agent (A2A) Protocol
A communication protocol between LLM agents that enables:
- Strategic intent transmission from Marketing Strategy Agent to Activation & Content Agent
- Approval and compliance feedback between Activation & Content Agent and Approval Agent
- Orchestration inputs from Marketing Strategy Agent and Activation & Content Agent into Orchestration Agent
- Structured data exchange between AI agents

### Model Context Protocol (MCP)
The MCP Router acts as a gateway that:
- Abstracts external API complexity
- Provides unified interface for LLM agents to access external tools
- Routes requests and aggregates responses from multiple MCP services

## System Benefits

1. **Real-Time Personalization**: Combines historical analytics with real-time customer signals for dynamic personalization
2. **Intelligent Orchestration**: LLM agents make context-aware decisions about content, timing, and channel selection
3. **Scalable Architecture**: Zero-copy patterns and federated queries minimize data duplication and improve efficiency
4. **Comprehensive Context**: Integrates multiple data sources (IoT, social, service, inventory, weather) for rich contextual understanding
5. **Multi-Channel Activation**: Supports email, paid media, and social media channels through a unified activation system







