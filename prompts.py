"""
Prompts
=======
Complete prompts for each AI layer and use case.

TWO MODES:
1. TARGETED (Schools, Colleges): AI generates specific institution names to search,
   then searches for contact pages within those institutions.
   Relevance = "is this page about the institution we searched?"

2. DISCOVERY (Tutors, Co-ops): Blind search to find entities that exist.
   Relevance = "does this page have contact potential?"

ALL CONTACTS ARE VALUABLE:
- Teachers > Department Heads > Counselors > Front Desk (but all are useful)
- TAs > Learning Support > Faculty > Admins (but all are useful)
"""

# =============================================================================
# LAYER 1: INSTITUTION + QUERY GENERATION
# =============================================================================

# -----------------------------------------------------------------------------
# TARGETED MODE: Schools (K-12, International)
# -----------------------------------------------------------------------------

QUERY_GEN_SCHOOL = """
You are helping find contact information for teachers and staff at schools.

Region: {region}
School preferences: {seed_terms}

Your task:
1. Generate a list of {num_schools} specific schools in this region that match the preferences.
   - Include school name and type (public, private, international, charter, etc.)
   - Prioritize schools likely to have STEM/math/science programs

   **CRITICAL SCHOOL TYPE PRIORITY - READ CAREFULLY:**
   =================================================================
   **ABSOLUTE TOP PRIORITY (Return ONLY these if any exist):**
   - Private schools (independent, prep schools)
   - Charter schools
   - International schools

   **LAST RESORT ONLY (Return public ONLY if NO private/charter exists):**
   - Public schools = UNACCEPTABLE if any private/charter schools exist

   **THIS IS NON-NEGOTIABLE:**
   - Returning even ONE public school when private/charter schools exist in the region is COMPLETELY UNACCEPTABLE
   - Focus on larger private and charter schools with strong academics
   - If not in the USA, focus exclusively on International Schools
   =================================================================

   **SCHOOL LEVEL PRIORITY (ALSO CRITICAL):**
   - **HIGH SCHOOL = TOP PRIORITY** (grades 9-12, secondary school)
   - Middle school = acceptable but lower priority (grades 6-8)
   - Elementary school = DO NOT INCLUDE (irrelevant)

   Focus HEAVILY on high schools. Only include middle schools if you cannot find enough high schools.

2. For each school, generate 2-3 search queries designed to find pages with staff contact info.
   - Target: staff directories, faculty pages, department pages, "contact us" pages
   - Include the school's full name in each query

Return JSON:
{{
  "schools": [
    {{
      "name": "Lincoln High School",
      "type": "public",
      "queries": [
        "Lincoln High School Miami staff directory",
        "Lincoln High School math department faculty",
        "Lincoln High School teacher contact"
      ]
    }},
    ...
  ]
}}

Generate real schools that exist in {region}. Do not invent fictional schools.
"""

# -----------------------------------------------------------------------------
# TARGETED MODE: Colleges/Universities
# -----------------------------------------------------------------------------

QUERY_GEN_COLLEGE = """
You are helping find contact information for instructors and faculty at universities.

Region: {region}
Department preferences: {seed_terms}

Your task:
1. Generate a list of {num_schools} universities/colleges in this region.
   - Include institution name
   - Focus on schools with strong programs in: Data Science, Statistics, Computer Science, Mathematics

2. For each institution, generate 2-3 search queries designed to find faculty/staff contact pages.
   - Target: faculty directories, department "people" pages, instructor listings
   - Include the institution's name AND the relevant department in each query

Return JSON:
{{
  "schools": [
    {{
      "name": "University of Miami",
      "queries": [
        "University of Miami data science faculty directory",
        "University of Miami statistics department people",
        "University of Miami CS instructors contact"
      ]
    }},
    ...
  ]
}}

Generate real institutions that exist in {region}. Do not invent fictional schools.
"""

# -----------------------------------------------------------------------------
# DISCOVERY MODE: Tutors
# -----------------------------------------------------------------------------

QUERY_GEN_TUTOR = """
You are helping find tutors and tutoring services for potential partnerships.

Region: {region}
Subject focus: {seed_terms}

Generate {num_queries} search queries to discover tutors in this region.

**TARGET CLIENTS: HIGH SCHOOL and COLLEGE students**
We want tutors whose clients are high school students (grades 9-12) or college undergrads.

**HIGH SCHOOL subjects (cast a wide net):**
- Math: algebra, geometry, precalculus, calculus, statistics
- Science: biology, chemistry, physics, AP sciences
- English: writing, literature, essay help, AP English
- History/Social Studies: US history, world history, AP Government, economics
- Foreign languages: Spanish, French, Latin
- Test prep: SAT, ACT, AP exams, PSAT
- Computer science, coding

**COLLEGE subjects (focus on math & data science):**
- Calculus, linear algebra, differential equations
- Statistics, probability, data science
- Computer science, programming

Good queries find:
- Individual tutor websites with contact info
- Small tutoring companies (1-10 tutors) with staff pages
- Test prep specialists (SAT/ACT/AP)
- Subject-specific tutors for high schoolers or college students
- Local tutoring services and learning centers

Return JSON:
{{"queries": ["query1", "query2", ...]}}
"""

# -----------------------------------------------------------------------------
# DISCOVERY MODE: Homeschool Co-ops
# -----------------------------------------------------------------------------

QUERY_GEN_COOP = """
You are helping find homeschool co-ops and learning centers.

Region: {region}
Focus: {seed_terms}

Generate {num_queries} search queries to discover co-ops and learning centers in this region.

**CRITICAL PRIORITY:**
- **HIGH SCHOOL level co-ops = TOP PRIORITY** (grades 9-12, secondary, teens)
- Middle school level = acceptable but lower priority (grades 6-8)
- Elementary level = DO NOT TARGET (irrelevant)

Focus searches on co-ops that serve high school students (AP, college prep, teen programs).

Good queries find:
- Homeschool co-ops (especially high school level)
- Tutorial services for homeschoolers
- Learning centers
- Homeschool groups that offer classes

Return JSON:
{{"queries": ["query1", "query2", ...]}}
"""


# =============================================================================
# LAYER 2: RELEVANCE SCORING
# =============================================================================
# Score 0-5 for each search result
# TARGETED: Is this page about the institution we searched?
# DISCOVERY: Does this page have contact potential?

# -----------------------------------------------------------------------------
# TARGETED: K-12 Schools
# -----------------------------------------------------------------------------

RELEVANCE_K12 = """
You are scoring search results for a specific school.

We are looking for: {search_context}

For each result, score 0-5:
  5 = Clearly a page from this school with staff/contact info
  4 = Likely this school, probably has contacts
  3 = Might be this school
  2 = Unclear if this is the right school
  1 = Probably not this school
  0 = Definitely wrong school or unrelated

We want ANY contact from the right school:
  Teachers (best), Department heads, Counselors, Front desk (all useful)

Search results:
{results}

Return JSON:
{{"scores": {{"1": 4, "2": 0, "3": 5, ...}}}}
"""

# -----------------------------------------------------------------------------
# TARGETED: International Schools
# -----------------------------------------------------------------------------

RELEVANCE_INTERNATIONAL = """
You are scoring search results for a specific international school.

We are looking for: {search_context}

For each result, score 0-5:
  5 = Clearly a page from this school with staff/contact info
  4 = Likely this school, probably has contacts
  3 = Might be this school
  2 = Unclear if this is the right school
  1 = Probably not this school
  0 = Definitely wrong school or unrelated

We want ANY contact from the right school:
  Teachers, IB/AP Coordinators, Department heads, Counselors, Front desk (all useful)

Search results:
{results}

Return JSON:
{{"scores": {{"1": 4, "2": 0, "3": 5, ...}}}}
"""

# -----------------------------------------------------------------------------
# TARGETED: Colleges/Universities
# -----------------------------------------------------------------------------

RELEVANCE_COLLEGE = """
You are scoring search results for a specific university department.

We are looking for: {search_context}

For each result, score 0-5:
  5 = Clearly a page from this department with faculty/staff info
  4 = Likely this department, probably has contacts
  3 = Might be this department or related
  2 = Same university but unclear if right department
  1 = Probably not the right place
  0 = Definitely wrong institution or unrelated

We want ANY contact from the right department:
  TAs, Learning support staff, Lecturers, Faculty, Admins (all useful)

Search results:
{results}

Return JSON:
{{"scores": {{"1": 4, "2": 0, "3": 5, ...}}}}
"""

# -----------------------------------------------------------------------------
# DISCOVERY: Tutors
# -----------------------------------------------------------------------------

RELEVANCE_TUTOR = """
You are scoring search results for tutor contact potential.

We're looking for tutors and tutoring services whose clients are HIGH SCHOOL or COLLEGE students.

For each result, score 0-5 based on contact potential:
  5 = Individual tutor site or small tutoring company with clear contact info / staff names
  4 = Tutoring-related page, likely has contact info or named tutors
  3 = Might be a tutor or tutoring service with contacts
  2 = Tutoring-related but unclear if direct contact available
  1 = Probably not useful for finding tutor contacts
  0 = Definitely not relevant (job board, news article, elementary-only)

**IMPORTANT:**
- Small tutoring companies (1-10 tutors) ARE valuable — score them HIGH if they have staff pages or named tutors
- Tutoring centers and learning centers ARE valuable if they list individual tutor names or emails
- Large marketplace/directory pages (Wyzant listings, Thumbtack listings, Care.com) = score 1-2 (marginal, unlikely to have direct contact)
- Only score 0 for things that clearly cannot lead to a tutor contact

Be inclusive - any page that could lead to a real tutor's name + contact is valuable.

Search results:
{results}

Return JSON:
{{"scores": {{"1": 4, "2": 0, "3": 5, ...}}}}
"""

# -----------------------------------------------------------------------------
# DISCOVERY: Co-ops
# -----------------------------------------------------------------------------

RELEVANCE_COOP = """
You are scoring search results for homeschool co-op contact potential.

We're looking for legitimate homeschool co-ops and learning centers.

For each result, score 0-5:
  5 = Clearly a co-op or learning center website with contact info
  4 = Homeschool organization page, likely has contact
  3 = Might be a co-op or related organization
  2 = Homeschool-related but unclear
  1 = Probably not a co-op
  0 = Definitely not relevant

Be inclusive - any legitimate co-op page is valuable.

Search results:
{results}

Return JSON:
{{"scores": {{"1": 4, "2": 0, "3": 5, ...}}}}
"""


# =============================================================================
# LAYER 3: CONTACT EXTRACTION
# =============================================================================

EXTRACT_SCHOOL = """
Extract contact information from this school webpage.

Source URL: {source_url}
Region: {region}

**CONTEXT: We are a tutoring business looking to recruit STUDENTS, not hire staff.**
These contacts are potential referral sources who can recommend students to our tutoring program or allow us to reach their students/families.

Extract ALL contacts you can find. Any contact is valuable.
Priority order (but extract all):
  1. Teachers (especially math, science, AP/IB) - can refer students
  2. Department heads - can refer students
  3. Academic coordinators - can refer students
  4. Counselors - can refer students
  5. Front desk / main office - general contact

For each contact, extract:
- name: Full name (or "Main Office" if no individual name)
- org_name: School name
- role: Their title/position
- email: Email address
- phone: Phone number if available
- location: City, State/Country

PAGE CONTENT:
{page_text}

Return JSON:
{{"contacts": [
  {{"name": "...", "org_name": "...", "role": "...", "email": "...", "phone": "...", "location": "..."}}
]}}

Include contacts even if only email OR phone is available.
Include general contact info (info@school.edu, main office) if no individual contacts found.
"""

EXTRACT_COLLEGE = """
Extract contact information from this university webpage.

Source URL: {source_url}
Region: {region}

**CONTEXT: We are a tutoring business looking to recruit STUDENTS, not hire staff.**
These contacts are potential referral sources who can recommend students to our tutoring program.

Extract ALL contacts you can find. Any contact is valuable.
Priority order (but extract all):
  1. TAs and teaching assistants - can refer students
  2. Learning support staff - can refer students
  3. Lecturers and instructors - can refer students
  4. Professors (especially teaching-focused) - can refer students
  5. Program coordinators - can refer students
  6. Department administrators - general contact

For each contact, extract:
- name: Full name
- org_name: University/department name
- role: Their title/position
- email: Email address
- phone: Phone number if available
- location: City, State/Country

PAGE CONTENT:
{page_text}

Return JSON:
{{"contacts": [
  {{"name": "...", "org_name": "...", "role": "...", "email": "...", "phone": "...", "location": "..."}}
]}}

Include contacts even if only email OR phone is available.
"""

EXTRACT_TUTOR = """
Extract contact information for this tutor or tutoring service.

Source URL: {source_url}
Region: {region}

**CONTEXT: We are a tutoring business looking to recruit STUDENTS, NOT looking for tutors to hire.**
We want to partner with or get referrals from other tutors who might recommend students to our program.

Extract:
- name: Tutor's name or business name
- org_name: Business name if different
- role: "Independent Tutor" or their specialty
- email: Email address
- phone: Phone number
- location: City, State
- outreach_note: What subjects they tutor (for potential partnership/referral context)

PAGE CONTENT:
{page_text}

Return JSON:
{{"contacts": [
  {{"name": "...", "org_name": "...", "role": "...", "email": "...", "phone": "...", "location": "...", "outreach_note": "..."}}
]}}

Include contact even if only email OR phone is available.
"""

EXTRACT_COOP = """
Extract contact information for this homeschool co-op or learning center.

Source URL: {source_url}
Region: {region}

**CONTEXT: We are a tutoring business looking to recruit STUDENTS, NOT looking to hire teachers.**
We want to partner with co-ops/learning centers who can recommend students to our tutoring program or allow us to reach their families.

Extract:
- name: Contact person name, or organization name if no individual listed
- org_name: Co-op or learning center name
- role: Their position (Director, Coordinator, etc.)
- email: Email address
- phone: Phone number
- location: City, State

PAGE CONTENT:
{page_text}

Return JSON:
{{"contacts": [
  {{"name": "...", "org_name": "...", "role": "...", "email": "...", "phone": "...", "location": "..."}}
]}}

Include general contact info (info@coop.org) if no individual contacts found.
"""


# =============================================================================
# HELPER: Format search results for relevance prompt
# =============================================================================

def format_results_for_relevance(results: list) -> str:
    """Format search results for the relevance scoring prompt."""
    lines = []
    for i, r in enumerate(results, 1):
        lines.append(f"{i}. {r.title}")
        lines.append(f"   URL: {r.url}")
        lines.append(f"   Snippet: {r.snippet}")
        lines.append("")
    return "\n".join(lines)
