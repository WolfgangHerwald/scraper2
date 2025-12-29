"""
Data Models
===========
Plain containers. No methods, no logic.
"""

from dataclasses import dataclass, field
from typing import Optional


@dataclass
class SearchResult:
    """
    One result from web search (Serper).
    
    relevancy_score gets populated after LLM filtering:
        0 = reject (not worth scraping)
        1-5 = relevancy score (5 = highly relevant)
    """
    url: str
    title: str
    snippet: str
    position: Optional[int] = None      # Rank in search results
    domain: Optional[str] = None        # Just the domain (e.g., "school.edu")
    date: Optional[str] = None          # Published date if available
    relevancy_score: Optional[int] = None  # 0-5, set by LLM filter


@dataclass
class PageAnalysis:
    """
    Signals extracted from a scraped page.

    Used for human filtering - all the info needed to decide
    whether to run expensive LLM extraction on this page.
    """
    url: str
    title: str
    region: str  # Which location this page is from (for multi-region tracking)
    school: str = ""  # School name (or "NA" for tutors/coops)
    school_type: str = ""  # Private, Charter, International, Public, Unknown, tutor, coop

    # Extracted signals
    emails_found: list[str] = field(default_factory=list)
    phones_found: list[str] = field(default_factory=list)
    
    # Keyword matches
    positive_keywords_found: list[str] = field(default_factory=list)
    negative_keywords_found: list[str] = field(default_factory=list)
    
    # Contact page indicators
    contact_indicators: list[str] = field(default_factory=list)
    
    # From search/scoring
    relevancy_score: int = -1  # 0-5 from LLM, -1 means scoring failed
    search_snippet: Optional[str] = None  # Can be empty from Serper
    search_context: str = ""  # What was searched (institution name OR query)
    
    # Counts for easy spreadsheet sorting
    email_count: int = 0
    phone_count: int = 0
    positive_keyword_count: int = 0
    negative_keyword_count: int = 0
    indicator_count: int = 0


@dataclass
class Contact:
    """Final output: a person or org ready for outreach."""
    name: str
    org_name: str
    role: Optional[str] = None
    email: Optional[str] = None
    phone: Optional[str] = None
    location: Optional[str] = None
    source_url: Optional[str] = None
    tags: list[str] = field(default_factory=list)
    outreach_note: Optional[str] = None
