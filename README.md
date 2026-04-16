# 🤖 Hackathon Intelligence Agent

Automatically scrapes **KnowaFest**, **Unstop**, and **Devfolio** for hackathon
listings and extracts contact information (name, organizer, email, phone) using
a local or cloud LLM.

No paid API needed. Works fully on Windows.

---

## 📁 Project Structure

```
hackathon_agent/
│
├── main.py                              ← CLI — run everything from here
├── requirements.txt
├── .env.example                         ← copy to .env and configure
│
├── config/
│   └── settings.py                      ← all config (LLM, Selenium, platforms)
│
├── agent/
│   ├── llm_client.py                    ← Ollama + Groq dual-backend LLM client
│   ├── orchestrator.py                  ← decision loop (5 strategies, early exit)
│   ├── pipeline.py                      ← single URL pipeline
│   ├── platform_runner.py               ← scrape all platforms + run agent
│   └── batch_processor.py              ← parallel batch URL processor
│
├── extractors/
│   ├── scraper_knowafest.py             ← KnowaFest scraper (RSS + CSE + BS4)
│   ├── scraper_unstop.py                ← Unstop scraper   (Selenium)
│   ├── scraper_devfolio.py              ← Devfolio scraper (API + Selenium)
│   ├── web_scraper.py                   ← generic URL scraper
│   └── ocr_extractor.py                 ← Tesseract OCR
│
├── strategies/
│   ├── strategy_direct.py               ← Strategy 1: regex + LLM on page text
│   ├── strategy_description.py          ← Strategy 2: LLM on about section
│   ├── strategy_pattern.py              ← Strategy 3: context-window scan
│   ├── strategy_ocr.py                  ← Strategy 4: poster OCR
│   └── strategy_external_links.py       ← Strategy 5: crawl contact sub-pages
│
├── utils/
│   ├── models.py                        ← Pydantic schemas
│   ├── patterns.py                      ← email + phone regex
│   ├── confidence.py                    ← confidence scoring
│   └── logger.py                        ← Rich + file logger
│
├── tests/
│   └── test_agent.py                    ← pytest suite (LLM fully mocked)
│
├── logs/                                ← auto-created: agent.log
└── output/                              ← auto-created: hackathons.json / .csv
```

---

## ⚙️ Windows Setup (Step by Step)

### Step 1 — Install Python 3.11+
Download from https://www.python.org/downloads/windows/

During install:  ✅ tick **"Add python.exe to PATH"**

Verify in Command Prompt:
```
python --version
```

---

### Step 2 — Install Google Chrome
Download from https://www.google.com/chrome/

Chrome is required for scraping Unstop and Devfolio (JavaScript-heavy sites).
KnowaFest works without Chrome and uses RSS plus the KnowaFest search result page.

---

### Step 3 — Choose your LLM backend

#### Option A — Ollama (local, works offline, free)

1. Download Ollama from https://ollama.com/download/windows
2. Run the installer — Ollama starts automatically in your taskbar
3. Open **Command Prompt** and pull a model:
   ```
   ollama pull llama3
   ```
   Wait for the download (~4.7 GB). Other choices:
   ```
   ollama pull llama3.2    # 2 GB — faster, good quality
   ollama pull mistral     # 4 GB — great quality
   ollama pull phi3        # 2 GB — lightweight
   ```
4. Verify Ollama is running — open browser and visit:
   ```
   http://localhost:11434
   ```
   Should show:  `Ollama is running`

#### Option B — Groq (cloud, free tier, very fast, needs internet)

1. Sign up at https://console.groq.com (free, no credit card)
2. Click **"Create API Key"** and copy it
3. In your `.env` file (see Step 5), set:
   ```
   LLM_BACKEND=groq
   GROQ_API_KEY=gsk_xxxxxxxxxxxxxxxxxxxx
   ```

---

### Step 4 — Install Python packages

Open **Command Prompt** inside the `hackathon_agent` folder:

```cmd
python -m venv venv
venv\Scripts\activate
pip install -r requirements.txt
```

You should see packages installing. This takes 2–3 minutes.

---

### Step 5 — Configure .env

Copy the example file:
```cmd
copy .env.example .env
```

Open `.env` in Notepad and edit:
```
# If using Ollama:
LLM_BACKEND=ollama
OLLAMA_MODEL=llama3

# If using Groq:
LLM_BACKEND=groq
GROQ_API_KEY=gsk_your_key_here
```

---

## 🚀 How to Run

Always activate the virtual environment first:
```cmd
venv\Scripts\activate
```

---

### Scrape all three platforms (main use case)
```cmd
python main.py --scrape
```

### Scrape specific platforms only
```cmd
python main.py --scrape --platforms knowafest
python main.py --scrape --platforms knowafest unstop
python main.py --scrape --platforms devfolio
```

### Scrape more hackathons
```cmd
python main.py --scrape --max 50
```

### Scrape and save to a custom file
```cmd
python main.py --scrape --output C:\Users\you\Desktop\results.json
```

### See the browser window (useful for debugging)
```cmd
python main.py --scrape --platforms unstop --no-headless
```

### Single URL
```cmd
python main.py --url "https://devfolio.co/hackathons/example"
```

### Raw text input
```cmd
python main.py --text "HackFest 2025 by VIT Chennai. Contact: info@hack.com 9876543210"
```

### Batch (file of URLs)
```cmd
python main.py --batch urls.txt --workers 2
```

### Use a different Ollama model
```cmd
python main.py --scrape --model mistral
```

---

## 📊 Output

Results are saved to:
- `output/hackathons.json` — full structured data
- `output/hackathons.csv`  — spreadsheet-friendly

Each row contains:
```
platform | name | organizer | email | phone | source | confidence | url
```

---

## 🧪 Running Tests (optional)

Tests use a mocked LLM — no Ollama or internet needed:
```cmd
pytest tests/ -v
```

---

## 🔧 Configuration Reference

All settings are in `config/settings.py`.  Override via `.env`:

| Setting              | Default                    | What it does                              |
|----------------------|----------------------------|-------------------------------------------|
| LLM_BACKEND          | ollama                     | `ollama` or `groq`                        |
| OLLAMA_BASE_URL      | http://localhost:11434     | Ollama server address                     |
| OLLAMA_MODEL         | llama3                     | Model name (must be pulled first)         |
| GROQ_API_KEY         | (empty)                    | Your Groq API key                         |
| GROQ_MODEL           | llama3-8b-8192             | Groq model name                           |
| SELENIUM_HEADLESS    | True                       | False = show Chrome window                |
| SELENIUM_PAGE_WAIT_SECS | 8                       | Seconds to wait for JS pages to load      |
| MAX_STRATEGY_CYCLES  | 4                          | Max agent strategies before giving up     |
| LOG_LEVEL            | INFO                       | DEBUG / INFO / WARNING / ERROR            |

---

## ❓ Troubleshooting

**"Cannot reach Ollama"**
→ Open Command Prompt and run:  `ollama serve`
→ Or check taskbar — Ollama icon should be there

**"Model 'llama3' is not available"**
→ Run:  `ollama pull llama3`

**"ChromeDriver" or Selenium error**
→ Make sure Google Chrome is installed
→ `webdriver-manager` downloads chromedriver automatically; it needs internet

**Unstop / Devfolio pages look empty**
→ Try `--no-headless` to see what the browser loads
→ Increase wait time: set `SELENIUM_PAGE_WAIT_SECS=15` in `.env`

**Slow extraction**
→ Use Groq instead of Ollama (set `LLM_BACKEND=groq` in `.env`)
→ Or use a smaller model: `ollama pull phi3` then `--model phi3`

**Import errors when running pytest**
→ Run from inside the project folder:  `cd hackathon_agent && pytest tests/ -v`

---

## 🔄 How the Agent Works

```
Platform URL (KnowaFest / Unstop / Devfolio)
        │
        ▼
   Platform Scraper
   (requests or Selenium)
        │
        ▼
   AgentInput
   (page_text, description, links)
        │
        ▼
┌──────────────────────────────────┐
│ Strategy 1 — Direct Extraction   │  Regex + LLM on page text
└──────────────┬───────────────────┘
               │ email + phone found? ──► STOP (conf ≥ 0.90)
               ▼
┌──────────────────────────────────┐
│ Strategy 2 — Description Analysis│  LLM on about/overview section
└──────────────┬───────────────────┘
               │ found? ──► STOP
               ▼
┌──────────────────────────────────┐
│ Strategy 3 — Pattern Inference   │  Context-window keyword scan
└──────────────┬───────────────────┘
               │ found? ──► STOP
               ▼
┌──────────────────────────────────┐
│ Strategy 4 — Poster OCR          │  Tesseract on image files
└──────────────┬───────────────────┘
               │ found? ──► STOP
               ▼
┌──────────────────────────────────┐
│ Strategy 5 — External Link Crawl │  Crawl contact/about sub-pages
└──────────────┬───────────────────┘
               ▼
       Confidence Score
               ▼
       ExtractionResult
       → JSON / CSV
```
#   h a c k a t h o n - s c r a p p i n g - a g e n t 
 
 