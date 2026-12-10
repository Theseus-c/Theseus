# THESEUS: Smart Web Crawling via Resource-Guided Semantic Modeling

THESEUS is a smart web crawling tool that leverages LLMs to infer the semantics of resource operations from user action intents, providing guiding clues for efficient web crawling and vulnerability discovery.

## Enumerated Artifacts

To enable the evaluation and reproduction of our results, we provide the following artifacts:

### • Source Code
The complete implementation of THESEUS, including the crawler, dependency graph scheduler, and LLM-assisted analysis components:
- `crawl.py` - Main crawler entry point
- `Classes.py` - Core class definitions
- `Functions.py` - Utility functions
- `Navigation.py` - Navigation and scheduling logic
- `llm_manager.py` - LLM manager
- `llm_analysis.py` - LLM analysis
- `extractors/` - DOM/Event/Form/URL/Iframe extractor modules
- `js/` - Browser-side JavaScript instrumentation scripts

### • Evaluation Dataset & Supplementary Appendix
The benchmark web applications and supplementary appendix referenced in the paper:
- `appendix.pdf` - Online supplementary appendix (Prompt templates Figs. 5–8, benchmark details Section A.2, and full evaluation tables Tables 9–12)
- `benchmarks/` - Docker configurations for all 20 open-source PHP benchmark applications

## Getting Started

### Prerequisites

- Python 3.10+
- Chrome/Chromium browser
- Docker & Docker Compose (for running benchmark applications)
- OpenAI-compatible LLM API access (e.g., DeepSeek, Qwen, OpenAI)

### Installation

1. **Setup virtual environment**
```bash
python3 -m venv env
source env/bin/activate
```

2. **Install dependencies**
```bash
pip install -r requirements.txt
```

3. **Configure environment**
```bash
cp .env.example .env
# Edit .env and fill in BASE_URL, API_KEY, MODEL_NAME, APP_NAME, PURPOSE, USER, PASS, etc.
```

### Basic Usage

THESEUS supports two execution modes via `--mode` (or `CRAWL_MODE` in `.env`):

- **`crawl` (default)**: Pure crawling mode without XSS vulnerability replay. Runs for `MAX_CRAWL_TIME` (default 8h) and reserves the final `BLOCKING_RESERVE_TIME` (default 15min) to execute collected `block` actions (with automatic re-login).
- **`xss`**: Crawling + XSS vulnerability detection mode. Runs for `MAX_CRAWL_TIME` (default 8h) of crawling followed by `MAX_REPLAY_TIME` (default `MAX_CRAWL_TIME / 2`, i.e., 4h) of three-stage XSS replay (`attack` → `attack_delete` → `attack_blocking`).

```bash
# Pure crawling mode (default)
python3 crawl.py --url http://localhost:8000

# Crawling + XSS vulnerability detection mode
python3 crawl.py --url http://localhost:8000 --mode xss
```

## Project Structure

```
Theseus/
├── crawl.py                          # Main crawler program
├── Classes.py                        # Core class definitions
├── Navigation.py                     # Dependency graph, cycle resolution & scheduling
├── Functions.py                      # Utility functions & semantic URL deduplication
├── llm_manager.py                    # LLM manager
├── llm_analysis.py                   # Async LLM pre-execution analysis worker
├── tools.py                          # Helper tools
├── appendix.pdf                      # Supplementary appendix referenced in the paper
├── .env.example                      # Environment configuration template
├── extractors/                       # Extractor modules
│   ├── Events.py                     # Event extraction
│   ├── Forms.py                      # Form extraction
│   ├── Urls.py                       # URL extraction
│   ├── Iframes.py                    # Iframe extraction
│   └── Ui_forms.py                   # UI form extraction
├── benchmarks/                       # 20 Dockerized PHP benchmark applications + coverage scripts
│   ├── collabtive/
│   ├── concretecms/
│   ├── dokuwiki/
│   ├── leantime/
│   ├── coverage_sh/
│   └── ...
├── js/                               # Browser instrumentation JavaScript scripts
├── form_files/                       # Form upload assets
├── results/                          # Results output directory
├── requirements.txt                  # Python dependencies
└── README.md                         # Project documentation
```

## Running Experiments

The project includes 20 pre-configured benchmark environments that can be quickly deployed using Docker:

```bash
# Start test environment (using leantime as example)
cd benchmarks/leantime
docker compose up -d

# Run crawler test (from project root)
cd ../..
python3 crawl.py --url http://localhost:8000
```

## Results Analysis

Crawling results and prompt caches are saved in `results/{app_name}`, and runtime logs are saved in `logs/`:
- LLM prompts and analysis caches
- XSS vulnerability findings (in `--mode xss`)

---

**Note**: This is an academic research project designed to support the reproduction of experimental results reported in the associated paper. Please follow relevant academic ethics and legal regulations when using this system.
