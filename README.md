# Outreach Pipeline - Contact Scraper

An intelligent contact discovery system for educational outreach.

**🚀 New to this? Start here:** [QUICKSTART.md](QUICKSTART.md)

**📋 Ready-to-run examples:** [example_config.py](example_config.py)

---

## Quick Start

### 1. Install Dependencies
```bash
pip install -r requirements.txt
```

### 2. Configure API Keys
Edit `.env` and add your API keys:
```bash
SERPER_API_KEY=your_serper_key_here
OPENAI_API_KEY=your_openai_key_here
```

Get keys at:
- **Serper**: https://serper.dev/
- **OpenAI**: https://platform.openai.com/api-keys

### 3. Configure AI Models (Optional)
The `.env` file lets you specify which OpenAI model to use for each phase:

```bash
# Default models for all business cases
MODEL_QUERY_GEN=gpt-5      # Query/institution generation
MODEL_RELEVANCE=gpt-5      # Relevance scoring
MODEL_EXTRACTION=gpt-5     # Contact extraction

# Override for specific business cases (optional)
MODEL_K12_QUERY_GEN=gpt-4o-mini
MODEL_TUTOR_EXTRACTION=gpt-4o
```

Available models: `gpt-5`, `gpt-4o`, `gpt-4o-mini`, `gpt-4-turbo`

### 4. Configure Service Tier (Optional)
Control API routing and cost:

```bash
# Service tier (affects cost and latency)
SERVICE_TIER=flex  # Default: lower cost, longer queue
# SERVICE_TIER=auto  # Higher cost, faster response
```

**Service tier options:**
- `flex` - Lower cost, may wait in queue (default)
- `auto` - Standard routing, faster response

You can also override per-call (see examples below)

## Usage Examples

### K-12 Schools

**Single Region:**
```python
from run import k12_phase1, k12_phase2

# Phase 1: Single region
k12_phase1("Miami, FL")

# Override default settings
k12_phase1("Miami, FL", default_seed_terms=["public high school", "AP"], service_tier="auto")

# Review Excel file, delete unwanted rows

# Phase 2: Extract contacts
k12_phase2("Miami, FL")
```

**Multiple Regions (recommended):**
```python
# Simple: Multiple regions with same settings
k12_phase1(["Miami, FL", "Tampa, FL", "Orlando, FL"])

# Advanced: Per-region customization
k12_phase1([
    {"location": "Miami, FL", "seed_terms": ["public high school", "AP"], "num_schools": 15},
    {"location": "Tampa, FL", "seed_terms": ["magnet school", "STEM"], "num_schools": 10},
    {"location": "Orlando, FL"}  # Uses default settings
], name="florida_k12")

# Review combined Excel file, delete unwanted rows

# Phase 2: Extract contacts from all regions
k12_phase2("florida")  # Uses the output file from phase1
```

### International Schools
```python
from run import international_phase1, international_phase2

# Multi-region (recommended)
international_phase1([
    {"location": "Dubai, UAE", "seed_terms": ["American school", "British curriculum"]},
    {"location": "Abu Dhabi, UAE", "seed_terms": ["IB programme"]},
    {"location": "Singapore"}  # Uses defaults
])
```

### Colleges/Universities
```python
from run import college_phase1, college_phase2

# Multi-region
college_phase1([
    {"location": "Boston, MA", "seed_terms": ["data science", "AI"]},
    {"location": "Cambridge, MA"},
    {"location": "Providence, RI"}
], name="new_england_colleges")
```

### Tutors (Discovery Mode)
```python
from run import tutor_phase1, tutor_phase2

# Multi-region
tutor_phase1([
    {"location": "Denver, CO", "num_queries": 12},
    {"location": "Boulder, CO", "num_queries": 10},
    {"location": "Colorado Springs, CO"}
])
```

### Homeschool Co-ops (Discovery Mode)
```python
from run import coop_phase1, coop_phase2

# Multi-region
coop_phase1([
    "Austin, TX",
    "Houston, TX",
    "Dallas, TX"
])
```

## How It Works

### Multi-Region Native

All functions support processing multiple regions in a single run:
- **Single region**: `k12_phase1("Miami, FL")`
- **Multiple regions (simple)**: `k12_phase1(["Miami, FL", "Tampa, FL"])`
- **Multiple regions (custom)**: `k12_phase1([{"location": "Miami, FL", "seed_terms": ["AP"], "num_schools": 15}, ...])`

Results from all regions are combined into a single Excel file with a Region column for filtering.

### Two Modes

**TARGETED (Schools, Colleges)**
- AI generates specific institution names
- Searches for contact pages within those institutions
- Relevance = "is this the right institution?"

**DISCOVERY (Tutors, Co-ops)**
- Blind search to find entities that exist
- Relevance = "does this have contact potential?"

### Two-Phase Workflow

**Phase 1**: AI generates queries → searches web → scores relevance → scrapes pages → extracts signals → exports Excel sorted by signals

**Phase 2**: Human reviews Excel and deletes unwanted rows → system extracts contacts from approved URLs → exports CSV

### Three AI Phases

1. **Query/Institution Generation** - Uses `MODEL_QUERY_GEN`
2. **Relevance Scoring** - Uses `MODEL_RELEVANCE`
3. **Contact Extraction** - Uses `MODEL_EXTRACTION`

Each business case can override these defaults via environment variables.

## Excel Output

Color coding for easy review:
- **GREEN**: Has emails, no negative keywords
- **YELLOW**: Has emails but also negative keywords
- **RED**: Has negative keywords, no emails

Sorted by:
1. Email count (more = better)
2. Negative keyword count (fewer = better)
3. Phone count (more = better)
4. Contact indicators (more = better)
5. Relevancy score (higher = better)

## Deduplication

Three files track what's been processed:
- `seen_urls.txt` - URLs already scraped (Phase 1)
- `seen_emails.txt` - Emails already extracted (Phase 2)
- `seen_phones.txt` - Phones already extracted (Phase 2)

Delete lines from these files to allow reprocessing.

## Project Structure

```
scraper2/
├── run.py           # Main entry point, business case functions
├── pipeline.py      # Core pipeline orchestration
├── services.py      # External APIs (Serper, OpenAI, HTTP)
├── processing.py    # Text processing, signal extraction
├── prompts.py       # AI prompts for each phase
├── models.py        # Data classes
├── .env             # API keys & model configuration (git-ignored)
├── .env.example     # Template for .env
└── requirements.txt # Python dependencies
```

## Cost Optimization

### Strategy 1: Use Cheaper Models
Use different models for different phases:
- Query generation: Can use cheaper models like `gpt-4o-mini`
- Relevance scoring: Simple task, `gpt-4o-mini` works well
- Contact extraction: More complex, may want `gpt-4o` or `gpt-5`

Example cost-optimized config in `.env`:
```bash
MODEL_QUERY_GEN=gpt-4o-mini    # Cheap, fast
MODEL_RELEVANCE=gpt-4o-mini    # Cheap, fast
MODEL_EXTRACTION=gpt-4o        # Better quality for final extraction
SERVICE_TIER=flex              # Lower cost tier
```

### Strategy 2: Use Flex Tier
Set `SERVICE_TIER=flex` in `.env` for lower costs (default setting).

### Strategy 3: Override Per-Call
Override for specific high-priority runs:
```python
# Normal run (uses flex tier from .env)
k12_phase1("Miami, FL")

# High-priority run (faster, more expensive)
k12_phase1("New York, NY", service_tier="auto")
```
