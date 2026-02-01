"""
Text Processing & Signal Extraction
====================================
No AI, no network calls. Just text analysis.

Key concept: Instead of filtering pages, we EXTRACT SIGNALS from them
and let the human decide based on the signals.
"""

import re
from bs4 import BeautifulSoup
from models import PageAnalysis


# -----------------------------------------------------------------------------
# HTML CLEANING
# -----------------------------------------------------------------------------

def clean_html(html: str) -> str:
    """
    Extract readable text from HTML.
    Removes scripts, styles, navigation, footers.
    """
    # Check if content is binary (PDF, images, etc.) - skip parsing
    if isinstance(html, bytes) or (html and html[:10].startswith('%PDF')):
        return "[Binary content - PDF or other non-HTML file]"

    try:
        soup = BeautifulSoup(html, "html.parser")
    except Exception as e:
        # Handle parser errors (PDFs, corrupt HTML, etc.)
        return f"[Parse error - likely binary/non-HTML content]"

    # Remove noisy elements
    for tag in soup(["script", "style", "nav", "footer", "header", "aside", "noscript", "iframe"]):
        tag.decompose()

    # Get text
    text = soup.get_text(separator="\n", strip=True)

    # Collapse whitespace
    text = re.sub(r'\n{3,}', '\n\n', text)
    text = re.sub(r' {2,}', ' ', text)

    return text.strip()


def extract_title(html: str) -> str:
    """Extract page title from HTML."""
    try:
        soup = BeautifulSoup(html, "html.parser")
        title_tag = soup.find("title")
        return title_tag.get_text(strip=True) if title_tag else ""
    except Exception:
        return "[Binary/Non-HTML file]"


# -----------------------------------------------------------------------------
# REGEX EXTRACTION
# -----------------------------------------------------------------------------

def extract_emails(text: str) -> list[str]:
    """Extract unique email addresses."""
    pattern = r'[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}'
    emails = re.findall(pattern, text)
    
    # Dedupe, preserve order, lowercase
    seen = set()
    unique = []
    for e in emails:
        lower = e.lower()
        if lower not in seen:
            seen.add(lower)
            unique.append(e)
    return unique


def extract_phones(text: str) -> list[str]:
    """Extract phone numbers (US and international formats)."""
    patterns = [
        r'\+?1?[-.\s]?\(?\d{3}\)?[-.\s]?\d{3}[-.\s]?\d{4}',  # US
        r'\+\d{1,3}[-.\s]?\d{2,4}[-.\s]?\d{3,4}[-.\s]?\d{3,4}',  # International
    ]
    phones = []
    for pattern in patterns:
        phones.extend(re.findall(pattern, text))
    # Clean up: collapse whitespace (regex can capture newlines via \s)
    phones = [re.sub(r'\s+', ' ', p).strip() for p in phones]
    return list(set(phones))


# -----------------------------------------------------------------------------
# KEYWORD MATCHING
# -----------------------------------------------------------------------------

def find_keyword_matches(text: str, keywords: list[str]) -> list[str]:
    """
    Find which keywords appear in text.
    Returns list of keywords that were found (not counts, just presence).
    """
    text_lower = text.lower()
    found = []
    for kw in keywords:
        if kw.lower() in text_lower:
            found.append(kw)
    return found


# -----------------------------------------------------------------------------
# CONTACT INDICATORS
# -----------------------------------------------------------------------------

# Things that suggest this page has contact info or staff listings
CONTACT_INDICATORS = [
    # Page type indicators
    "staff directory",
    "faculty directory", 
    "our team",
    "meet the team",
    "meet our",
    "our staff",
    "our faculty",
    "contact us",
    "get in touch",
    "department staff",
    "department faculty",
    
    # Role indicators (suggest named people)
    "department head",
    "head of",
    "director of",
    "coordinator",
    "principal",
    "teacher",
    "professor",
    "instructor",
    "lecturer",
    
    # Structure indicators
    "email:",
    "e-mail:",
    "phone:",
    "tel:",
    "extension:",
    "ext.",
    "office:",
]


def find_contact_indicators(text: str) -> list[str]:
    """Find phrases that suggest this is a contact/staff page."""
    text_lower = text.lower()
    found = []
    for indicator in CONTACT_INDICATORS:
        if indicator.lower() in text_lower:
            found.append(indicator)
    return found


# -----------------------------------------------------------------------------
# PAGE ANALYSIS (main function)
# -----------------------------------------------------------------------------

def analyze_page(
    url: str,
    html: str,
    positive_keywords: list[str],
    negative_keywords: list[str],
    region: str,
    school: str = "",
    school_type: str = "",
    relevancy_score: int = -1,
    search_snippet: str = None,
) -> PageAnalysis:
    """
    Extract all signals from a page.

    This is the core function. It takes raw HTML and produces a PageAnalysis
    object with all the signals needed for human filtering.

    Args:
        url: The page URL
        html: Raw HTML content
        positive_keywords: Keywords we want to see (e.g., "teacher", "math")
        negative_keywords: Keywords we don't want (e.g., "careers", "job posting")
        region: Which location this page is from (for multi-region tracking)
        school: School name (or "NA" for tutors/coops)
        school_type: Private, Charter, International, Public, Unknown, tutor, coop
        relevancy_score: Score from LLM relevance filter (0-5, -1 if failed)
        search_snippet: Original snippet from search results

    Returns:
        PageAnalysis object with all extracted signals
    """
    # Clean HTML
    text = clean_html(html)
    title = extract_title(html)

    # Extract signals
    emails = extract_emails(text)
    phones = extract_phones(text)
    positive_found = find_keyword_matches(text, positive_keywords)
    negative_found = find_keyword_matches(text, negative_keywords)
    indicators = find_contact_indicators(text)

    return PageAnalysis(
        url=url,
        title=title,
        region=region,
        school=school,
        school_type=school_type,
        emails_found=emails,
        phones_found=phones,
        positive_keywords_found=positive_found,
        negative_keywords_found=negative_found,
        contact_indicators=indicators,
        relevancy_score=relevancy_score,
        search_snippet=search_snippet,
        # Counts
        email_count=len(emails),
        phone_count=len(phones),
        positive_keyword_count=len(positive_found),
        negative_keyword_count=len(negative_found),
        indicator_count=len(indicators),
    )


def analyze_pages(
    pages: list[tuple[str, str]],  # List of (url, html) tuples
    positive_keywords: list[str],
    negative_keywords: list[str],
    region: str,
    relevancy_scores: dict[str, int] = None,  # url -> score
    search_snippets: dict[str, str] = None,   # url -> snippet
) -> list[PageAnalysis]:
    """
    Analyze multiple pages.

    Args:
        pages: List of (url, html) tuples
        positive_keywords: Keywords we want
        negative_keywords: Keywords we don't want
        region: Which location these pages are from
        relevancy_scores: Optional dict mapping URL to relevancy score
        search_snippets: Optional dict mapping URL to search snippet

    Returns:
        List of PageAnalysis objects
    """
    relevancy_scores = relevancy_scores or {}
    search_snippets = search_snippets or {}

    results = []
    for url, html in pages:
        analysis = analyze_page(
            url=url,
            html=html,
            positive_keywords=positive_keywords,
            negative_keywords=negative_keywords,
            region=region,
            relevancy_score=relevancy_scores.get(url),
            search_snippet=search_snippets.get(url),
        )
        results.append(analysis)

    return results


# -----------------------------------------------------------------------------
# EXPORT TO EXCEL/CSV
# -----------------------------------------------------------------------------

def export_analysis_to_csv(analyses: list[PageAnalysis], filename: str):
    """
    Export page analyses to CSV for human review.
    
    Columns designed for quick filtering - all counts, no booleans.
    """
    import csv
    
    fieldnames = [
        "url",
        "title",
        "region",
        "school",
        "school_type",
        "search_context",
        "relevancy_score",
        "email_count",
        "phone_count",
        "positive_kw_count",
        "negative_kw_count",
        "indicator_count",
        "emails",
        "phones",
        "positive_keywords",
        "negative_keywords",
        "contact_indicators",
        "snippet",
    ]
    
    def clean(val):
        """Remove newlines/carriage returns from string fields."""
        if isinstance(val, str):
            return val.replace('\r', '').replace('\n', ' ').strip()
        return val

    with open(filename, "w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames)
        writer.writeheader()

        for a in analyses:
            writer.writerow({
                "url": a.url,
                "title": clean((a.title or "")[:100]),
                "region": a.region,
                "school": a.school,
                "school_type": a.school_type,
                "search_context": clean(a.search_context),
                "relevancy_score": a.relevancy_score,
                "email_count": a.email_count,
                "phone_count": a.phone_count,
                "positive_kw_count": a.positive_keyword_count,
                "negative_kw_count": a.negative_keyword_count,
                "indicator_count": a.indicator_count,
                "emails": "; ".join(a.emails_found[:5]),
                "phones": clean("; ".join(a.phones_found[:3])),
                "positive_keywords": "; ".join(a.positive_keywords_found),
                "negative_keywords": "; ".join(a.negative_keywords_found),
                "contact_indicators": "; ".join(a.contact_indicators[:5]),
                "snippet": clean((a.search_snippet or "")[:200]),
            })
    
    print(f"Exported {len(analyses)} page analyses to {filename}")


def export_analysis_to_excel(analyses: list[PageAnalysis], filename: str):
    """
    Export to Excel with formatting for easy filtering.
    
    Requires: pip install openpyxl
    """
    try:
        from openpyxl import Workbook
        from openpyxl.styles import PatternFill, Font
    except ImportError:
        print("openpyxl not installed. Falling back to CSV.")
        export_analysis_to_csv(analyses, filename.replace('.xlsx', '.csv'))
        return
    
    wb = Workbook()
    ws = wb.active
    ws.title = "Page Analysis"
    
    # Headers
    headers = [
        "URL", "Title", "Region", "School", "School Type", "Context", "Score",
        "Emails", "Phones", "Pos KW", "Neg KW", "Indicators",
        "Email List", "Phone List",
        "Positive Keywords", "Negative Keywords",
        "Contact Indicators", "Snippet"
    ]
    ws.append(headers)
    
    # Style headers
    header_fill = PatternFill(start_color="366092", end_color="366092", fill_type="solid")
    header_font = Font(color="FFFFFF", bold=True)
    for cell in ws[1]:
        cell.fill = header_fill
        cell.font = header_font
    
    # Conditional formatting colors
    green_fill = PatternFill(start_color="C6EFCE", end_color="C6EFCE", fill_type="solid")
    yellow_fill = PatternFill(start_color="FFEB9C", end_color="FFEB9C", fill_type="solid")
    red_fill = PatternFill(start_color="FFC7CE", end_color="FFC7CE", fill_type="solid")
    
    # Data rows
    for a in analyses:
        row = [
            a.url,
            (a.title or "")[:80],
            a.region,
            a.school,
            a.school_type,
            a.search_context,
            a.relevancy_score,
            a.email_count,
            a.phone_count,
            a.positive_keyword_count,
            a.negative_keyword_count,
            a.indicator_count,
            "; ".join(a.emails_found[:5]),
            "; ".join(a.phones_found[:3]),
            "; ".join(a.positive_keywords_found),
            "; ".join(a.negative_keywords_found),
            "; ".join(a.contact_indicators[:5]),
            (a.search_snippet or "")[:150],
        ]
        ws.append(row)
        
        # Color code based on counts
        row_num = ws.max_row
        
        # Green: has emails, no negative keywords
        if a.email_count > 0 and a.negative_keyword_count == 0:
            for cell in ws[row_num]:
                cell.fill = green_fill
        # Yellow: has emails but also has negative keywords
        elif a.email_count > 0 and a.negative_keyword_count > 0:
            for cell in ws[row_num]:
                cell.fill = yellow_fill
        # Red: has negative keywords, no emails
        elif a.negative_keyword_count > 0 and a.email_count == 0:
            for cell in ws[row_num]:
                cell.fill = red_fill
    
    # Adjust column widths
    ws.column_dimensions['A'].width = 50  # URL
    ws.column_dimensions['B'].width = 35  # Title
    ws.column_dimensions['C'].width = 20  # Region
    ws.column_dimensions['D'].width = 30  # School
    ws.column_dimensions['E'].width = 18  # School Type
    ws.column_dimensions['F'].width = 25  # Context
    ws.column_dimensions['M'].width = 40  # Email list
    ws.column_dimensions['R'].width = 50  # Snippet
    
    # Freeze header row
    ws.freeze_panes = "A2"
    
    # Auto-filter
    ws.auto_filter.ref = ws.dimensions
    
    wb.save(filename)
    print(f"Exported {len(analyses)} page analyses to {filename}")


# -----------------------------------------------------------------------------
# URL FILTERING (simple pattern matching, no AI)
# -----------------------------------------------------------------------------

def filter_urls_by_pattern(
    urls: list[str],
    exclude_patterns: list[str] = None
) -> list[str]:
    """
    Remove URLs matching exclude patterns.
    
    Default excludes: linkedin, facebook, indeed, glassdoor, .pdf
    """
    if exclude_patterns is None:
        exclude_patterns = [
            "linkedin.com",
            "facebook.com",
            "twitter.com",
            "indeed.com",
            "glassdoor.com",
            "ziprecruiter.com",
            ".pdf",
            "youtube.com",
        ]
    
    filtered = []
    for url in urls:
        url_lower = url.lower()
        if not any(pat.lower() in url_lower for pat in exclude_patterns):
            filtered.append(url)
    
    return filtered


# =============================================================================
# DEDUPLICATION ACROSS RUNS
# =============================================================================
# Simple text files that can be freely edited by the human.
# One item per line. Empty lines and lines starting with # are ignored.

SEEN_URLS_FILE = "seen_urls.txt"
SEEN_SCHOOLS_FILE = "seen_schools.txt"
SEEN_EMAILS_FILE = "seen_emails.txt"
SEEN_PHONES_FILE = "seen_phones.txt"


def _load_seen_set(filename: str) -> set[str]:
    """Load a set of seen items from a text file."""
    seen = set()
    try:
        with open(filename, 'r', encoding='utf-8') as f:
            for line in f:
                line = line.strip()
                if line and not line.startswith('#'):
                    seen.add(line.lower())
    except FileNotFoundError:
        pass  # File doesn't exist yet, that's fine
    return seen


def _save_seen_set(filename: str, items: set[str], header: str = None):
    """Save a set of seen items to a text file."""
    with open(filename, 'w', encoding='utf-8') as f:
        if header:
            f.write(f"# {header}\n")
            f.write("# One item per line. Delete lines to allow reprocessing.\n\n")
        for item in sorted(items):
            f.write(f"{item}\n")


def load_seen_urls(filename: str = None) -> set[str]:
    """Load URLs that have already been processed."""
    return _load_seen_set(filename or SEEN_URLS_FILE)


def save_seen_urls(urls: set[str], filename: str = None):
    """Save URLs that have been processed."""
    _save_seen_set(filename or SEEN_URLS_FILE, urls, "Processed URLs")


def add_seen_urls(new_urls: list[str], filename: str = None):
    """Add new URLs to the seen list."""
    filename = filename or SEEN_URLS_FILE
    existing = load_seen_urls(filename)
    existing.update(u.lower() for u in new_urls)
    save_seen_urls(existing, filename)
    print(f"Added {len(new_urls)} URLs to {filename} (total: {len(existing)})")


def load_seen_schools(filename: str = None) -> set[str]:
    """Load school names that have already been searched."""
    return _load_seen_set(filename or SEEN_SCHOOLS_FILE)


def save_seen_schools(schools: set[str], filename: str = None):
    """Save school names that have been searched."""
    _save_seen_set(filename or SEEN_SCHOOLS_FILE, schools, "Searched schools")


def add_seen_schools(new_schools: list[str], filename: str = None):
    """Add new school names to the seen list."""
    filename = filename or SEEN_SCHOOLS_FILE
    existing = load_seen_schools(filename)
    existing.update(s.lower() for s in new_schools)
    save_seen_schools(existing, filename)
    print(f"Added {len(new_schools)} schools to {filename} (total: {len(existing)})")


def load_seen_emails(filename: str = None) -> set[str]:
    """Load emails that have already been extracted."""
    return _load_seen_set(filename or SEEN_EMAILS_FILE)


def save_seen_emails(emails: set[str], filename: str = None):
    """Save emails that have been extracted."""
    _save_seen_set(filename or SEEN_EMAILS_FILE, emails, "Extracted emails")


def add_seen_emails(new_emails: list[str], filename: str = None):
    """Add new emails to the seen list."""
    filename = filename or SEEN_EMAILS_FILE
    existing = load_seen_emails(filename)
    existing.update(e.lower() for e in new_emails)
    save_seen_emails(existing, filename)
    print(f"Added {len(new_emails)} emails to {filename} (total: {len(existing)})")


def load_seen_phones(filename: str = None) -> set[str]:
    """Load phones that have already been extracted."""
    return _load_seen_set(filename or SEEN_PHONES_FILE)


def save_seen_phones(phones: set[str], filename: str = None):
    """Save phones that have been extracted."""
    _save_seen_set(filename or SEEN_PHONES_FILE, phones, "Extracted phone numbers")


def add_seen_phones(new_phones: list[str], filename: str = None):
    """Add new phones to the seen list."""
    filename = filename or SEEN_PHONES_FILE
    existing = load_seen_phones(filename)
    existing.update(new_phones)
    save_seen_phones(existing, filename)
    print(f"Added {len(new_phones)} phones to {filename} (total: {len(existing)})")


def filter_new_urls(urls: list[str], seen_file: str = None) -> list[str]:
    """Filter out URLs we've already processed."""
    seen = load_seen_urls(seen_file)
    new_urls = [u for u in urls if u.lower() not in seen]
    if len(urls) != len(new_urls):
        print(f"Filtered {len(urls) - len(new_urls)} already-seen URLs")
    return new_urls


def filter_new_contacts(contacts: list, seen_emails_file: str = None, seen_phones_file: str = None):
    """
    Filter out contacts we've already extracted.
    
    A contact is considered "seen" if its email OR phone has been seen before.
    """
    from models import Contact
    
    seen_emails = load_seen_emails(seen_emails_file)
    seen_phones = load_seen_phones(seen_phones_file)
    
    new_contacts = []
    for c in contacts:
        email_seen = c.email and c.email.lower() in seen_emails
        phone_seen = c.phone and c.phone in seen_phones
        
        if not email_seen and not phone_seen:
            new_contacts.append(c)
    
    if len(contacts) != len(new_contacts):
        print(f"Filtered {len(contacts) - len(new_contacts)} already-seen contacts")
    
    return new_contacts
