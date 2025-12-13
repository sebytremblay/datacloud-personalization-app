# Multi-Agent Architecture Process Flowchart

This repository contains a comprehensive flowchart visualizing the multi-agent architecture for marketing automation, featuring analytical engines, engagement engines, and external MCP tools.

## Architecture Overview

The flowchart below illustrates the complete process flow from data analysis to customer activation:

```mermaid
%%{init: {'theme': 'base', 'themeVariables': { 
    'primaryColor': '#E3F2FD',
    'primaryTextColor': '#1565C0',
    'primaryBorderColor': '#1976D2',
    'lineColor': '#424242',
    'secondaryColor': '#F3E5F5',
    'tertiaryColor': '#E8F5E9',
    'background': '#FFFFFF',
    'mainBkg': '#FFFFFF',
    'secondBkg': '#F5F5F5',
    'textColor': '#212121',
    'edgeLabelBackground': '#FFFFFF',
    'clusterBkg': '#FAFAFA',
    'clusterBorder': '#424242',
    'defaultLinkColor': '#424242',
    'titleColor': '#1565C0'
}, 'flowchart': {
    'nodeSpacing': 80,
    'rankSpacing': 100,
    'curve': 'basis',
    'padding': 10,
    'useMaxWidth': false
}}}
graph TB
    %% ============================================
    %% STYLING CLASSES
    %% ============================================
    classDef dataStore fill:#E1F5FE,stroke:#0277BD,stroke-width:3px,color:#01579B,font-weight:bold
    classDef llmAgent fill:#F3E5F5,stroke:#7B1FA2,stroke-width:3px,color:#4A148C,font-weight:bold,font-size:14px
    classDef dataGraph fill:#E8F5E9,stroke:#388E3C,stroke-width:3px,color:#1B5E20,font-weight:bold
    classDef router fill:#FFF3E0,stroke:#F57C00,stroke-width:3px,color:#E65100,font-weight:bold
    classDef externalAPI fill:#FCE4EC,stroke:#C2185B,stroke-width:3px,color:#880E4F,font-weight:bold
    classDef adPlatform fill:#E3F2FD,stroke:#1976D2,stroke-width:3px,color:#0D47A1,font-weight:bold
    classDef biAPI fill:#B2EBF2,stroke:#00BCD4,stroke-width:3px,color:#006064,font-weight:bold
    classDef channel fill:#E0E0E0,stroke:#757575,stroke-width:3px,color:#424242,font-weight:bold

    %% ============================================
    %% EXTERNAL ECOSYSTEM (MCP TOOLS) - LEFT SIDE
    %% ============================================
    subgraph External["🌍 External Ecosystem (MCP Tools)"]
        direction TB
        
        subgraph ContentTools["🎨 Content & Asset Generation"]
            direction TB
            GenAI_Image{{"🎨 Generative Image Model API<br/>(DALL-E/Stable Diffusion)"}}
        end
        
        subgraph AdPlatforms["📈 Advertising Platforms"]
            direction TB
            GoogleAds{{"🔵 Google Ads MCP"}}
            MetaAds{{"📘 Meta Ads MCP"}}
            LinkedInAds{{"💼 LinkedIn Ads MCP"}}
        end
        
        subgraph BusinessData["📊 Business Intelligence"]
            direction TB
            LiveAPI_Inventory{{"📦 Live Inventory API"}}
            WeatherAPI{{"🌤️ Weather Data API"}}
        end
    end

    %% ============================================
    %% STACK B: ENGAGEMENT ENGINE (CENTER)
    %% ============================================
    subgraph StackB["⚡ Stack B: Engagement Engine (Salesforce Data Cloud)"]
        direction TB
        Profile360Graph[("🌐 Profile 360<br/>Temporal Graph")]
        MCPRouter{"🔀 MCP Router<br/>/ Gateway"}
        ActAgent["🤖 Activation & Content Agent<br/>(LLM)"]
    end

    %% ============================================
    %% ACTIVATION CHANNELS (BOTTOM)
    %% ============================================
    subgraph Activation["📤 Activation Channels"]
        direction TB
        MarketingCloud[📧 Marketing Cloud]
        PaidMedia[💰 Paid Media]
        SocialMedia[📱 Social Media]
    end

    %% ============================================
    %% DATA SOURCES (FAR RIGHT)
    %% ============================================
    subgraph DataSources["📥 Signals from Edge"]
        direction TB
        IoT["📡 IoT Devices"]
        CSLogs["📋 CS Logs"]
        SocialInteractions["💬 Social Media<br/>Interactions"]
    end

    %% ============================================
    %% STACK A: ANALYTICAL ENGINE (FAR RIGHT)
    %% ============================================
    subgraph StackA["📊 Stack A: Analytical Engine (Snowflake/GBQ)"]
        direction TB
        DW[("🗄️ Deep Analytical<br/>Data Store")]
        StratAgent["🧠 Marketing Strategy Agent<br/>(LLM)"]
        DW -->|"Historical Analysis<br/>& Modeling"| StratAgent
    end

    %% ============================================
    %% MAIN FLOW CONNECTIONS
    %% ============================================
    
    %% Stack A internal
    %% (DW --> StratAgent) - defined above
    
    %% Zero Copy In from Deep Analytical Data Store
    DW -.->|"Zero Copy In (BYOL)"| Profile360Graph
    
    %% Data sources feed into Profile 360
    IoT -->|"Sensor Data"| Profile360Graph
    CSLogs -->|"Support History"| Profile360Graph
    SocialInteractions -->|"Engagement Data"| Profile360Graph
    
    %% Step 1: Strategy to Profile 360
    StratAgent -.->|"Zero-Copy Federated Query"| Profile360Graph
    
    %% Step 1a: Strategy requests campaign performance
    StratAgent -->|"Request Campaign<br/>Performance"| MCPRouter
    
    %% Step 1b: MCP Router queries ad platforms
    MCPRouter -->|"Query"| GoogleAds
    MCPRouter -->|"Query"| MetaAds
    MCPRouter -->|"Query"| LinkedInAds
    
    %% Step 1c: Ad platforms respond
    GoogleAds -.->|"Metrics"| MCPRouter
    MetaAds -.->|"Analytics"| MCPRouter
    LinkedInAds -.->|"Insights"| MCPRouter
    
    %% Step 1d: MCP Router returns to Strategy
    MCPRouter -->|"Aggregated<br/>Insights"| StratAgent
    
    %% Step 2: Strategy to Activation Agent
    StratAgent ==>|"A2A Protocol:<br/>Campaign Intent"| ActAgent
    
    %% Step 3: Profile 360 to Activation Agent
    Profile360Graph ==>|"Deep Profile Resolve"| ActAgent

    %% Step 4: Image Generation Flow
    ActAgent -->|"Generate Image"| MCPRouter
    MCPRouter -->|"Request"| GenAI_Image
    GenAI_Image -.->|"Image URL"| MCPRouter
    MCPRouter -.->|"Asset"| ActAgent

    %% Step 5: Inventory Check Flow
    ActAgent -->|"Check Stock"| MCPRouter
    MCPRouter -->|"Query"| LiveAPI_Inventory
    LiveAPI_Inventory -.->|"Status"| MCPRouter
    MCPRouter -.->|"Data"| ActAgent

    %% Step 5d: Weather Context Flow
    ActAgent -->|"Get Weather"| MCPRouter
    MCPRouter -->|"Query"| WeatherAPI
    WeatherAPI -.->|"Conditions"| MCPRouter
    MCPRouter -.->|"Context"| ActAgent

    %% Step 6: Content Assembly
    ActAgent -.->|"Assemble Email"| ActAgent
    
    %% Step 7: Channel Activation
    ActAgent ==>|"Activate Channel"| MarketingCloud
    ActAgent ==>|"Activate Channel"| PaidMedia
    ActAgent ==>|"Activate Channel"| SocialMedia

    %% ============================================
    %% APPLY STYLING CLASSES
    %% ============================================
    class DW dataStore
    class StratAgent,ActAgent llmAgent
    class Profile360Graph dataGraph
    class IoT,CSLogs,SocialInteractions dataStore
    class MCPRouter router
    class GenAI_Image externalAPI
    class LiveAPI_Inventory,WeatherAPI biAPI
    class GoogleAds,MetaAds,LinkedInAds adPlatform
    class MarketingCloud,PaidMedia,SocialMedia channel

    %% ============================================
    %% LINK STYLING - Colors match destination component
    %% ============================================
    %% 0: DW --> StratAgent (Data Store to LLM Agent - purple, request)
    linkStyle 0 stroke-width:2px,stroke:#7B1FA2,color:#7B1FA2
    
    %% 1: DW -.-> Profile360Graph (Zero Copy - green, dotted, thin)
    linkStyle 1 stroke-width:1.5px,stroke:#388E3C,stroke-dasharray: 2 2,color:#388E3C
    
    %% 2-4: Data sources --> Profile360Graph (Data flow to Profile 360 - green, solid, thick)
    linkStyle 2 stroke-width:4px,stroke:#388E3C,color:#388E3C
    linkStyle 3 stroke-width:4px,stroke:#388E3C,color:#388E3C
    linkStyle 4 stroke-width:4px,stroke:#388E3C,color:#388E3C
    
    %% 5: StratAgent -.-> Profile360Graph (Zero Copy - green, dotted, thin)
    linkStyle 5 stroke-width:1.5px,stroke:#388E3C,stroke-dasharray: 2 2,color:#388E3C
    
    %% 6: StratAgent --> MCPRouter (Request to Router - orange, solid, thin)
    linkStyle 6 stroke-width:2px,stroke:#F57C00,color:#F57C00
    
    %% 7-9: MCPRouter --> Ad Platforms (Query to Ad Platforms - blue, solid, thin)
    linkStyle 7 stroke-width:2px,stroke:#1976D2,color:#1976D2
    linkStyle 8 stroke-width:2px,stroke:#1976D2,color:#1976D2
    linkStyle 9 stroke-width:2px,stroke:#1976D2,color:#1976D2
    
    %% 10-12: Ad Platforms -.-> MCPRouter (Response to Router - orange, dashed)
    linkStyle 10 stroke-width:3px,stroke:#F57C00,stroke-dasharray: 5 5,color:#F57C00
    linkStyle 11 stroke-width:3px,stroke:#F57C00,stroke-dasharray: 5 5,color:#F57C00
    linkStyle 12 stroke-width:3px,stroke:#F57C00,stroke-dasharray: 5 5,color:#F57C00
    
    %% 13: MCPRouter --> StratAgent (Response to LLM Agent - purple, solid, thin)
    linkStyle 13 stroke-width:2px,stroke:#7B1FA2,color:#7B1FA2
    
    %% 14: StratAgent ==> ActAgent (A2A Protocol to LLM Agent - purple, thick)
    linkStyle 14 stroke-width:4px,stroke:#7B1FA2,color:#7B1FA2
    
    %% 15: Profile360Graph ==> ActAgent (Deep Profile Resolve to LLM Agent - purple, thick)
    linkStyle 15 stroke-width:4px,stroke:#7B1FA2,color:#7B1FA2
    
    %% 16: ActAgent --> MCPRouter (Request to Router - orange, solid, thin)
    linkStyle 16 stroke-width:2px,stroke:#F57C00,color:#F57C00
    
    %% 17: MCPRouter --> GenAI_Image (Query to External API - pink, solid, thin)
    linkStyle 17 stroke-width:2px,stroke:#C2185B,color:#C2185B
    
    %% 18: GenAI_Image -.-> MCPRouter (Response to Router - orange, dashed)
    linkStyle 18 stroke-width:3px,stroke:#F57C00,stroke-dasharray: 5 5,color:#F57C00
    
    %% 19: MCPRouter -.-> ActAgent (Response to LLM Agent - purple, dashed)
    linkStyle 19 stroke-width:3px,stroke:#7B1FA2,stroke-dasharray: 5 5,color:#7B1FA2
    
    %% 20: ActAgent --> MCPRouter (Request to Router - orange, solid, thin)
    linkStyle 20 stroke-width:2px,stroke:#F57C00,color:#F57C00
    
    %% 21: MCPRouter --> LiveAPI_Inventory (Query to BI API - cyan, solid, thin)
    linkStyle 21 stroke-width:2px,stroke:#00BCD4,color:#00BCD4
    
    %% 22: LiveAPI_Inventory -.-> MCPRouter (Response to Router - orange, dashed)
    linkStyle 22 stroke-width:3px,stroke:#F57C00,stroke-dasharray: 5 5,color:#F57C00
    
    %% 23: MCPRouter -.-> ActAgent (Response to LLM Agent - purple, dashed)
    linkStyle 23 stroke-width:3px,stroke:#7B1FA2,stroke-dasharray: 5 5,color:#7B1FA2
    
    %% 24: ActAgent --> MCPRouter (Request to Router - orange, solid, thin)
    linkStyle 24 stroke-width:2px,stroke:#F57C00,color:#F57C00
    
    %% 25: MCPRouter --> WeatherAPI (Query to BI API - cyan, solid, thin)
    linkStyle 25 stroke-width:2px,stroke:#00BCD4,color:#00BCD4
    
    %% 26: WeatherAPI -.-> MCPRouter (Response to Router - orange, dashed)
    linkStyle 26 stroke-width:3px,stroke:#F57C00,stroke-dasharray: 5 5,color:#F57C00
    
    %% 27: MCPRouter -.-> ActAgent (Response to LLM Agent - purple, dashed)
    linkStyle 27 stroke-width:3px,stroke:#7B1FA2,stroke-dasharray: 5 5,color:#7B1FA2
    
    %% 28: ActAgent -.-> ActAgent (Internal processing - purple, dashed)
    linkStyle 28 stroke-width:3px,stroke:#7B1FA2,stroke-dasharray: 5 5,color:#7B1FA2
    
    %% 29-31: ActAgent ==> Activation Channels (Activate to Channels - gray, thick)
    linkStyle 29 stroke-width:4px,stroke:#757575,color:#757575
    linkStyle 30 stroke-width:4px,stroke:#757575,color:#757575
    linkStyle 31 stroke-width:4px,stroke:#757575,color:#757575

    %% ============================================
    %% CONTAINER BORDER STYLING
    %% ============================================
    style StackA stroke-width:5px,stroke:#1976D2
    style StackB stroke-width:5px,stroke:#1976D2
    style External stroke-width:5px,stroke:#1976D2
    style Activation stroke-width:5px,stroke:#1976D2
    style ContentTools stroke-width:4px,stroke:#1976D2
    style BusinessData stroke-width:4px,stroke:#00BCD4
    style AdPlatforms stroke-width:4px,stroke:#1976D2
    style DataSources stroke-width:4px,stroke:#388E3C

```

## Detailed Architecture Description

### Overview

This flowchart illustrates a comprehensive **Marketing Automation System** built on a multi-agent architecture that leverages Large Language Models (LLMs) to orchestrate intelligent marketing campaigns. The system integrates real-time customer data, historical analytics, external APIs, and multiple activation channels to deliver personalized, context-aware marketing experiences.

### Architecture Components

#### Stack A: Analytical Engine (Snowflake/GBQ)
Located on the far right of the diagram, this stack handles deep data analysis and strategic decision-making:

- **Deep Analytical Data Store**: A historical data repository that stores long-term analytical data for trend analysis and modeling
- **Marketing Strategy Agent (LLM)**: An AI-powered agent that analyzes historical data, formulates campaign strategies, and makes strategic marketing decisions

#### Stack B: Engagement Engine (Salesforce Data Cloud)
The central engagement platform that orchestrates real-time customer interactions:

- **Profile 360 Temporal Graph**: A unified, time-series customer profile that aggregates data from multiple sources (IoT, social media, customer service logs) to create a comprehensive customer view
- **MCP Router / Gateway**: A central orchestration hub that routes requests between agents and external MCP (Model Context Protocol) tools
- **Activation & Content Agent (LLM)**: An AI agent responsible for generating personalized content, checking real-time conditions (inventory, weather), and activating marketing channels

#### Signals from Edge
Data sources positioned on the far right that feed real-time signals into the system:

- **IoT Devices**: Sensor data from connected devices
- **CS Logs**: Customer service interaction history
- **Social Media Interactions**: Engagement data from social platforms

#### External Ecosystem (MCP Tools)
Located on the left side, this ecosystem provides external capabilities organized into three categories:

**Content & Asset Generation**
- **Generative Image Model API**: Creates custom images using DALL-E or Stable Diffusion for marketing content

**Advertising Platforms**
- **Google Ads MCP**: Campaign performance metrics and insights
- **Meta Ads MCP**: Facebook and Instagram advertising analytics
- **LinkedIn Ads MCP**: B2B campaign performance data

**Business Intelligence**
- **Live Inventory API**: Real-time stock and inventory status
- **Weather Data API**: Location-based weather conditions for contextual personalization

#### Activation Channels
Located at the bottom, these are the delivery mechanisms for marketing content:

- **Marketing Cloud**: Email marketing platform
- **Paid Media**: Paid advertising channels
- **Social Media**: Social media marketing channels

### Data Flow and Process

#### 1. Data Ingestion and Profile Building
- **Signals from Edge** (IoT, CS Logs, Social Media) send real-time data to the **Profile 360 Temporal Graph** via thick green arrows (data flow)
- **Deep Analytical Data Store** sends historical data to **Profile 360** via a dotted green arrow (Zero Copy In - BYOL)
- The **Profile 360 Temporal Graph** aggregates all customer signals into a unified temporal profile

#### 2. Strategic Analysis
- **Deep Analytical Data Store** provides historical analysis and modeling to the **Marketing Strategy Agent**
- **Marketing Strategy Agent** performs a Zero-Copy Federated Query to **Profile 360** (dotted green arrow) to access customer data without data duplication
- **Marketing Strategy Agent** requests campaign performance data from advertising platforms via the **MCP Router**
- The **MCP Router** queries Google Ads, Meta Ads, and LinkedIn Ads, receiving metrics, analytics, and insights back
- Aggregated insights are returned to the **Marketing Strategy Agent** for strategic decision-making

#### 3. Campaign Intent and Activation
- **Marketing Strategy Agent** sends campaign intent to the **Activation & Content Agent** via A2A Protocol (thick purple arrow)
- **Profile 360 Temporal Graph** provides deep profile resolution to the **Activation & Content Agent** (thick purple arrow)

#### 4. Content Generation and Context Gathering
The **Activation & Content Agent** orchestrates multiple operations through the **MCP Router**:

- **Image Generation**: Requests custom images from the Generative Image Model API
- **Inventory Check**: Queries Live Inventory API for stock availability
- **Weather Context**: Retrieves location-based weather data from Weather Data API
- All responses flow back through the **MCP Router** to the **Activation & Content Agent**

#### 5. Content Assembly and Delivery
- **Activation & Content Agent** assembles the final marketing content (email, ads, etc.) using all gathered context
- The agent activates the appropriate channels:
  - **Marketing Cloud** for email delivery
  - **Paid Media** for advertising campaigns
  - **Social Media** for social marketing

### Arrow Styles and Conventions

#### Arrow Styles
- **Thick Solid Lines (4px)**: Data flow from edge sources to Profile 360
- **Thin Solid Lines (2px)**: Requests and queries between components
- **Dashed Lines (3px)**: Responses and data returns
- **Dotted Lines (1.5px)**: Zero Copy operations (federated queries, BYOL data transfer)
- **Thick Lines (4px)**: Major protocol interactions (A2A Protocol, Deep Profile Resolve, Channel Activation)

#### Arrow Colors (Match Destination Component)
- **Orange**: Arrows to/from MCP Router
- **Green**: Arrows to/from Profile 360 and Data Sources
- **Purple**: Arrows to/from LLM Agents
- **Cyan**: Arrows to/from Business Intelligence APIs
- **Blue**: Arrows to/from Data Store and Ad Platforms
- **Pink**: Arrows to/from Content Generation APIs
- **Gray**: Arrows to Activation Channels

### Key Technologies and Patterns

#### Zero-Copy Architecture
The system implements zero-copy data sharing patterns:
- **Zero Copy In (BYOL)**: Direct data transfer from Deep Analytical Data Store to Profile 360 without duplication
- **Zero-Copy Federated Query**: Direct query access from Marketing Strategy Agent to Profile 360 without data movement

#### Agent-to-Agent (A2A) Protocol
A communication protocol between LLM agents that enables:
- Strategic intent transmission from Marketing Strategy Agent to Activation & Content Agent
- Structured data exchange between AI agents

#### Model Context Protocol (MCP)
The MCP Router acts as a gateway that:
- Abstracts external API complexity
- Provides unified interface for LLM agents to access external tools
- Routes requests and aggregates responses from multiple MCP services

### System Benefits

1. **Real-Time Personalization**: Combines historical analytics with real-time customer signals for dynamic personalization
2. **Intelligent Orchestration**: LLM agents make context-aware decisions about content, timing, and channel selection
3. **Scalable Architecture**: Zero-copy patterns and federated queries minimize data duplication and improve efficiency
4. **Comprehensive Context**: Integrates multiple data sources (IoT, social, service, inventory, weather) for rich contextual understanding
5. **Multi-Channel Activation**: Supports email, paid media, and social media channels through a unified activation system
