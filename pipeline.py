"""
Pipeline Steps
==============

TWO MODES:

TARGETED (Schools, Colleges):
  1. generate_institution_queries() → AI generates list of schools + queries per school
  2. run_searches() → search results (with institution context)
  3. score_relevance_targeted() → "is this the right institution?"
  4. scrape_and_analyze()
  5. export_for_review()

DISCOVERY (Tutors, Co-ops):
  1. generate_discovery_queries() → AI generates search queries
  2. run_searches()
  3. score_relevance_discovery() → "does this have contact potential?"
  4. scrape_and_analyze()
  5. export_for_review()

Then human reviews Excel, deletes rows, and phase 2 extracts contacts.
"""

from models import SearchResult, PageAnalysis, Contact
from services import (
    search_web,
    fetch_page,
    call_llm_json,
    MODEL_QUERY_GEN,
    MODEL_RELEVANCE,
    MODEL_EXTRACTION,
)
from processing import (
    clean_html,
    extract_title,
    analyze_page,
    export_analysis_to_excel,
    export_analysis_to_csv,
    extract_emails,
    load_seen_urls,
    add_seen_urls,
    load_seen_schools,
    add_seen_schools,
    filter_new_urls,
    add_seen_emails,
    add_seen_phones,
    filter_new_contacts,
)
from prompts import format_results_for_relevance


# -----------------------------------------------------------------------------
# LAYER 1: QUERY GENERATION
# -----------------------------------------------------------------------------

def generate_institution_queries(
    prompt_template: str,
    region: str,
    seed_terms: list[str],
    num_schools: int = 10,
    model: str = None,
    service_tier: str = None
) -> list[dict]:
    """
    TARGETED MODE: Generate list of institutions and queries for each.

    Returns list of:
    {
        "name": "Lincoln High School",
        "type": "public",  # optional
        "queries": ["Lincoln High School staff directory", ...]
    }
    """
    model = model or MODEL_QUERY_GEN

    prompt = prompt_template.format(
        region=region,
        seed_terms=", ".join(seed_terms),
        num_schools=num_schools
    )

    # Use higher token limit for large school lists (25 schools * 3 queries * ~150 chars = ~11k chars)
    response = call_llm_json(prompt, model=model, max_output_tokens=8000, service_tier=service_tier)
    schools = response.get("schools", [])

    print(f"Generated {len(schools)} institutions to search (using {model}):")
    for s in schools:
        print(f"  - {s.get('name')} ({len(s.get('queries', []))} queries)")

    return schools


def generate_discovery_queries(
    prompt_template: str,
    region: str,
    seed_terms: list[str],
    num_queries: int = 10,
    model: str = None,
    service_tier: str = None
) -> list[str]:
    """
    DISCOVERY MODE: Generate search queries.

    Returns list of query strings.
    """
    model = model or MODEL_QUERY_GEN

    prompt = prompt_template.format(
        region=region,
        seed_terms=", ".join(seed_terms),
        num_queries=num_queries
    )

    # Discovery queries are shorter, 4000 tokens is fine but use 6000 for safety
    response = call_llm_json(prompt, model=model, max_output_tokens=6000, service_tier=service_tier)
    queries = response.get("queries", [])

    print(f"Generated {len(queries)} search queries (using {model}):")
    for i, q in enumerate(queries, 1):
        print(f"  {i}. {q}")

    return queries


# -----------------------------------------------------------------------------
# SEARCH
# -----------------------------------------------------------------------------

def run_searches_targeted(
    institutions: list[dict],
    results_per_query: int = 10,
    exclude_patterns: list[str] = None,
    skip_seen: bool = True,
    seen_urls_file: str = None,
) -> list[tuple[SearchResult, dict]]:
    """
    TARGETED MODE: Run searches for each institution.

    Returns list of (SearchResult, institution_info) tuples.
    institution_info = {"name": str, "type": str} for context tracking.
    """
    if exclude_patterns is None:
        exclude_patterns = ["linkedin", "facebook", "indeed", "glassdoor", ".pdf", "youtube"]

    # Load already-seen URLs and schools
    seen_urls = load_seen_urls(seen_urls_file) if skip_seen else set()
    seen_schools = load_seen_schools() if skip_seen else set()

    all_results = []
    skipped_seen_urls = 0
    skipped_seen_schools = 0
    seen_in_run = set()  # Track URL duplicates within this run
    searched_schools = []  # Track new schools searched

    for inst in institutions:
        inst_name = inst.get("name", "Unknown")

        # Skip already-searched schools
        if inst_name.lower() in seen_schools:
            skipped_seen_schools += 1
            continue

        inst_info = {
            "name": inst_name,
            "type": inst.get("type", "Unknown")
        }
        queries = inst.get("queries", [])
        searched_schools.append(inst_name)

        for query in queries:
            results = search_web(query, num_results=results_per_query)

            for r in results:
                url_lower = r.url.lower()

                # Skip duplicates within this run
                if url_lower in seen_in_run:
                    continue
                seen_in_run.add(url_lower)

                # Skip already-processed URLs
                if url_lower in seen_urls:
                    skipped_seen_urls += 1
                    continue

                # Skip bad URL patterns
                if any(pat in url_lower for pat in exclude_patterns):
                    continue

                all_results.append((r, inst_info))

    # Save newly searched schools
    if searched_schools and skip_seen:
        add_seen_schools(searched_schools)

    if skipped_seen_schools > 0:
        print(f"Skipped {skipped_seen_schools} already-searched schools")
    if skipped_seen_urls > 0:
        print(f"Skipped {skipped_seen_urls} already-seen URLs")
    print(f"Search returned {len(all_results)} new unique URLs")
    return all_results


def run_searches_discovery(
    queries: list[str],
    entity_type: str,  # "tutor" or "coop"
    results_per_query: int = 10,
    exclude_patterns: list[str] = None,
    skip_seen: bool = True,
    seen_urls_file: str = None,
) -> list[tuple[SearchResult, dict]]:
    """
    DISCOVERY MODE: Run searches, combine, dedupe.

    Returns list of (SearchResult, entity_info) tuples.
    entity_info = {"name": "NA", "type": "tutor"|"coop", "query": original_query}
    """
    if exclude_patterns is None:
        exclude_patterns = ["linkedin", "facebook", "indeed", "glassdoor", ".pdf", "youtube"]

    # Load already-seen URLs
    seen_urls = load_seen_urls(seen_urls_file) if skip_seen else set()

    all_results = []
    skipped_seen = 0
    seen_in_run = set()  # Track duplicates within this run

    for query in queries:
        results = search_web(query, num_results=results_per_query)

        for r in results:
            url_lower = r.url.lower()

            # Skip duplicates within this run
            if url_lower in seen_in_run:
                continue
            seen_in_run.add(url_lower)

            # Skip already-processed URLs
            if url_lower in seen_urls:
                skipped_seen += 1
                continue

            # Skip bad URL patterns
            if any(pat in url_lower for pat in exclude_patterns):
                continue

            entity_info = {
                "name": "NA",  # No specific school for tutors/coops
                "type": entity_type,
                "query": query  # Track which query found this
            }
            all_results.append((r, entity_info))
    
    if skipped_seen > 0:
        print(f"Skipped {skipped_seen} already-seen URLs")
    print(f"Search returned {len(all_results)} new unique URLs")
    return all_results


# -----------------------------------------------------------------------------
# LAYER 2: RELEVANCE SCORING
# -----------------------------------------------------------------------------

def score_relevance_targeted(
    results_with_context: list[tuple[SearchResult, dict]],
    relevance_prompt: str,
    chunk_size: int = 25,
    model: str = None,
    service_tier: str = None
) -> list[tuple[SearchResult, dict]]:
    """
    TARGETED MODE: Score relevance with institution context.

    Score behavior:
        0  → drop (definitely not relevant)
        1  → keep (marginal, won't scrape but human sees it)
        -1 → keep (scoring failed, human decides)
        2+ → keep (will be scraped)
    """
    model = model or MODEL_RELEVANCE

    if not results_with_context:
        return []

    # Group by institution for context-aware scoring
    by_institution = {}
    for result, inst_info in results_with_context:
        inst_key = inst_info["name"]
        if inst_key not in by_institution:
            by_institution[inst_key] = {"info": inst_info, "results": []}
        by_institution[inst_key]["results"].append(result)

    scored_results = []
    dropped = 0

    for inst_key, data in by_institution.items():
        inst_info = data["info"]
        results = data["results"]
        print(f"  Scoring {len(results)} results for: {inst_key} (using {model})")

        chunks = [results[i:i + chunk_size] for i in range(0, len(results), chunk_size)]

        for chunk in chunks:
            results_text = format_results_for_relevance(chunk)
            prompt = relevance_prompt.format(
                search_context=inst_key,
                results=results_text
            )

            response = call_llm_json(prompt, model=model, service_tier=service_tier)
            scores = response.get("scores", {})

            for i, result in enumerate(chunk, 1):
                score = scores.get(str(i), -1)  # -1 if scoring failed
                result.relevancy_score = score

                if score == 0:
                    dropped += 1
                    continue  # Only drop explicit 0s

                scored_results.append((result, inst_info))

    print(f"Relevance scoring: {len(results_with_context)} → {len(scored_results)} (dropped {dropped} with score 0)")
    return scored_results


def score_relevance_discovery(
    results_with_entity: list[tuple[SearchResult, dict]],
    relevance_prompt: str,
    chunk_size: int = 25,
    model: str = None,
    service_tier: str = None
) -> list[tuple[SearchResult, dict]]:
    """
    DISCOVERY MODE: Score relevance, keeping track of entity info.

    Score behavior:
        0  → drop (definitely not relevant)
        1  → keep (marginal, won't scrape but human sees it)
        -1 → keep (scoring failed, human decides)
        2+ → keep (will be scraped)
    """
    model = model or MODEL_RELEVANCE

    if not results_with_entity:
        return []

    # Extract just the results for scoring
    results = [r for r, e in results_with_entity]
    entity_map = {r.url: e for r, e in results_with_entity}

    chunks = [results[i:i + chunk_size] for i in range(0, len(results), chunk_size)]
    print(f"Scoring {len(results)} results in {len(chunks)} chunks (using {model})...")

    scored_results = []
    dropped = 0

    for chunk_idx, chunk in enumerate(chunks, 1):
        print(f"  Chunk {chunk_idx}/{len(chunks)}")

        results_text = format_results_for_relevance(chunk)
        prompt = relevance_prompt.format(results=results_text)

        response = call_llm_json(prompt, model=model, service_tier=service_tier)
        scores = response.get("scores", {})

        for i, result in enumerate(chunk, 1):
            score = scores.get(str(i), -1)
            result.relevancy_score = score

            if score == 0:
                dropped += 1
                continue  # Only drop explicit 0s

            entity_info = entity_map.get(result.url, {})
            scored_results.append((result, entity_info))

    print(f"Relevance scoring: {len(results_with_entity)} → {len(scored_results)} (dropped {dropped} with score 0)")
    return scored_results


# -----------------------------------------------------------------------------
# SCRAPE + ANALYZE
# -----------------------------------------------------------------------------

def scrape_and_analyze(
    results: list[tuple[SearchResult, dict]],
    positive_keywords: list[str],
    negative_keywords: list[str],
    region: str,
    min_score_to_scrape: int = 2,
) -> list[PageAnalysis]:
    """
    Scrape pages and extract signals. HTML is NOT stored.

    Score behavior:
        0  → already filtered out before this function
        1  → include in output but DON'T scrape (metadata only)
        -1 → include in output but DON'T scrape (scoring failed)
        2+ → scrape and analyze fully

    Args:
        results: List of (SearchResult, entity_info) tuples
        positive_keywords: Keywords we want to see
        negative_keywords: Keywords we don't want
        region: Geographic region (shown to human in Excel)
        min_score_to_scrape: Minimum score to bother scraping (default 2)

    Returns:
        List of PageAnalysis objects (some with full data, some metadata-only)
    """
    analyses = []
    scraped = 0
    skipped = 0
    failed = 0

    for i, (result, entity_info) in enumerate(results, 1):
        score = result.relevancy_score if result.relevancy_score is not None else -1
        school = entity_info.get("name", "Unknown")
        school_type = entity_info.get("type", "Unknown")
        context = entity_info.get("query", school)  # Use query for discovery, school name for targeted

        # Score 1 or -1: include but don't scrape
        if score < min_score_to_scrape:
            skipped += 1
            analysis = PageAnalysis(
                url=result.url,
                title=result.title,  # From search result, not scraped
                region=region,
                school=school,
                school_type=school_type,
                search_context=context,
                relevancy_score=score,
                search_snippet=result.snippet,
                # All counts stay at 0 - we didn't scrape
            )
            analyses.append(analysis)
            continue

        # Score 2+: scrape and analyze
        print(f"  [{i}/{len(results)}] {result.url[:60]}...")

        html = fetch_page(result.url)
        if not html:
            failed += 1
            # Still include in output so human can see it failed
            analysis = PageAnalysis(
                url=result.url,
                title=result.title,
                region=region,
                school=school,
                school_type=school_type,
                search_context=context,
                relevancy_score=score,
                search_snippet=result.snippet,
            )
            analyses.append(analysis)
            continue

        scraped += 1
        analysis = analyze_page(
            url=result.url,
            html=html,
            positive_keywords=positive_keywords,
            negative_keywords=negative_keywords,
            region=region,
            school=school,
            school_type=school_type,
            relevancy_score=score,
            search_snippet=result.snippet,
        )
        analysis.search_context = context
        analyses.append(analysis)
    
    print(f"Results: {scraped} scraped, {skipped} skipped (score < {min_score_to_scrape}), {failed} failed")
    return analyses


# -----------------------------------------------------------------------------
# EXPORT FOR HUMAN REVIEW (sorted by signals)
# -----------------------------------------------------------------------------

def export_for_review(analyses: list[PageAnalysis], filename: str, save_seen: bool = True, seen_urls_file: str = None):
    """
    Export to Excel/CSV, sorted by signal strength for easy human review.

    Sort order (best first):
    1. Region (alphabetical)
    2. School (alphabetical)
    3. Has contact (phone OR email) - pages with ANY contact first
    4. Combined score = relevancy + email_count + phone_count + positive_kw - negative_kw + indicators

    If save_seen=True, adds all URLs to seen_urls.txt to prevent reprocessing.
    """
    def sort_key(a):
        has_contact = 1 if (a.email_count > 0 or a.phone_count > 0) else 0
        combined_score = (
            a.relevancy_score +
            a.email_count +
            a.phone_count +
            a.positive_keyword_count -
            a.negative_keyword_count +
            a.indicator_count
        )
        return (
            a.region,                 # Region alphabetical
            a.school,                 # School alphabetical
            -has_contact,             # Has contact first (1 = has, 0 = none)
            -combined_score,          # Higher combined score = better
        )

    sorted_analyses = sorted(analyses, key=sort_key)
    
    if filename.endswith('.xlsx'):
        export_analysis_to_excel(sorted_analyses, filename)
    else:
        export_analysis_to_csv(sorted_analyses, filename)
    
    # Save URLs as seen to prevent reprocessing in future runs
    if save_seen:
        urls = [a.url for a in analyses]
        add_seen_urls(urls, seen_urls_file)


# -----------------------------------------------------------------------------
# LOAD APPROVED URLs
# -----------------------------------------------------------------------------

def load_approved_urls(filename: str, url_column: str = "url") -> list[str]:
    """
    Load URLs from a reviewed CSV/Excel file.
    Human should have deleted rows they don't want.
    """
    import csv
    
    urls = []
    
    if filename.endswith('.xlsx'):
        try:
            from openpyxl import load_workbook
            wb = load_workbook(filename)
            ws = wb.active
            
            # Find URL column (case-insensitive)
            headers = [str(cell.value).lower() if cell.value else "" for cell in ws[1]]
            try:
                url_idx = headers.index(url_column.lower())
            except ValueError:
                url_idx = 0
            
            for row in ws.iter_rows(min_row=2, values_only=True):
                if row[url_idx]:
                    urls.append(row[url_idx])
        except ImportError:
            print("openpyxl not installed. Use CSV instead.")
            return []
    else:
        with open(filename, 'r', encoding='utf-8') as f:
            reader = csv.DictReader(f)
            for row in reader:
                url = row.get(url_column) or row.get(url_column.upper())
                if url:
                    urls.append(url)
    
    print(f"Loaded {len(urls)} approved URLs from {filename}")
    return urls


def load_urls_from_file(filename: str) -> list[str]:
    """Load URLs from a simple text file (one per line)."""
    urls = []
    with open(filename, 'r') as f:
        for line in f:
            line = line.strip()
            if line and not line.startswith('#'):
                urls.append(line)
    print(f"Loaded {len(urls)} URLs from {filename}")
    return urls


# -----------------------------------------------------------------------------
# LAYER 3: CONTACT EXTRACTION
# -----------------------------------------------------------------------------

def extract_contacts(
    urls: list[str],
    extraction_prompt: str,
    region: str,
    max_text_length: int = 15000,
    skip_seen: bool = True,
    save_seen: bool = True,
    model: str = None,
    service_tier: str = None
) -> list[Contact]:
    """
    Extract contacts from URLs using LLM.
    THIS IS THE EXPENSIVE STEP.

    If skip_seen=True, filters out contacts whose email or phone we've seen before.
    If save_seen=True, adds new emails and phones to seen files after extraction.
    """
    model = model or MODEL_EXTRACTION

    all_contacts = []

    print(f"Extracting contacts using {model}...")

    for i, url in enumerate(urls, 1):
        print(f"  [{i}/{len(urls)}] Extracting from {url[:50]}...")

        html = fetch_page(url)
        if not html:
            continue

        text = clean_html(html)
        if len(text) > max_text_length:
            text = text[:max_text_length]

        prompt = extraction_prompt.format(
            source_url=url,
            region=region,
            page_text=text
        )

        response = call_llm_json(prompt, model=model, service_tier=service_tier)
        contacts_data = response.get("contacts", [])

        for c in contacts_data:
            # Accept contacts with email OR phone
            if not c.get("email") and not c.get("phone"):
                continue
            
            contact = Contact(
                name=c.get("name", ""),
                org_name=c.get("org_name", ""),
                role=c.get("role"),
                email=c.get("email"),
                phone=c.get("phone"),
                location=c.get("location", region),
                source_url=url,
                outreach_note=c.get("outreach_note"),
            )
            all_contacts.append(contact)
        
        # Fallback: regex if LLM found nothing
        if not contacts_data:
            emails = extract_emails(text)[:3]
            for email in emails:
                all_contacts.append(Contact(
                    name=email.split("@")[0],
                    org_name=extract_title(html) or "",
                    email=email,
                    location=region,
                    source_url=url,
                    tags=["regex_fallback"]
                ))
    
    print(f"Extracted {len(all_contacts)} contacts from {len(urls)} pages")
    
    # Filter out contacts we've already seen
    if skip_seen:
        all_contacts = filter_new_contacts(all_contacts)
    
    # Save new emails and phones
    if save_seen:
        new_emails = [c.email for c in all_contacts if c.email]
        new_phones = [c.phone for c in all_contacts if c.phone]
        if new_emails:
            add_seen_emails(new_emails)
        if new_phones:
            add_seen_phones(new_phones)
    
    return all_contacts


# -----------------------------------------------------------------------------
# OUTPUT
# -----------------------------------------------------------------------------

def export_contacts(contacts: list[Contact], filename: str):
    """Export contacts to CSV."""
    import csv
    
    if not contacts:
        print("No contacts to export")
        return
    
    fields = ["name", "org_name", "role", "email", "phone", "location", "source_url", "tags", "outreach_note"]
    
    with open(filename, 'w', newline='', encoding='utf-8') as f:
        writer = csv.DictWriter(f, fieldnames=fields)
        writer.writeheader()
        for c in contacts:
            writer.writerow({
                "name": c.name,
                "org_name": c.org_name,
                "role": c.role or "",
                "email": c.email or "",
                "phone": c.phone or "",
                "location": c.location or "",
                "source_url": c.source_url or "",
                "tags": "|".join(c.tags),
                "outreach_note": c.outreach_note or "",
            })
    
    print(f"Exported {len(contacts)} contacts to {filename}")


def dedupe_contacts(contacts: list[Contact]) -> list[Contact]:
    """Remove duplicates by email."""
    seen = set()
    unique = []
    for c in contacts:
        key = (c.email or "").lower() or c.phone or ""
        if key and key not in seen:
            seen.add(key)
            unique.append(c)
    print(f"Deduped: {len(contacts)} → {len(unique)}")
    return unique


def print_contacts(contacts: list[Contact], limit: int = 10):
    """Pretty print contacts."""
    for i, c in enumerate(contacts[:limit], 1):
        print(f"\n--- Contact {i} ---")
        print(f"  {c.name} | {c.role or 'No role'}")
        print(f"  {c.org_name}")
        if c.email:
            print(f"  {c.email}")
        if c.phone:
            print(f"  {c.phone}")
    if len(contacts) > limit:
        print(f"\n... and {len(contacts) - limit} more")
