# Quick Start Guide

Get up and running with the scraper in 5 minutes.

## 1. Setup (One Time)

```bash
# Install dependencies
pip install -r requirements.txt

# Configure API keys
# Edit .env and add your keys:
SERPER_API_KEY=your_key_here
OPENAI_API_KEY=your_key_here
```

## 2. Run Your First Scrape

```bash
# Open example_config.py and choose an example
# The file has 6 ready-to-run examples

python example_config.py
```

## 3. Examples Included

### Example 1: Florida K-12 Schools
Scrapes 4 Florida cities for high schools with different search terms per city.

### Example 2: Middle East International Schools
Scrapes Dubai, Abu Dhabi, and Riyadh for international schools.

### Example 3: Boston Area Colleges
Finds data science departments in Boston/Cambridge/Providence colleges.

### Example 4: Colorado Tutors (Discovery)
Discovers independent tutors in Denver, Boulder, Colorado Springs.

### Example 5: Texas Co-ops (Discovery)
Finds homeschool co-ops in 4 major Texas cities.

### Example 6: Single Region
Simplest example - just Miami K-12 schools.

## 4. Workflow

**Phase 1** (Automated):
```python
# Run the example
output_file = k12_phase1(regions)
# → Generates: florida_k12_analysis.xlsx
```

**Human Review**:
- Open the Excel file
- Sort/filter by email_count, indicators, etc.
- Delete rows you don't want
- Save the file

**Phase 2** (Automated):
```python
# Extract contacts from approved URLs
k12_phase2("florida")
# → Generates: florida_k12_contacts.csv
```

## 5. Customize Your Own

Edit `example_config.py` or create a new file:

```python
from run import k12_phase1

regions = [
    {
        "location": "Your City, State",
        "seed_terms": ["your", "custom", "terms"],
        "num_schools": 10
    },
    {
        "location": "Another City, State"
        # Uses defaults
    }
]

output_file = k12_phase1(
    regions=regions,
    name="my_custom_run",
    default_seed_terms=["fallback", "terms"],
    service_tier="flex"  # or "auto"
)
```

## Region Config Options

### For Targeted Mode (K-12, International, Colleges):
```python
{
    "location": "City, State/Country",  # Required
    "seed_terms": ["list", "of", "terms"],  # Optional
    "num_schools": 10  # Optional, default varies by type
}
```

### For Discovery Mode (Tutors, Co-ops):
```python
{
    "location": "City, State",  # Required
    "seed_terms": ["list", "of", "terms"],  # Optional
    "num_queries": 10  # Optional, default: 10
}
```

### Simplified Format:
```python
# Just a string (uses all defaults)
"Miami, FL"

# Or list of strings
["Miami, FL", "Tampa, FL", "Orlando, FL"]
```

## Output Files

**Phase 1 Output** (`*_analysis.xlsx`):
- Color-coded rows (green = good, yellow = check, red = skip)
- Sortable columns for filtering
- Region column to filter by location
- Email/phone counts, keyword matches, etc.

**Phase 2 Output** (`*_contacts.csv`):
- Name, title, email, phone
- Institution, department
- Source URL, region

## Deduplication

The system tracks what it's seen:
- `seen_urls.txt` - URLs already processed
- `seen_emails.txt` - Emails already extracted
- `seen_phones.txt` - Phone numbers already extracted

Delete lines from these files to allow re-processing.

## Cost Control

```python
# Use cheaper/slower tier (default)
k12_phase1(regions, service_tier="flex")

# Use faster/expensive tier
k12_phase1(regions, service_tier="auto")

# Mix models per phase in .env
MODEL_QUERY_GEN=gpt-4o-mini  # Cheap
MODEL_RELEVANCE=gpt-4o-mini  # Cheap
MODEL_EXTRACTION=gpt-4o      # Better quality for final step
```

## Troubleshooting

**No results found?**
- Check your seed_terms - be specific but not too narrow
- Try increasing num_schools or num_queries
- Review the search queries that were generated

**Too many irrelevant results?**
- Refine your seed_terms
- Check negative_keywords in the code (filters job postings, etc.)
- The Excel file is designed for human review - delete what you don't want

**API errors?**
- Check your .env file has valid API keys
- Verify you have credits/quota on both services
- Check rate limits (built-in 50ms delay between requests)

## Need Help?

1. Check the main README.md for detailed documentation
2. Review example_config.py comments
3. Look at the function docstrings in run.py

Happy scraping! 🚀
