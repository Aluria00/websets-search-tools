from typing import List, Dict, Any, Optional, Set
from dataclasses import dataclass
from search.query_intelligence import QueryIntent, QueryCategory, IndustryType
import requests
from urllib.parse import quote_plus, urljoin, urlparse
import re
from bs4 import BeautifulSoup
import asyncio
import aiohttp
from concurrent.futures import ThreadPoolExecutor
import logging
from langchain_anthropic import ChatAnthropic
from langchain.schema import HumanMessage, SystemMessage
from app.config import config

@dataclass
class DynamicSource:
    url: str
    relevance_score: float
    domain: str
    title: str
    snippet: str
    estimated_results: int
    crawl_priority: int  # 1-10

@dataclass
class SearchStrategy:
    search_queries: List[str]
    result_filters: List[str]
    max_sources_per_query: int
    include_domains: Optional[List[str]] = None
    exclude_domains: Optional[List[str]] = None

class DynamicSourceDiscovery:
    def __init__(self, search_api_key: Optional[str] = None):
        self.search_api_key = search_api_key
        self.session = requests.Session()
        self.session.headers.update({
            'User-Agent': 'Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36'
        })
        
        # LLM for query planning (no preset domains)
        self.llm = ChatAnthropic(
            model=config.LLM_MODEL,
            temperature=0.1,
            anthropic_api_key=config.ANTHROPIC_API_KEY
        )
        # Domains we avoid when guarded or paywalled for default discovery
        self.avoided_domains = [
            'crunchbase.com', 'angel.co', 'linkedin.com'
        ]

    def discover_sources(self, intent: QueryIntent, max_sources: int = 10, raw_query: Optional[str] = None) -> List[DynamicSource]:
        """Dynamically discover relevant sources based on query intent"""
        
        # Generate search strategies
        strategies = self._generate_search_strategies(intent, raw_query)
        
        all_sources = []
        
        # Execute each search strategy
        for strategy in strategies:
            sources = self._execute_search_strategy(strategy, intent)
            all_sources.extend(sources)
        
        # Remove duplicates and score sources
        unique_sources = self._deduplicate_sources(all_sources)
        scored_sources = self._score_sources(unique_sources, intent)
        
        # Sort by relevance and return top results
        scored_sources.sort(key=lambda x: x.relevance_score, reverse=True)
        return scored_sources[:max_sources]

    def _generate_search_strategies(self, intent: QueryIntent, raw_query: Optional[str]) -> List[SearchStrategy]:
        """Generate multiple search strategies based on intent"""
        
        strategies = []
        
        # Strategy 1: LLM-derived search plan from user intent
        llm_queries = self._build_llm_queries(intent, raw_query)
        if llm_queries:
            strategies.append(SearchStrategy(
                search_queries=llm_queries,
                result_filters=[],
                max_sources_per_query=6,
                exclude_domains=self.avoided_domains
            ))
        
        # Strategy 2: Industry-specific search
        if intent.industry:
            industry_queries = self._build_industry_queries(intent)
            strategies.append(SearchStrategy(
                search_queries=industry_queries,
                result_filters=[],
                max_sources_per_query=3
            ))
        
        # Strategy 3: Location-specific search
        if intent.location:
            location_queries = self._build_location_queries(intent)
            strategies.append(SearchStrategy(
                search_queries=location_queries,
                result_filters=[],
                max_sources_per_query=3
            ))
        
        # Strategy 4: Technology-specific search
        if intent.technologies:
            tech_queries = self._build_technology_queries(intent)
            strategies.append(SearchStrategy(
                search_queries=tech_queries,
                result_filters=[],
                max_sources_per_query=2
            ))

        # Strategy 5: Human-like permutations with temporal focus and synonyms
        human_queries = self._build_human_queries(intent)
        if human_queries:
            strategies.append(SearchStrategy(
                search_queries=human_queries,
                result_filters=[],
                max_sources_per_query=5,
                exclude_domains=self.avoided_domains
            ))
            
        return strategies

    def _build_base_queries(self, intent: QueryIntent) -> List[str]:
        """Build base search queries for the primary category"""
        
        base_terms = {
            QueryCategory.STARTUPS: ['startups', 'companies', 'ventures', 'emerging companies'],
            QueryCategory.JOBS: ['jobs', 'careers', 'hiring', 'employment'],
            QueryCategory.NEWS: ['news', 'updates', 'announcements', 'press releases'],
            QueryCategory.COMPANIES: ['companies', 'businesses', 'corporations', 'organizations']
        }
        
        category_terms = base_terms.get(intent.primary_category, ['companies'])
        queries = []
        
        for term in category_terms[:2]:  # Use top 2 terms
            query_parts = [term]
            
            if intent.industry:
                query_parts.append(intent.industry.value.replace('_', ' '))
            
            if intent.location:
                query_parts.append(f'"{intent.location}"')
            
            if intent.company_size:
                if 'small' in intent.company_size.lower() or 'startup' in intent.company_size.lower():
                    query_parts.append('startup')
                elif 'large' in intent.company_size.lower():
                    query_parts.append('enterprise')
            
            queries.append(' '.join(query_parts))
        
        return queries

    def _build_industry_queries(self, intent: QueryIntent) -> List[str]:
        """Build industry-specific search queries"""
        
        industry_name = intent.industry.value.replace('_', ' ')
        
        queries = [
            f'{industry_name} companies directory',
            f'{industry_name} startups list',
            f'best {industry_name} companies'
        ]
        
        if intent.location:
            queries.append(f'{industry_name} companies in {intent.location}')
            
        return queries

    def _build_location_queries(self, intent: QueryIntent) -> List[str]:
        """Build location-specific search queries"""
        
        category_map = {
            QueryCategory.STARTUPS: 'startups',
            QueryCategory.JOBS: 'jobs',
            QueryCategory.NEWS: 'tech news',
            QueryCategory.COMPANIES: 'companies'
        }
        
        category_term = category_map.get(intent.primary_category, 'companies')
        
        return [
            f'{category_term} in {intent.location}',
            f'{intent.location} {category_term} directory',
            f'local {category_term} {intent.location}'
        ]

    def _build_technology_queries(self, intent: QueryIntent) -> List[str]:
        """Build technology-specific search queries"""
        
        queries = []
        category_term = intent.primary_category.value
        
        for tech in intent.technologies[:3]:  # Top 3 technologies
            queries.extend([
                f'{tech} {category_term}',
                f'companies using {tech}'
            ])
            
        return queries

    def _execute_search_strategy(self, strategy: SearchStrategy, intent: QueryIntent) -> List[DynamicSource]:
        """Execute a search strategy and return discovered sources"""
        
        sources = []
        
        for query in strategy.search_queries:
            # Try multiple search approaches
            search_results = []
            
            # Approach 1: Use search engine API if available
            api_results = self._search_with_api(query, strategy)
            if api_results:
                search_results.extend(api_results)
            
            # Approach 2: Use DuckDuckGo (no API key needed)
            search_results.extend(self._search_duckduckgo(query, strategy))

            # Approach 3: Google News RSS for fresh articles
            search_results.extend(self._search_google_news_rss(query, strategy))
            
            # Convert search results to DynamicSource objects
            for result in search_results[:strategy.max_sources_per_query]:
                source = self._create_dynamic_source(result, intent)
                if source:
                    sources.append(source)
        
        return sources

    def _build_human_queries(self, intent: QueryIntent) -> List[str]:
        """Generate richer human-like query permutations based on the intent."""
        queries: List[str] = []
        location = intent.location or ""
        industry = (intent.industry.value.replace('_', ' ') if intent.industry else "")
        primary = intent.primary_category.value

        temporal_syn = [
            "new", "opening soon", "coming soon", "launching", "grand opening",
            "opening this month", "opening this year", "opens next month"
        ]

        # Location permutations
        loc_terms = [location]
        if location:
            loc_lower = location.lower()
            if "new york" in loc_lower:
                loc_terms += ["nyc", "manhattan", "brooklyn", "queens"]
            if "san francisco" in loc_lower:
                loc_terms += ["sf", "bay area"]

        # Category synonyms
        category_map = {
            'startups': ["startups", "companies"],
            'companies': ["companies", "businesses"],
            'news': ["news", "announcements", "press"],
            'jobs': ["jobs", "hiring"]
        }
        cat_terms = category_map.get(primary, [primary])

        # Compose permutations
        base_subjects = []
        if industry:
            base_subjects.append(industry)
        # Heuristic: if user likely means restaurants
        if not industry and any(k in primary for k in ["companies", "news"]):
            base_subjects.append("restaurant")
            base_subjects.append("restaurants")

        for subj in base_subjects or [primary]:
            for t in temporal_syn:
                for loc in loc_terms or [""]:
                    q_parts = [subj, t]
                    if loc:
                        q_parts.append(loc)
                    queries.append(" ".join(q_parts).strip())

        # Add generic “best sources” patterns to trigger lists/directories
        for loc in loc_terms or [""]:
            subj = base_subjects[0] if base_subjects else primary
            queries.append(f"{subj} openings {loc}".strip())
            queries.append(f"new {subj} {loc}".strip())

        # Deduplicate
        return list(dict.fromkeys([q for q in queries if len(q) >= 8]))

    def _build_llm_queries(self, intent: QueryIntent, raw_query: Optional[str]) -> List[str]:
        """Use the LLM to derive search queries from the user's intent without preset domains."""
        try:
            system = SystemMessage(content=(
                "You are a senior internet researcher. Parse the user intent and produce diverse web search queries.\n"
                "Instructions:\n"
                "- Extract parts of speech: nouns (subjects), verbs (actions), adjectives/adverbs (modifiers), locations, dates/time.\n"
                "- Generate 12-20 distinct queries that a human analyst would try.\n"
                "- Cover verticals: local news, city/government permits/business licenses, chamber of commerce, local blogs, forums (e.g., Reddit),\n"
                "  event calendars, Facebook pages/events, community newspapers.\n"
                "- Use temporal phrasing: 'new', 'opening soon', 'coming soon', 'grand opening', 'soft opening', 'this month', 'this year'.\n"
                "- Expand locality variants and neighborhoods (e.g., city abbreviations, counties, nearby towns).\n"
                "- Do NOT include or favor specific startup/guarded domains.\n"
                "- Output strictly JSON with a single key 'queries': string[]."
            ))
            raw_text = []
            if intent.location:
                raw_text.append(f"location: {intent.location}")
            if intent.industry:
                raw_text.append(f"industry: {intent.industry.value}")
            if intent.time_frame:
                raw_text.append(f"time_frame: {intent.time_frame}")
            human = HumanMessage(content=(
                f"Intent summary: category={intent.primary_category.value}; {'; '.join(raw_text)}.\n"
                f"Original query: {raw_query or ''}\n"
                "Generate the queries now."
            ))
            resp = self.llm.invoke([system, human])
            text = (resp.content or "").strip()
            import json, re
            if text.startswith('```json'):
                text = text[7:]
            if text.endswith('```'):
                text = text[:-3]
            data = None
            try:
                data = json.loads(text)
            except Exception:
                m = re.search(r"\{[\s\S]*\}", text)
                if m:
                    data = json.loads(m.group())
            queries = data.get('queries', []) if isinstance(data, dict) else []
            # Deduplicate and cap to 20
            seen = set()
            filtered: List[str] = []
            for q in queries:
                if isinstance(q, str):
                    qs = q.strip()
                    if len(qs) >= 6 and qs.lower() not in seen:
                        seen.add(qs.lower())
                        filtered.append(qs)
                        if len(filtered) >= 20:
                            break
            return filtered
        except Exception as e:
            logging.debug(f"LLM query planning failed: {e}")
            return []

    def _search_google_news_rss(self, query: str, strategy: SearchStrategy) -> List[Dict[str, Any]]:
        """Search Google News RSS for recent articles matching the query."""
        try:
            rss_url = f"https://news.google.com/rss/search?q={quote_plus(query)}&hl=en-US&gl=US&ceid=US:en"
            resp = self.session.get(rss_url, timeout=10)
            if resp.status_code != 200:
                return []
            soup = BeautifulSoup(resp.text, 'xml')
            items = soup.find_all('item')[:5]
            results: List[Dict[str, Any]] = []
            for item in items:
                link_tag = item.find('link')
                title_tag = item.find('title')
                if not link_tag or not title_tag:
                    continue
                url = link_tag.text
                title = title_tag.text
                snippet = item.find('description').text if item.find('description') else ''
                if self._should_include_domain(url, strategy):
                    results.append({'url': url, 'title': title, 'snippet': snippet})
            return results
        except Exception as e:
            logging.debug(f"Google News RSS search failed for '{query}': {e}")
            return []

    def _search_duckduckgo(self, query: str, strategy: SearchStrategy) -> List[Dict[str, Any]]:
        """Search using DuckDuckGo instant answers API and fallback methods"""
        
        results = []
        
        # Try DuckDuckGo instant answers API first
        try:
            api_url = f"https://api.duckduckgo.com/?q={quote_plus(query)}&format=json&no_html=1&skip_disambig=1"
            response = self.session.get(api_url, timeout=10)
            data = response.json()
            
            # Extract results from API response
            if 'RelatedTopics' in data:
                for topic in data['RelatedTopics'][:5]:
                    if isinstance(topic, dict) and 'FirstURL' in topic and 'Text' in topic:
                        url = topic['FirstURL']
                        title = topic.get('Text', '').split(' - ')[0]
                        snippet = topic.get('Text', '')
                        
                        if url and title and self._should_include_domain(url, strategy):
                            results.append({
                                'url': url,
                                'title': title,
                                'snippet': snippet
                            })
            
            # If we got results from API, return them
            if results:
                return results
                
        except Exception as e:
            logging.debug(f"DuckDuckGo API search failed for query '{query}': {e}")
        
        # No static domain fallbacks; rely on LLM queries + RSS/DDG only
        return []

    # Removed static fallback sources; discovery is fully dynamic

    def _search_with_api(self, query: str, strategy: SearchStrategy) -> List[Dict[str, Any]]:
        """Search using a search API: prefer custom Swagger SERP if configured; fallback to SerpAPI."""
        try:
            from app.config import config
            # Prefer custom Swagger API if configured
            if config.CUSTOM_SERP_BASE_URL and config.CUSTOM_SERP_ACCESS_TOKEN:
                api_url = config.CUSTOM_SERP_BASE_URL.rstrip('/') + '/api/SERP/GoogleSearch'
                params = {
                    'q': query,
                    'gl': 'us',
                    'hl': 'en',
                    'location': 'United+States',
                    'num': 20,
                    'start': 0
                }
                headers = {'accessToken': config.CUSTOM_SERP_ACCESS_TOKEN}
                resp = self.session.get(api_url, params=params, headers=headers, timeout=20)
                if resp.status_code == 200:
                    text = resp.text or ''
                    # The API returns text/plain with JSON; parse and extract 'organic'
                    results: List[Dict[str, Any]] = []
                    import json, re
                    data = None
                    try:
                        data = resp.json()
                    except Exception:
                        m = re.search(r"\{[\s\S]*\}\s*$", text)
                        if m:
                            try:
                                data = json.loads(m.group())
                            except Exception:
                                data = None
                    if isinstance(data, dict):
                        organic = data.get('organic', []) or []
                        for item in organic[:min(len(organic), 20)]:
                            url = item.get('link') or item.get('url')
                            title = item.get('title', '')
                            snippet = item.get('description', '')
                            if url and title and self._should_include_domain(url, strategy):
                                results.append({'url': url, 'title': title, 'snippet': snippet})
                    if not results:
                        # Fallback: regex URLs from plain text
                        import re
                        for m in re.finditer(r'https?://[^\s)]+', text):
                            url = m.group(0)
                            if self._should_include_domain(url, strategy):
                                results.append({'url': url, 'title': url, 'snippet': ''})
                    if results:
                        return results
            # Fallback to SerpAPI
            if config.SERPAPI_KEY:
                api_url = "https://serpapi.com/search.json"
                params = {
                    'engine': 'google',
                    'q': query,
                    'num': 10,
                    'api_key': config.SERPAPI_KEY
                }
                resp = self.session.get(api_url, params=params, timeout=15)
                if resp.status_code != 200:
                    return []
                data = resp.json()
                organic = data.get('organic_results', []) or []
                results: List[Dict[str, Any]] = []
                for item in organic[:10]:
                    url = item.get('link')
                    title = item.get('title', '')
                    snippet = item.get('snippet', '')
                    if url and title and self._should_include_domain(url, strategy):
                        results.append({'url': url, 'title': title, 'snippet': snippet})
                return results
            return []
        except Exception as e:
            logging.debug(f"SerpAPI search failed for '{query}': {e}")
            return []

    def _should_include_domain(self, url: str, strategy: SearchStrategy) -> bool:
        """Check if a domain should be included based on strategy filters"""
        
        domain = urlparse(url).netloc.lower()
        
        # Check exclude list
        if strategy.exclude_domains:
            if any(excluded in domain for excluded in strategy.exclude_domains):
                return False
        
        # Check include list (if specified)
        if strategy.include_domains:
            return any(included in domain for included in strategy.include_domains)
        
        # Default: include if not explicitly excluded
        return True

    def _create_dynamic_source(self, search_result: Dict[str, Any], intent: QueryIntent) -> Optional[DynamicSource]:
        """Create a DynamicSource from search result"""
        
        try:
            url = search_result['url']
            domain = urlparse(url).netloc.lower()
            
            # Skip invalid URLs
            if not url.startswith('http'):
                return None
            
            # Calculate initial relevance score
            relevance_score = self._calculate_relevance_score(search_result, intent)
            
            # Estimate results this source might provide
            estimated_results = self._estimate_source_results(domain, intent)
            
            # Set crawl priority
            crawl_priority = self._calculate_crawl_priority(domain, intent, relevance_score)
            
            return DynamicSource(
                url=url,
                relevance_score=relevance_score,
                domain=domain,
                title=search_result.get('title', ''),
                snippet=search_result.get('snippet', ''),
                estimated_results=estimated_results,
                crawl_priority=crawl_priority
            )
            
        except Exception as e:
            logging.warning(f"Failed to create dynamic source: {e}")
            return None

    def _calculate_relevance_score(self, search_result: Dict[str, Any], intent: QueryIntent) -> float:
        """Calculate enhanced relevance score for a search result"""
        
        score = 0.0
        title = search_result.get('title', '').lower()
        snippet = search_result.get('snippet', '').lower()
        url = search_result.get('url', '').lower()
        domain = urlparse(search_result.get('url', '')).netloc.lower()
        
        # Domain authority bonus
        high_authority_domains = {
            'crunchbase.com': 5.0,
            'ycombinator.com': 4.5,
            'angel.co': 4.0,
            'linkedin.com': 4.0,
            'techcrunch.com': 3.5,
            'github.com': 3.0,
            'stackshare.io': 3.0,
        }
        
        for auth_domain, bonus in high_authority_domains.items():
            if auth_domain in domain:
                score += bonus
                break
        
        # Score based on category keywords with enhanced weights
        category_keywords = {
            QueryCategory.STARTUPS: ['startup', 'company', 'venture', 'entrepreneur', 'founders'],
            QueryCategory.JOBS: ['job', 'career', 'hiring', 'employment', 'positions', 'work'],
            QueryCategory.NEWS: ['news', 'update', 'announcement', 'press', 'latest', 'funding'],
            QueryCategory.COMPANIES: ['company', 'business', 'corporation', 'organization', 'firm']
        }
        
        keywords = category_keywords.get(intent.primary_category, [])
        for keyword in keywords:
            if keyword in title:
                score += 3.0  # Increased weight for title matches
            if keyword in snippet:
                score += 1.5  # Increased weight for snippet matches
            if keyword in url:
                score += 1.0  # Increased weight for URL matches
        
        # Enhanced industry scoring
        if intent.industry:
            industry_terms = intent.industry.value.replace('_', ' ').split()
            industry_synonyms = {
                'ai': ['ai', 'artificial intelligence', 'machine learning', 'ml'],
                'fintech': ['fintech', 'financial technology', 'finance', 'banking'],
                'ml': ['machine learning', 'ai', 'artificial intelligence', 'ml']
            }
            
            all_terms = industry_terms[:]
            for term in industry_terms:
                if term in industry_synonyms:
                    all_terms.extend(industry_synonyms[term])
            
            for term in set(all_terms):  # Remove duplicates
                if term.lower() in title:
                    score += 2.5
                if term.lower() in snippet:
                    score += 1.5
                if term.lower() in url:
                    score += 1.0
        
        # Enhanced location scoring
        if intent.location:
            location_variations = [intent.location.lower()]
            # Add common variations
            if 'san francisco' in intent.location.lower():
                location_variations.extend(['sf', 'bay area', 'silicon valley'])
            elif 'new york' in intent.location.lower():
                location_variations.extend(['nyc', 'manhattan'])
            
            for loc in location_variations:
                if loc in title:
                    score += 2.0
                if loc in snippet:
                    score += 1.5
                if loc in url:
                    score += 1.0
        
        # Enhanced technology scoring
        if intent.technologies:
            for tech in intent.technologies:
                tech_lower = tech.lower()
                if tech_lower in title:
                    score += 1.5
                if tech_lower in snippet:
                    score += 1.0
                if tech_lower in url:
                    score += 0.5
        
        # Time relevance bonus
        if intent.time_frame:
            time_keywords = ['2024', '2025', 'recent', 'latest', 'new', 'current']
            for keyword in time_keywords:
                if keyword in title or keyword in snippet:
                    score += 1.0
                    break
        
        # URL structure bonus (specific pages vs homepages)
        if '/companies' in url or '/startups' in url or '/jobs' in url:
            score += 2.0
        elif url.count('/') > 3:  # Deeper URLs likely more specific
            score += 1.0
        elif url.endswith('/') or url.split('/')[-1] == '':  # Homepage penalty
            score -= 1.0
        
        return min(score, 15.0)  # Increased cap

    def _estimate_source_results(self, domain: str, intent: QueryIntent) -> int:
        """Estimate how many results this source might provide"""
        
        # High-volume sources
        if any(d in domain for d in ['crunchbase.com', 'linkedin.com', 'indeed.com']):
            return 50
        
        # Medium-volume sources
        if any(d in domain for d in ['ycombinator.com', 'angel.co', 'glassdoor.com']):
            return 25
        
        # News/blog sources
        if any(d in domain for d in ['techcrunch.com', 'venturebeat.com']):
            return 10
        
        # Default estimation
        return 5

    def _calculate_crawl_priority(self, domain: str, intent: QueryIntent, relevance_score: float) -> int:
        """Calculate crawl priority (1-10)"""
        
        base_priority = min(int(relevance_score), 8)

        # Heuristic boosts without preset domain lists
        # Prefer deeper, specific paths over homepages
        if domain.count('.') <= 2:
            base_priority += 0
        # Location and recency can be inferred from relevance_score (already includes text signals)
        
        return max(1, min(base_priority, 10))

    def _deduplicate_sources(self, sources: List[DynamicSource]) -> List[DynamicSource]:
        """Remove duplicate sources based on domain"""
        
        seen_domains = set()
        unique_sources = []
        
        for source in sources:
            if source.domain not in seen_domains:
                seen_domains.add(source.domain)
                unique_sources.append(source)
        
        return unique_sources

    def _score_sources(self, sources: List[DynamicSource], intent: QueryIntent) -> List[DynamicSource]:
        """Final scoring and ranking of sources"""
        
        for source in sources:
            # Penalize low-quality domains
            if any(spam_indicator in source.domain for spam_indicator in ['spam', 'fake', 'scam']):
                source.relevance_score -= 5.0
        
        return sources

# Test function
def test_dynamic_discovery():
    """Test the dynamic source discovery system"""
    
    from search.query_intelligence import QueryIntelligence
    
    qi = QueryIntelligence()
    discovery = DynamicSourceDiscovery()
    
    test_queries = [
        "AI startups in San Francisco",
        "Software engineering jobs remote",
        "Fintech news latest funding"
    ]
    
    for query in test_queries:
        print(f"\n🔍 Query: {query}")
        intent = qi.analyze_query(query)
        sources = discovery.discover_sources(intent, max_sources=5)
        
        print(f"  📊 Discovered {len(sources)} sources:")
        for i, source in enumerate(sources, 1):
            print(f"    {i}. {source.domain} (score: {source.relevance_score:.1f})")
            print(f"       🔗 {source.url[:80]}...")
            print(f"       📝 {source.title[:60]}...")

if __name__ == "__main__":
    test_dynamic_discovery()