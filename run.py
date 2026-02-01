"""
Outreach Pipeline - Run Scripts
===============================

TWO MODES:

TARGETED (Schools, Colleges):
  - AI generates list of specific institutions in region
  - Searches for contact pages within those institutions
  - Relevance = "is this the right institution?"

DISCOVERY (Tutors, Co-ops):
  - Blind search to find entities
  - Relevance = "does this have contact potential?"

Both follow two-phase flow:
  Phase 1 → generates Excel file sorted by signals
  Human reviews, deletes bad rows
  Phase 2 → extracts contacts from approved URLs
"""

from pipeline import (
    generate_institution_queries,
    generate_discovery_queries,
    run_searches_targeted,
    run_searches_discovery,
    score_relevance_targeted,
    score_relevance_discovery,
    scrape_and_analyze,
    export_for_review,
    load_approved_urls,
    extract_contacts,
    export_contacts,
    dedupe_contacts,
    print_contacts,
)

from prompts import (
    QUERY_GEN_SCHOOL,
    QUERY_GEN_COLLEGE,
    QUERY_GEN_TUTOR,
    QUERY_GEN_COOP,
    RELEVANCE_K12,
    RELEVANCE_INTERNATIONAL,
    RELEVANCE_COLLEGE,
    RELEVANCE_TUTOR,
    RELEVANCE_COOP,
    EXTRACT_SCHOOL,
    EXTRACT_COLLEGE,
    EXTRACT_TUTOR,
    EXTRACT_COOP,
)

from services import (
    MODEL_K12_QUERY_GEN,
    MODEL_K12_RELEVANCE,
    MODEL_K12_EXTRACTION,
    MODEL_INTL_QUERY_GEN,
    MODEL_INTL_RELEVANCE,
    MODEL_INTL_EXTRACTION,
    MODEL_COLLEGE_QUERY_GEN,
    MODEL_COLLEGE_RELEVANCE,
    MODEL_COLLEGE_EXTRACTION,
    MODEL_TUTOR_QUERY_GEN,
    MODEL_TUTOR_RELEVANCE,
    MODEL_TUTOR_EXTRACTION,
    MODEL_COOP_QUERY_GEN,
    MODEL_COOP_RELEVANCE,
    MODEL_COOP_EXTRACTION,
)


# =============================================================================
# PER-TYPE SEEN URL FILES
# =============================================================================

SEEN_URLS_FILES = {
    "k12": "seen_urls_k12.txt",
    "international": "seen_urls_intl.txt",
    "college": "seen_urls_college.txt",
    "tutor": "seen_urls_tutor.txt",
    "coop": "seen_urls_coop.txt",
}


# =============================================================================
# TARGETED MODE RUNNER
# =============================================================================

def run_targeted_phase1(
    name: str,
    regions: list[dict],  # List of region configs
    query_prompt: str,
    relevance_prompt: str,
    positive_keywords: list[str],
    negative_keywords: list[str],
    default_seed_terms: list[str],
    default_num_schools: int = 10,
    results_per_query: int = 8,
    model_query_gen: str = None,
    model_relevance: str = None,
    service_tier: str = None,
    test_mode: bool = False,
    seen_urls_file: str = None,
) -> tuple[str, list]:
    """
    TARGETED Phase 1: Generate institutions → Search → Score → Analyze → Export

    MULTI-REGION NATIVE: Processes multiple regions in one run.

    Args:
        regions: List of dicts with keys: location (required), seed_terms (optional), num_schools (optional)
                 Example: [{"location": "Miami, FL", "seed_terms": ["AP"], "num_schools": 15}]

    Returns:
        Tuple of (output_file, list of PageAnalysis)
    """
    print(f"\n{'='*60}")
    print(f"TARGETED PHASE 1: {name}")
    print(f"Processing {len(regions)} region(s)")
    print('='*60)

    all_analyses = []

    for idx, region_config in enumerate(regions, 1):
        location = region_config["location"]
        seed_terms = region_config.get("seed_terms", default_seed_terms)
        num_schools = region_config.get("num_schools", default_num_schools)

        print(f"\n{'─'*60}")
        print(f"REGION {idx}/{len(regions)}: {location}")
        print(f"{'─'*60}")

        # 1. Generate institutions and queries
        print("\n[1/5] Generating institutions to search...")
        institutions = generate_institution_queries(
            query_prompt, location, seed_terms, num_schools, model=model_query_gen, service_tier=service_tier
        )

        if not institutions:
            print(f"No institutions generated for {location}. Skipping.")
            continue

        # 2. Search
        print("\n[2/5] Searching...")
        results_with_context = run_searches_targeted(institutions, results_per_query, skip_seen=not test_mode, seen_urls_file=seen_urls_file)

        if not results_with_context:
            print(f"No search results for {location}. Skipping.")
            continue

        # 3. Score relevance (with institution context)
        print("\n[3/5] Scoring relevance...")
        scored = score_relevance_targeted(results_with_context, relevance_prompt, model=model_relevance, service_tier=service_tier)

        if not scored:
            print(f"No results passed relevance scoring for {location}. Skipping.")
            continue

        # 4. Scrape and analyze
        print("\n[4/5] Scraping and analyzing...")
        analyses = scrape_and_analyze(scored, positive_keywords, negative_keywords, location)

        if analyses:
            all_analyses.extend(analyses)
            print(f"Collected {len(analyses)} pages from {location}")

    if not all_analyses:
        print("\nNo pages analyzed across all regions.")
        return None, []

    # 5. Export combined results
    print(f"\n{'='*60}")
    print("\n[5/5] Exporting combined results for review...")
    output_file = f"{name}_analysis.xlsx"
    export_for_review(all_analyses, output_file, save_seen=not test_mode, seen_urls_file=seen_urls_file)

    _print_phase1_complete(output_file, len(all_analyses), name)
    return output_file, all_analyses




# =============================================================================
# DISCOVERY MODE RUNNER
# =============================================================================

def run_discovery_phase1(
    name: str,
    regions: list[dict],  # List of region configs
    query_prompt: str,
    relevance_prompt: str,
    positive_keywords: list[str],
    negative_keywords: list[str],
    default_seed_terms: list[str],
    entity_type: str,  # "tutor" or "coop"
    default_num_queries: int = 10,
    results_per_query: int = 10,
    model_query_gen: str = None,
    model_relevance: str = None,
    service_tier: str = None,
    test_mode: bool = False,
    seen_urls_file: str = None,
) -> tuple[str, list]:
    """
    DISCOVERY Phase 1: Generate queries → Search → Score → Analyze → Export

    MULTI-REGION NATIVE: Processes multiple regions in one run.

    Used for Tutors and Co-ops where we're discovering what exists.

    Args:
        regions: List of dicts with keys: location (required), seed_terms (optional), num_queries (optional)

    Returns:
        Tuple of (output_file, list of PageAnalysis)
    """
    print(f"\n{'='*60}")
    print(f"DISCOVERY PHASE 1: {name}")
    print(f"Processing {len(regions)} region(s)")
    print('='*60)

    all_analyses = []

    for idx, region_config in enumerate(regions, 1):
        location = region_config["location"]
        seed_terms = region_config.get("seed_terms", default_seed_terms)
        num_queries = region_config.get("num_queries", default_num_queries)

        print(f"\n{'─'*60}")
        print(f"REGION {idx}/{len(regions)}: {location}")
        print(f"{'─'*60}")

        # 1. Generate queries
        print("\n[1/5] Generating search queries...")
        queries = generate_discovery_queries(query_prompt, location, seed_terms, num_queries, model=model_query_gen, service_tier=service_tier)

        if not queries:
            print(f"No queries generated for {location}. Skipping.")
            continue

        # 2. Search
        print("\n[2/5] Searching...")
        results = run_searches_discovery(queries, entity_type, results_per_query, skip_seen=not test_mode, seen_urls_file=seen_urls_file)

        if not results:
            print(f"No search results for {location}. Skipping.")
            continue

        # 3. Score relevance
        print("\n[3/5] Scoring relevance...")
        scored = score_relevance_discovery(results, relevance_prompt, model=model_relevance, service_tier=service_tier)

        if not scored:
            print(f"No results passed relevance scoring for {location}. Skipping.")
            continue

        # 4. Scrape and analyze
        print("\n[4/5] Scraping and analyzing...")
        analyses = scrape_and_analyze(scored, positive_keywords, negative_keywords, location)

        if analyses:
            all_analyses.extend(analyses)
            print(f"Collected {len(analyses)} pages from {location}")

    if not all_analyses:
        print("\nNo pages analyzed across all regions.")
        return None, []

    # 5. Export combined results
    print(f"\n{'='*60}")
    print("\n[5/5] Exporting combined results for review...")
    output_file = f"{name}_analysis.xlsx"
    export_for_review(all_analyses, output_file, save_seen=not test_mode)

    _print_phase1_complete(output_file, len(all_analyses), name)
    return output_file, all_analyses


# =============================================================================
# PHASE 2 (same for both modes)
# =============================================================================

def run_phase2(name: str, region: str, extraction_prompt: str, model_extraction: str = None, service_tier: str = None):
    """
    Phase 2: Load approved URLs → Extract contacts → Export CSV
    """
    print(f"\n{'='*60}")
    print(f"PHASE 2: {name} - {region}")
    print('='*60)

    analysis_file = f"{name}_analysis.xlsx"
    urls = load_approved_urls(analysis_file)

    if not urls:
        print(f"No URLs in {analysis_file}. Did you review and save it?")
        return []

    print(f"\nExtracting contacts from {len(urls)} approved pages...")
    contacts = extract_contacts(urls, extraction_prompt, region, model=model_extraction, service_tier=service_tier)

    contacts = dedupe_contacts(contacts)
    output_file = f"{name}_contacts.csv"
    export_contacts(contacts, output_file)

    print(f"\n{'='*60}")
    print("PHASE 2 COMPLETE")
    print('='*60)
    print(f"Contacts: {len(contacts)}")
    print(f"Output: {output_file}")

    print_contacts(contacts, limit=5)
    return contacts


def _print_phase1_complete(output_file, count, name):
    print(f"\n{'='*60}")
    print("PHASE 1 COMPLETE")
    print('='*60)
    print(f"Output: {output_file}")
    print(f"Pages: {count}")
    print(f"\nExcel is SORTED by signals (emails, phones, indicators).")
    print(f"\nScore meaning:")
    print(f"  5-2: Scraped, has full signal data")
    print(f"  1:   Not scraped (marginal), metadata only")
    print(f"  -1:  Not scraped (scoring failed), metadata only")
    print(f"\nColor coding (for scraped rows):")
    print(f"  GREEN  = has emails, no negative keywords")
    print(f"  YELLOW = has emails but also negative keywords")
    print(f"  RED    = has negative keywords, no emails")
    print(f"\nNext steps:")
    print(f"  1. Open {output_file} in Excel")
    print(f"  2. Review and delete rows you don't want")
    print(f"  3. Save the file")
    print(f"  4. Run phase2")
    print('='*60)


# =============================================================================
# K-12 SCHOOLS (US) - TARGETED MODE
# =============================================================================

K12_POSITIVE = [
    # People / roles
    "teacher", "teachers", "faculty", "staff", "instructor",
    "department", "department head", "department chair",
    "math teacher", "science teacher", "chemistry teacher",
    "physics teacher", "biology teacher",
    "ap teacher", "ib teacher", "honors teacher",
    "academic coordinator", "curriculum coordinator",
    "instructional staff", "learning support",
    "academic support", "guidance counselor", "school counselor",

    # Subjects (STEM-heavy)
    "math", "mathematics", "algebra", "geometry",
    "precalculus", "calculus", "statistics", "probability",
    "science", "chemistry", "physics", "biology", "stem",

    # Programs / signals
    "ap", "advanced placement",
    "ib", "international baccalaureate",
    "honors", "college prep",
    "high school", "secondary school",

    # Contact signals
    "contact", "contact us", "email", "@",
    "phone", "directory", "staff directory", "faculty directory"
]

K12_NEGATIVE = [
    # Hiring / HR
    "job posting", "jobs", "careers", "employment",
    "apply now", "now hiring", "vacancy", "open position",
    "substitute", "substitute teacher",

    # Non-academic noise
    "athletics", "sports", "booster club",
    "cafeteria", "lunch menu", "nutrition",
    "bus schedule", "transportation",
    "calendar", "events", "newsletter",

    # Admin/legal junk
    "board meeting", "policy", "handbook",
    "district office", "superintendent"
]

def k12_phase1(
    regions: str | list[str] | list[dict],
    default_seed_terms: list[str] = None,
    default_num_schools: int = 10,
    results_per_query: int = 10,
    service_tier: str = None,
    name: str = None,
    test_mode: bool = False,
):
    """
    K-12 Schools (US) - Phase 1

    MULTI-REGION NATIVE: Process one or many regions in a single run.

    Args:
        regions: Single region, list of regions, or list of region configs
                 Examples:
                   "Miami, FL"  (single region)
                   ["Miami, FL", "Tampa, FL"]  (multiple regions, same settings)
                   [{"location": "Miami, FL", "seed_terms": ["AP"], "num_schools": 15}]  (per-region config)
        default_seed_terms: Default seed terms if not specified per-region
        default_num_schools: Default number of schools if not specified per-region

    Returns:
        output_file path (or None if failed)
    """
    # Normalize regions to list[dict]
    if isinstance(regions, str):
        regions = [{"location": regions}]
    elif isinstance(regions, list) and regions and isinstance(regions[0], str):
        regions = [{"location": loc} for loc in regions]

    if default_seed_terms is None:
        default_seed_terms = ["high school", "STEM program", "AP courses"]

    # Generate name if not provided
    if name is None:
        if len(regions) == 1:
            name = f"k12_{regions[0]['location'].split(',')[0].lower().replace(' ', '_')}"
        else:
            name = "k12_multi"

    output_file, _ = run_targeted_phase1(
        name=name,
        regions=regions,
        query_prompt=QUERY_GEN_SCHOOL,
        relevance_prompt=RELEVANCE_K12,
        positive_keywords=K12_POSITIVE,
        negative_keywords=K12_NEGATIVE,
        default_seed_terms=default_seed_terms,
        default_num_schools=default_num_schools,
        results_per_query=results_per_query,
        model_query_gen=MODEL_K12_QUERY_GEN,
        model_relevance=MODEL_K12_RELEVANCE,
        service_tier=service_tier,
        test_mode=test_mode,
        seen_urls_file=SEEN_URLS_FILES["k12"],
    )
    return output_file


def k12_phase2(region: str, service_tier: str = None):
    """K-12 Schools - Phase 2"""
    name = f"k12_{region.split(',')[0].lower().replace(' ', '_')}"
    return run_phase2(name, region, EXTRACT_SCHOOL, model_extraction=MODEL_K12_EXTRACTION, service_tier=service_tier)


# =============================================================================
# INTERNATIONAL SCHOOLS - TARGETED MODE
# =============================================================================

INTL_POSITIVE = [
    # People / roles
    "teacher", "teachers", "faculty", "staff", "instructor",
    "department", "department head", "head of department",
    "subject leader", "academic coordinator",
    "ib coordinator", "dp coordinator", "myp coordinator",
    "ap coordinator", "curriculum coordinator",
    "learning support", "academic support",

    # Subjects (STEM)
    "math", "mathematics", "algebra", "calculus",
    "statistics", "probability",
    "science", "chemistry", "physics", "biology", "stem",

    # Programs / curricula
    "international school", "international",
    "ib", "international baccalaureate",
    "dp", "myp", "pyp",
    "ap", "advanced placement",
    "a-level", "igcse",

    # Contact signals
    "contact", "contact us", "email", "@",
    "directory", "staff directory", "faculty directory"
]

INTL_NEGATIVE = [
    # Hiring
    "job posting", "vacancy", "careers", "employment",
    "apply now", "teacher recruitment",

    # Admissions / marketing fluff
    "admissions", "tuition", "fees",
    "prospectus", "enrollment",

    # Non-academic noise
    "sports", "athletics",
    "boarding", "hostel",
    "calendar", "events"
]

def international_phase1(
    regions: str | list[str] | list[dict],
    default_seed_terms: list[str] = None,
    default_num_schools: int = 10,
    results_per_query: int = 10,
    service_tier: str = None,
    name: str = None,
    test_mode: bool = False,
):
    """
    International Schools - Phase 1

    MULTI-REGION NATIVE: Process one or many regions in a single run.

    Args:
        regions: Single region, list of regions, or list of region configs

    Returns:
        output_file path (or None if failed)
    """
    # Normalize regions to list[dict]
    if isinstance(regions, str):
        regions = [{"location": regions}]
    elif isinstance(regions, list) and regions and isinstance(regions[0], str):
        regions = [{"location": loc} for loc in regions]

    if default_seed_terms is None:
        default_seed_terms = ["international school", "American school", "British school", "IB programme"]

    if name is None:
        if len(regions) == 1:
            name = f"intl_{regions[0]['location'].split(',')[0].lower().replace(' ', '_')}"
        else:
            name = "intl_multi"

    output_file, _ = run_targeted_phase1(
        name=name,
        regions=regions,
        query_prompt=QUERY_GEN_SCHOOL,
        relevance_prompt=RELEVANCE_INTERNATIONAL,
        positive_keywords=INTL_POSITIVE,
        negative_keywords=INTL_NEGATIVE,
        default_seed_terms=default_seed_terms,
        default_num_schools=default_num_schools,
        results_per_query=results_per_query,
        model_query_gen=MODEL_INTL_QUERY_GEN,
        model_relevance=MODEL_INTL_RELEVANCE,
        service_tier=service_tier,
        test_mode=test_mode,
        seen_urls_file=SEEN_URLS_FILES["international"],
    )
    return output_file


def international_phase2(region: str, service_tier: str = None):
    """International Schools - Phase 2"""
    name = f"intl_{region.split(',')[0].lower().replace(' ', '_')}"
    return run_phase2(name, region, EXTRACT_SCHOOL, model_extraction=MODEL_INTL_EXTRACTION, service_tier=service_tier)


# =============================================================================
# COLLEGES/UNIVERSITIES - TARGETED MODE
# =============================================================================

COLLEGE_POSITIVE = [
    # Teaching roles
    "instructor", "lecturer", "teaching faculty",
    "faculty", "professor", "adjunct",
    "teaching assistant", "ta",
    "course instructor", "course staff",

    # Admin / coordinators
    "program coordinator", "graduate coordinator",
    "department coordinator", "department administrator",
    "academic advisor", "student support",

    # Subjects (theory-heavy)
    "data science", "statistics", "statistical",
    "probability", "inference",
    "machine learning", "statistical learning",
    "linear algebra", "optimization",
    "regression", "time series",
    "computer science", "algorithms",
    "mathematics", "applied math",

    # Academic context
    "course", "syllabus", "office hours",
    "department", "people", "faculty directory",

    # Contact signals
    "email", "@", ".edu", "contact"
]

COLLEGE_NEGATIVE = [
    # Admissions
    "admissions", "apply", "application",
    "graduate admission", "phd application",
    "how to apply",

    # Research hiring
    "job opening", "faculty position",
    "postdoc", "postdoctoral",
    "fellowship", "research assistant",

    # Marketing / PR
    "news", "press release",
    "rankings", "donate"
]

def college_phase1(
    regions: str | list[str] | list[dict],
    default_seed_terms: list[str] = None,
    default_num_schools: int = 8,
    results_per_query: int = 10,
    service_tier: str = None,
    name: str = None,
    test_mode: bool = False,
):
    """
    Colleges/Universities - Phase 1

    MULTI-REGION NATIVE: Process one or many regions in a single run.

    Args:
        regions: Single region, list of regions, or list of region configs

    Returns:
        output_file path (or None if failed)
    """
    # Normalize regions to list[dict]
    if isinstance(regions, str):
        regions = [{"location": regions}]
    elif isinstance(regions, list) and regions and isinstance(regions[0], str):
        regions = [{"location": loc} for loc in regions]

    if default_seed_terms is None:
        default_seed_terms = ["data science", "statistics", "computer science", "mathematics"]

    if name is None:
        if len(regions) == 1:
            name = f"college_{regions[0]['location'].split(',')[0].lower().replace(' ', '_')}"
        else:
            name = "college_multi"

    output_file, _ = run_targeted_phase1(
        name=name,
        regions=regions,
        query_prompt=QUERY_GEN_COLLEGE,
        relevance_prompt=RELEVANCE_COLLEGE,
        positive_keywords=COLLEGE_POSITIVE,
        negative_keywords=COLLEGE_NEGATIVE,
        default_seed_terms=default_seed_terms,
        default_num_schools=default_num_schools,
        results_per_query=results_per_query,
        model_query_gen=MODEL_COLLEGE_QUERY_GEN,
        model_relevance=MODEL_COLLEGE_RELEVANCE,
        service_tier=service_tier,
        test_mode=test_mode,
        seen_urls_file=SEEN_URLS_FILES["college"],
    )
    return output_file


def college_phase2(region: str, service_tier: str = None):
    """Colleges - Phase 2"""
    name = f"college_{region.split(',')[0].lower().replace(' ', '_')}"
    return run_phase2(name, region, EXTRACT_COLLEGE, model_extraction=MODEL_COLLEGE_EXTRACTION, service_tier=service_tier)


# =============================================================================
# TUTORS - DISCOVERY MODE
# =============================================================================

TUTOR_POSITIVE = [
    # Identity
    "tutor", "private tutor", "independent tutor",
    "tutoring", "one-on-one", "tutoring service",
    "tutoring company", "tutoring center", "learning center",

    # HS Math
    "math", "algebra", "geometry", "precalculus",
    "calculus", "statistics", "trigonometry",

    # HS Science
    "chemistry", "physics", "biology",

    # HS English / History
    "english", "writing", "essay", "literature",
    "history", "economics", "government",

    # HS Languages
    "spanish", "french", "latin",

    # Test prep
    "sat", "act", "test prep", "ap", "psat",

    # College
    "data science", "linear algebra", "programming",
    "computer science", "differential equations",

    # Staff / people
    "our tutors", "meet our team", "our staff",

    # Signals
    "contact", "email", "@",
    "rates", "pricing",
    "availability", "schedule",
    "online tutoring", "zoom"
]

TUTOR_NEGATIVE = [
    # Platforms / corporate
    "franchise", "corporate tutoring",
    "learning center franchise",

    # Hiring
    "we're hiring", "join our team",
    "become a tutor",

    # Noise
    "blog", "article", "tips",
    "job board"
]


def tutor_phase1(
    regions: str | list[str] | list[dict],
    default_seed_terms: list[str] = None,
    default_num_queries: int = 10,
    results_per_query: int = 20,
    service_tier: str = None,
    name: str = None,
    test_mode: bool = False,
):
    """
    Tutors - Phase 1 (Discovery mode)

    MULTI-REGION NATIVE: Process one or many regions in a single run.

    Blind search to find independent tutors and small tutoring services.

    Args:
        regions: Single region, list of regions, or list of region configs

    Returns:
        output_file path (or None if failed)
    """
    # Normalize regions to list[dict]
    if isinstance(regions, str):
        regions = [{"location": regions}]
    elif isinstance(regions, list) and regions and isinstance(regions[0], str):
        regions = [{"location": loc} for loc in regions]

    if default_seed_terms is None:
        default_seed_terms = ["math tutor", "physics tutor", "SAT prep", "calculus tutor"]

    if name is None:
        if len(regions) == 1:
            name = f"tutor_{regions[0]['location'].split(',')[0].lower().replace(' ', '_')}"
        else:
            name = "tutor_multi"

    output_file, _ = run_discovery_phase1(
        name=name,
        regions=regions,
        query_prompt=QUERY_GEN_TUTOR,
        relevance_prompt=RELEVANCE_TUTOR,
        positive_keywords=TUTOR_POSITIVE,
        negative_keywords=TUTOR_NEGATIVE,
        default_seed_terms=default_seed_terms,
        entity_type="tutor",
        default_num_queries=default_num_queries,
        results_per_query=results_per_query,
        model_query_gen=MODEL_TUTOR_QUERY_GEN,
        model_relevance=MODEL_TUTOR_RELEVANCE,
        service_tier=service_tier,
        test_mode=test_mode,
        seen_urls_file=SEEN_URLS_FILES["tutor"],
    )
    return output_file


def tutor_phase2(region: str, service_tier: str = None):
    """Tutors - Phase 2"""
    name = f"tutor_{region.split(',')[0].lower().replace(' ', '_')}"
    return run_phase2(name, region, EXTRACT_TUTOR, model_extraction=MODEL_TUTOR_EXTRACTION, service_tier=service_tier)


# =============================================================================
# CO-OPS - DISCOVERY MODE
# =============================================================================

COOP_POSITIVE = [
    # Identity
    "co-op", "coop", "homeschool",
    "homeschool co-op", "tutorial",
    "learning center", "academy",

    # Roles
    "director", "coordinator",
    "teacher", "instructor",

    # Academics
    "classes", "courses", "academics",
    "high school", "secondary",
    "math", "algebra", "calculus",
    "statistics", "science",
    "chemistry", "physics", "stem",

    # Contact signals
    "contact", "email", "@",
    "registration", "schedule"
]

COOP_NEGATIVE = [
    # Non-operational
    "facebook group", "facebook.com",
    "meetup", "playgroup",

    # Commerce noise
    "curriculum for sale", "amazon",
    "store", "shop",

    # Ideology-only
    "statement of faith", "doctrine"
]


def coop_phase1(
    regions: str | list[str] | list[dict],
    default_seed_terms: list[str] = None,
    default_num_queries: int = 10,
    results_per_query: int = 20,
    service_tier: str = None,
    name: str = None,
    test_mode: bool = False,
):
    """
    Homeschool Co-ops - Phase 1 (Discovery mode)

    MULTI-REGION NATIVE: Process one or many regions in a single run.

    Blind search to find legitimate co-ops and learning centers.

    Args:
        regions: Single region, list of regions, or list of region configs

    Returns:
        output_file path (or None if failed)
    """
    # Normalize regions to list[dict]
    if isinstance(regions, str):
        regions = [{"location": regions}]
    elif isinstance(regions, list) and regions and isinstance(regions[0], str):
        regions = [{"location": loc} for loc in regions]

    if default_seed_terms is None:
        default_seed_terms = ["homeschool co-op", "homeschool tutorial", "learning center"]

    if name is None:
        if len(regions) == 1:
            name = f"coop_{regions[0]['location'].split(',')[0].lower().replace(' ', '_')}"
        else:
            name = "coop_multi"

    output_file, _ = run_discovery_phase1(
        name=name,
        regions=regions,
        query_prompt=QUERY_GEN_COOP,
        relevance_prompt=RELEVANCE_COOP,
        positive_keywords=COOP_POSITIVE,
        negative_keywords=COOP_NEGATIVE,
        default_seed_terms=default_seed_terms,
        entity_type="coop",
        default_num_queries=default_num_queries,
        results_per_query=results_per_query,
        model_query_gen=MODEL_COOP_QUERY_GEN,
        model_relevance=MODEL_COOP_RELEVANCE,
        service_tier=service_tier,
        test_mode=test_mode,
        seen_urls_file=SEEN_URLS_FILES["coop"],
    )
    return output_file


def coop_phase2(region: str, service_tier: str = None):
    """Co-ops - Phase 2"""
    name = f"coop_{region.split(',')[0].lower().replace(' ', '_')}"
    return run_phase2(name, region, EXTRACT_COOP, model_extraction=MODEL_COOP_EXTRACTION, service_tier=service_tier)


# =============================================================================
# DIRECT URL RUN (skip search)
# =============================================================================

def run_from_urls(urls: list[str], region: str, extraction_prompt: str, output_name: str):
    """
    Extract contacts from specific URLs (skip search/scoring).
    
    Example:
        from prompts import EXTRACT_SCHOOL
        run_from_urls(["https://school.edu/staff"], "Miami, FL", EXTRACT_SCHOOL, "manual")
    """
    print(f"\n{'='*60}")
    print(f"DIRECT URL RUN: {output_name}")
    print('='*60)
    
    contacts = extract_contacts(urls, extraction_prompt, region)
    contacts = dedupe_contacts(contacts)
    
    export_contacts(contacts, f"{output_name}_contacts.csv")
    print_contacts(contacts, limit=5)
    return contacts


# =============================================================================
# MAIN
# =============================================================================

if __name__ == "__main__":
    print("""
╔═══════════════════════════════════════════════════════════════════╗
║                      OUTREACH PIPELINE                            ║
╠═══════════════════════════════════════════════════════════════════╣
║  SETUP:                                                           ║
║    pip install requests beautifulsoup4 openpyxl                   ║
║    export SERPER_API_KEY="..."                                    ║
║    export OPENAI_API_KEY="..."                                    ║
╠═══════════════════════════════════════════════════════════════════╣
║  SINGLE REGION:                                                   ║
║    k12_phase1("Miami, FL", ["public HS", "AP", "STEM"])           ║
║    international_phase1("Dubai, UAE", ["American", "British"])    ║
║    college_phase1("Boston, MA", ["data science", "statistics"])   ║
║    tutor_phase1("Denver, CO", ["math tutor", "SAT prep"])         ║
║    coop_phase1("Austin, TX", ["homeschool co-op"])                ║
║                                                                   ║
╠═══════════════════════════════════════════════════════════════════╣
║  MULTI-REGION (single combined Excel, filter by Region column):   ║
║                                                                   ║
║    multi_region_k12_phase1([                                      ║
║        ("Miami, FL", ["public HS", "AP"]),                        ║
║        ("Atlanta, GA", ["magnet", "STEM"]),                       ║
║        ("Houston, TX", None),  # uses default seeds               ║
║    ])                                                             ║
║                                                                   ║
║    multi_region_international_phase1([                            ║
║        ("Dubai, UAE", ["American school"]),                       ║
║        ("Singapore", ["international school"]),                   ║
║    ])                                                             ║
║                                                                   ║
║    multi_region_phase2("k12_multi_analysis.xlsx", EXTRACT_SCHOOL) ║
║                                                                   ║
╠═══════════════════════════════════════════════════════════════════╣
║  DEDUP FILES (edit to allow reprocessing):                        ║
║    seen_urls.txt   - URLs already processed (phase 1)             ║
║    seen_emails.txt - Emails already extracted (phase 2)           ║
║    seen_phones.txt - Phones already extracted (phase 2)           ║
║                                                                   ║
╠═══════════════════════════════════════════════════════════════════╣
║  FLOW:                                                            ║
║    1. Run phase1 → generates Excel with Region column             ║
║    2. Open Excel, delete bad rows, save                           ║
║    3. Run phase2 → extracts contacts to CSV                       ║
╚═══════════════════════════════════════════════════════════════════╝
    """)
    
    # --- SINGLE REGION ---
    # k12_phase1("Miami, FL", ["public high school", "AP program"])
    # k12_phase2("Miami, FL")
    
    # --- MULTI-REGION (recommended) ---
    # multi_region_k12_phase1([
    #     ("Miami, FL", ["public high school", "AP"]),
    #     ("Atlanta, GA", ["magnet school", "STEM"]),
    #     ("Houston, TX", None),
    # ])
    # multi_region_phase2("k12_multi_analysis.xlsx", EXTRACT_SCHOOL)
    
    # multi_region_international_phase1([
    #     ("Dubai, UAE", ["American school", "British school"]),
    #     ("Singapore", ["international school", "IB"]),
    #     ("Hong Kong", None),
    # ])
    # multi_region_phase2("intl_multi_analysis.xlsx", EXTRACT_SCHOOL)
    
    print("\nUncomment a function above to run.")


# =============================================================================
# CLI - Run from JSON config file
# =============================================================================

def run_from_config(config_file: str, job_name: str = None, dry_run: bool = False):
    """
    Execute jobs from JSON configuration file.

    Args:
        config_file: Path to JSON config file
        job_name: Optional - run specific job only
        dry_run: If True, print what would be executed without running
    """
    import json

    # Load config
    with open(config_file, 'r') as f:
        config = json.load(f)

    jobs = config.get("jobs", [])
    defaults = config.get("defaults", {})

    print(f"""
╔═══════════════════════════════════════════════════════════════════╗
║              OUTREACH PIPELINE - CONTACT SCRAPER                  ║
╠═══════════════════════════════════════════════════════════════════╣
║  Config: {config_file:<56} ║
║  Jobs: {len(jobs):<58} ║
╚═══════════════════════════════════════════════════════════════════╝
""")

    # Filter jobs if specific job requested
    if job_name:
        jobs = [j for j in jobs if j.get("name") == job_name]
        if not jobs:
            print(f"❌ Job '{job_name}' not found in config")
            return

    # Execute each job
    for idx, job in enumerate(jobs, 1):
        name = job.get("name", f"job_{idx}")
        job_type = job.get("type")
        phase = job.get("phase", "phase1")
        regions = job.get("regions", [])

        print(f"\n{'='*70}")
        print(f"JOB {idx}/{len(jobs)}: {name} ({job_type} - {phase})")
        print(f"{'='*70}")

        if dry_run:
            print(f"  Type: {job_type}")
            print(f"  Phase: {phase}")
            print(f"  Regions: {len(regions)}")
            for r in regions:
                loc = r.get('location', r) if isinstance(r, dict) else r
                print(f"    - {loc}")
            continue

        # Get settings (job overrides defaults)
        service_tier = job.get("service_tier", defaults.get("service_tier"))
        results_per_query_targeted = job.get("results_per_query", defaults.get("results_per_query_targeted", 10))
        results_per_query_discovery = job.get("results_per_query", defaults.get("results_per_query_discovery", 20))
        test_mode = config.get("test_mode", False)

        # Execute based on type and phase
        if phase == "phase1":
            output_file = None
            if job_type == "k12":
                k12_phase1(
                    regions=regions,
                    default_seed_terms=job.get("default_seed_terms"),
                    default_num_schools=job.get("default_num_schools", 10),
                    results_per_query=results_per_query_targeted,
                    service_tier=service_tier,
                    name=name,
                    test_mode=test_mode,
                )
                output_file = f"{name}_analysis.csv"
            elif job_type == "international":
                international_phase1(
                    regions=regions,
                    default_seed_terms=job.get("default_seed_terms"),
                    default_num_schools=job.get("default_num_schools", 10),
                    results_per_query=results_per_query_targeted,
                    service_tier=service_tier,
                    name=name,
                    test_mode=test_mode,
                )
                output_file = f"{name}_analysis.csv"
            elif job_type == "college":
                college_phase1(
                    regions=regions,
                    default_seed_terms=job.get("default_seed_terms"),
                    default_num_schools=job.get("default_num_schools", 8),
                    results_per_query=results_per_query_targeted,
                    service_tier=service_tier,
                    name=name,
                    test_mode=test_mode,
                )
                output_file = f"{name}_analysis.csv"
            elif job_type == "tutor":
                tutor_phase1(
                    regions=regions,
                    default_seed_terms=job.get("default_seed_terms"),
                    default_num_queries=job.get("default_num_queries", 10),
                    results_per_query=results_per_query_discovery,
                    service_tier=service_tier,
                    name=name,
                    test_mode=test_mode,
                )
                output_file = f"{name}_analysis.csv"
            elif job_type == "coop":
                coop_phase1(
                    regions=regions,
                    default_seed_terms=job.get("default_seed_terms"),
                    default_num_queries=job.get("default_num_queries", 10),
                    results_per_query=results_per_query_discovery,
                    service_tier=service_tier,
                    name=name,
                    test_mode=test_mode,
                )
                output_file = f"{name}_analysis.csv"
            else:
                print(f"❌ Unknown job type: {job_type}")

            # Send email with attachment (check for both .xlsx and .csv)
            if output_file:
                from services import send_email_with_attachment
                import os

                # Check if xlsx exists (openpyxl installed), else use csv
                xlsx_file = output_file.replace('.csv', '.xlsx')
                if os.path.exists(xlsx_file):
                    actual_file = xlsx_file
                elif os.path.exists(output_file):
                    actual_file = output_file
                else:
                    actual_file = None

                if actual_file:
                    send_email_with_attachment(
                        to_emails=["herwaldwolfgang@gmail.com", "jesuisanhthu@gmail.com"],
                        subject=f"Scraping Results: {name}",
                        body=f"Attached are the results from job: {name}\n\nConfig: {config_file}\nJob type: {job_type}\nRegions: {len(regions)}",
                        attachment_path=actual_file
                    )

        elif phase == "phase2":
            # Phase 2 - extract contacts from approved URLs
            region = job.get("region", "")  # For single-region phase2

            if job_type == "k12":
                k12_phase2(region, service_tier=service_tier)
            elif job_type == "international":
                international_phase2(region, service_tier=service_tier)
            elif job_type == "college":
                college_phase2(region, service_tier=service_tier)
            elif job_type == "tutor":
                tutor_phase2(region, service_tier=service_tier)
            elif job_type == "coop":
                coop_phase2(region, service_tier=service_tier)

        else:
            print(f"❌ Unknown phase: {phase}")

    print(f"\n{'='*70}")
    print(f"✅ All jobs complete!")
    print(f"{'='*70}")


def cli_main():
    """CLI entry point."""
    import sys
    import argparse

    parser = argparse.ArgumentParser(
        description="Run contact scraping jobs from JSON config file",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
  python run.py config.json                    # Run all jobs
  python run.py config.json --job florida_k12  # Run specific job
  python run.py config.json --dry-run          # Show what would run
  python run.py config.json --list             # List all jobs
        """
    )

    parser.add_argument("config", nargs="?", help="Path to JSON config file")
    parser.add_argument("--job", help="Run specific job by name")
    parser.add_argument("--dry-run", action="store_true", help="Show what would be executed")
    parser.add_argument("--list", action="store_true", help="List all jobs in config")

    args = parser.parse_args()

    if not args.config:
        print("""
╔═══════════════════════════════════════════════════════════════════╗
║              OUTREACH PIPELINE - CONTACT SCRAPER                  ║
╠═══════════════════════════════════════════════════════════════════╣
║  Usage: python run.py <config.json>                               ║
║                                                                   ║
║  Examples:                                                        ║
║    python run.py config.json                                      ║
║    python run.py config.json --job florida_k12                    ║
║    python run.py config.json --dry-run                            ║
║                                                                   ║
║  See config.json for example configuration                        ║
╚═══════════════════════════════════════════════════════════════════╝
        """)
        sys.exit(0)

    if args.list:
        import json
        with open(args.config, 'r') as f:
            config = json.load(f)

        print("\nJobs in config:")
        for idx, job in enumerate(config.get("jobs", []), 1):
            name = job.get("name", f"job_{idx}")
            job_type = job.get("type", "unknown")
            phase = job.get("phase", "phase1")
            regions = job.get("regions", [])
            print(f"  {idx}. {name} ({job_type}, {phase}, {len(regions)} regions)")
        sys.exit(0)

    # Run jobs
    run_from_config(args.config, job_name=args.job, dry_run=args.dry_run)


# Only run CLI if executed as script (not when imported)
if __name__ == "__main__" and len(__import__('sys').argv) > 1:
    cli_main()
