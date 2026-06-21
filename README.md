# 🤖 Autonomous Web Agent

Autonomous Web Agent is a visual browser automation assistant that translates high-level user instructions into dynamic mouse clicks, keyboard text input, and page navigations. It uses an LLM-driven planner (LangChain + OpenAI) paired with Playwright to autonomously explore the web, locate elements by coordinate indexing, and retrieve answers.

---

## 🚀 Features

- **Dynamic Element Indexing**: Extracts interactive elements from the DOM and presents a simplified, numbered index representation that LLMs can easily parse.
- **Visual Telemetry Dashboard**: Side-by-side execution screen showing the live browser screenshot alongside element identifiers and execution log feeds.
- **Goal planning with Self-Correction**: Implements iterative reasoning (Thought-Action-Result) that handles page structure updates and recovers from execution mistakes.
- **No-Key Simulator Mode**: Fully functional offline simulation mode to test browser tasks and demo functionality immediately without API keys.
- **Robust Coordinate Execution**: Moves and clicks using page coordinates to bypass element shielding and focus locks.

---

## 🏗️ Architecture

```mermaid
graph TD
    User([User Goal]) -->|Start Run| Streamlit[Streamlit App]
    
    subgraph Browser ["Browser Execution Core"]
        Playwright[Playwright Chromium] -->|Load Page| PageObject[Active Page]
        PageObject -->|JS DOM Query| DOMExtractor[DOM Interactive Extractor]
        DOMExtractor -->|Number Indexed DOM Tree| Streamlit
        PageObject -->|Screenshot Capture| ScreenshotFile[(PNG Screenshot)]
        ScreenshotFile -->|Live Image Refresh| Streamlit
    end

    subgraph Cognitive ["LLM Planning Loop"]
        Streamlit -->|Input Goal & DOM Tree| LLMPlanner[Agent Planner]
        LLMPlanner -->|Check API Keys| LLMEval{Has Key?}
        LLMEval -->|Yes| OpenAI[LangChain ChatOpenAI]
        LLMEval -->|No| SimulatedRuns[Simulation Engine]
        
        OpenAI -->|Generate Thought & JSON action| ActionParser[JSON Parser]
        SimulatedRuns -->|Return hardcoded steps| ActionParser
        
        ActionParser -->|Action: navigate / click / type| Playwright
    end
    
    ActionParser -->|Action: complete| ResultDisplay[Show Final Answer]
```

---

## 🛠️ Tech Stack

- **Execution Runtime**: Playwright (Chromium)
- **Frontend Panel**: Streamlit
- **Agent Orchestrator**: LangChain, OpenAI GPT models
- **Testing**: pytest, pytest-cov, Ruff
- **Containerization**: Docker, Docker Compose

---

## 📦 Getting Started

### Prerequisites

- Python 3.11+
- Playwright Chromium binaries
- OpenAI API Key (Optional, for LLM-driven execution)

### Installation

1. **Clone the Repository**:
   ```bash
   git clone https://github.com/coderman002/autonomous-web-agent.git
   cd autonomous-web-agent
   ```

2. **Configure Environment Variables**:
   Create a `.env` file in the root directory:
   ```env
   OPENAI_API_KEY=your_openai_key
   OPENAI_MODEL_NAME=gpt-4o-mini
   HEADLESS=true
   ```

3. **Install Dependencies**:
   ```bash
   pip install -r requirements.txt
   python -m playwright install chromium
   ```

4. **Launch Streamlit App**:
   ```bash
   streamlit run app.py
   ```
   Open `http://localhost:8504` in your web browser.

---

## 🐳 Docker Deployment

The application is containerized utilizing the official Playwright base image. To launch the container locally:

```bash
# Build services
docker-compose build

# Run application on port 8504
docker-compose up -d web-agent
```

---

## 🧪 Testing

To run the mock test suite and measure coverage:

```bash
python -m pytest -v --cov=.
```

---

## 📄 License

This project is licensed under the MIT License - see the [LICENSE](LICENSE) file for details.
