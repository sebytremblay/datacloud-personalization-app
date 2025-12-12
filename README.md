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
    'clusterBorder': '#BDBDBD',
    'defaultLinkColor': '#424242',
    'titleColor': '#1565C0',
    'actorBorder': '#1976D2',
    'actorBkg': '#E3F2FD',
    'actorTextColor': '#0D47A1',
    'actorLineColor': '#1976D2',
    'signalColor': '#424242',
    'signalTextColor': '#424242',
    'labelBoxBkgColor': '#E3F2FD',
    'labelBoxBorderColor': '#1976D2',
    'labelTextColor': '#1565C0',
    'loopTextColor': '#1565C0',
    'noteBorderColor': '#FFA726',
    'noteBkgColor': '#FFF9C4',
    'noteTextColor': '#424242',
    'activationBorderColor': '#1976D2',
    'activationBkgColor': '#BBDEFB',
    'sequenceNumberColor': '#FFFFFF',
    'sectionBkgColor': '#E8EAF6',
    'altBkgColor': '#F3E5F5',
    'altBkgColor2': '#E8F5E9',
    'cScale0': '#E3F2FD',
    'cScale1': '#BBDEFB',
    'cScale2': '#90CAF9'
}}}%%
graph TB
    %% Styling classes for different node types
    classDef dataStore fill:#E1F5FE,stroke:#0277BD,stroke-width:3px,color:#01579B,font-weight:bold
    classDef llmAgent fill:#F3E5F5,stroke:#7B1FA2,stroke-width:3px,color:#4A148C,font-weight:bold,font-size:14px
    classDef dataGraph fill:#E8F5E9,stroke:#388E3C,stroke-width:3px,color:#1B5E20,font-weight:bold
    classDef router fill:#FFF3E0,stroke:#F57C00,stroke-width:3px,color:#E65100,font-weight:bold
    classDef externalAPI fill:#FCE4EC,stroke:#C2185B,stroke-width:3px,color:#880E4F,font-weight:bold
    classDef channel fill:#E0F2F1,stroke:#00796B,stroke-width:3px,color:#004D40,font-weight:bold

    subgraph StackA["📊 Stack A: Analytical Engine (Snowflake/GBQ)"]
        direction TB
        DW[("🗄️ Deep Analytical<br/>Data Store")]
        StratAgent["🧠 Marketing Strategy Agent<br/>(LLM)"]
        DW -->|"Historical Analysis<br/>& Modeling"| StratAgent
    end

    subgraph StackB["⚡ Stack B: Engagement Engine (Salesforce Data Cloud)"]
        direction TB
        DCGraph[("🌐 Customer 360 Graph<br/>(IoT, Social, CS Logs, Identity)")]
        ActAgent["🤖 Activation & Content Agent<br/>(LLM)"]
        MCPRouter{"🔀 MCP Router<br/>/ Gateway"}
    end

    subgraph External["🌍 External Ecosystem (MCP Tools)"]
        direction LR
        GenAI_Image[("🎨 Generative Image Model API<br/>(DALL-E/Stable Diffusion)")]
        LiveAPI_Inventory[("📦 Live Inventory API")]
    end

    subgraph Activation["📤 Activation Channels"]
        EmailMTPE[("📧 Marketing Cloud MTA")]
    end

    %% Main Flow Connections
    StratAgent -.->|"1️⃣ Zero-Copy Federated Query<br/>(Cohort Analysis)"| DCGraph
    StratAgent ==>|"2️⃣ A2A Protocol:<br/>Campaign Intent & Constraints"| ActAgent
    DCGraph ==>|"3️⃣ Deep Profile Resolve<br/>(IoT/Social Signals)"| ActAgent

    %% MCP Tool Usage Flow
    ActAgent -->|"4️⃣ MCP Tool Call:<br/>Generate Bespoke Image"| MCPRouter
    MCPRouter -->|"4a. Route Request<br/>with Prompt"| GenAI_Image
    GenAI_Image -->|"4b. Return Generated<br/>Image URL"| MCPRouter
    MCPRouter -->|"4c. Hand back<br/>Asset URL"| ActAgent

    ActAgent -->|"5️⃣ MCP Tool Call:<br/>Check Stock"| MCPRouter
    MCPRouter -->|"5a. API Query"| LiveAPI_Inventory
    LiveAPI_Inventory -->|"5b. Stock Status"| MCPRouter

    %% Assembly & Activation
    ActAgent -.->|"6️⃣ Assemble Multimedia Email<br/>(Text + Image)"| ActAgent
    ActAgent ==>|"7️⃣ Activate Optimal Channel<br/>(Send Email)"| EmailMTPE

    %% Apply styling classes
    class DW dataStore
    class StratAgent,ActAgent llmAgent
    class DCGraph dataGraph
    class MCPRouter router
    class GenAI_Image,LiveAPI_Inventory externalAPI
    class EmailMTPE channel

    %% Enhanced link styling
    linkStyle 0 stroke-width:3px,stroke:#0277BD,color:#0277BD
    linkStyle 1 stroke-width:4px,stroke:#7B1FA2,stroke-dasharray: 8 4,color:#7B1FA2
    linkStyle 2 stroke-width:4px,stroke:#388E3C,stroke-dasharray: 8 4,color:#388E3C
    linkStyle 3 stroke-width:3px,stroke:#F57C00,color:#F57C00
    linkStyle 4 stroke-width:2px,stroke:#C2185B,color:#C2185B
    linkStyle 5 stroke-width:2px,stroke:#C2185B,color:#C2185B
    linkStyle 6 stroke-width:3px,stroke:#F57C00,color:#F57C00
    linkStyle 7 stroke-width:3px,stroke:#F57C00,color:#F57C00
    linkStyle 8 stroke-width:2px,stroke:#C2185B,color:#C2185B
    linkStyle 9 stroke-width:2px,stroke:#C2185B,color:#C2185B
    linkStyle 10 stroke-width:3px,stroke:#7B1FA2,stroke-dasharray: 5 5,color:#7B1FA2
    linkStyle 11 stroke-width:4px,stroke:#00796B,color:#00796B
```

## Component Legend

### Color-Coded Components

- **🔵 Blue (Data Stores)**: Deep Analytical Data Store - Historical data repositories
- **🟣 Purple (LLM Agents)**: AI-powered agents for strategy and activation
- **🟢 Green (Data Graphs)**: Customer 360 Graph with real-time signals
- **🟠 Orange (Routers)**: MCP Router/Gateway for tool orchestration
- **🔴 Pink (External APIs)**: Third-party services and APIs
- **🟢 Teal (Channels)**: Activation and delivery channels

### Flow Types

- **Solid Thick Lines (==>)**: Primary data flow and protocol communications
- **Dashed Lines (-.->)**: Federated queries and internal processing
- **Solid Thin Lines (-->)**: API calls and tool interactions

## Process Flow Steps

1. **Zero-Copy Federated Query**: Strategy agent queries Customer 360 Graph for cohort analysis
2. **A2A Protocol**: Agent-to-Agent communication for campaign intent
3. **Deep Profile Resolve**: Real-time signal processing from IoT, Social, and CS logs
4. **MCP Tool: Image Generation**: Dynamic content creation via generative AI
5. **MCP Tool: Inventory Check**: Real-time stock verification
6. **Content Assembly**: Multi-media email composition
7. **Channel Activation**: Optimal delivery through Marketing Cloud MTA

## Files

- `process-flowchart.mmd` - Raw Mermaid source code
- `process-flowchart.html` - Standalone HTML renderer
- `README.md` - This file (displays flowchart on GitHub)

## Viewing the Flowchart

- **On GitHub**: The flowchart automatically renders in this README
- **Locally**: Open `process-flowchart.html` in any web browser
- **In VS Code**: Install the Mermaid extension and open `process-flowchart.mmd`

