import asyncio
from typing import List, Dict, Any, Optional, Set, Tuple
from dataclasses import dataclass, field
from datetime import datetime
import logging
from search.query_intelligence import QueryIntelligence, QueryIntent
from search.dynamic_source_discovery import DynamicSourceDiscovery, DynamicSource
from search.focused_crawler import FocusedCrawler, CrawlResult
import json
import re
import hashlib
from collections import defaultdict

@dataclass
class SearchResult:
    title: str
    url: str
    snippet: str
    score: float
    metadata: Dict[str, Any]
    entities: Dict[str, List[str]]
    source_domain: str
    timestamp: datetime

@dataclass
class SearchResponse:
    query: str
    intent: QueryIntent
    results: List[SearchResult]
    sources_used: List[str]
    total_crawled: int
    processing_time: float
    suggestions: List[str]
    parallel_queries_used: List[str] = field(default_factory=list)
    urls_deduped: int = 0
    early_stopped: bool = False

class IntelligentSearchEngine:
    def __init__(self, cache_dir: str = "cache", max_concurrent_crawls: int = 10):
        self.query_intelligence = QueryIntelligence()
        self.source_discovery = DynamicSourceDiscovery()
        self.focused_crawler = FocusedCrawler(
            max_concurrent=max_concurrent_crawls,  # Higher concurrency for Firecrawl
            cache_dir=cache_dir,
            use_js_rendering=True  # Force Firecrawl usage
        )
        
        # Search configuration - Conservative limits to control costs
        self.config = {
            'max_sources_per_query': 5,    # Reduced - only crawl top sources
            'max_results_per_source': 3,   # Much lower per source
            'min_relevance_score': 2.0,    # Higher bar for quality
            'max_total_results': 15,       # Cap total results
            'early_stop_threshold': 8,     # Stop early when we have good results
            'enable_parallel_queries': True,
            'max_parallel_queries': 2,     # Fewer parallel queries
            'url_dedup_enabled': True,
            'max_crawl_budget': 20,        # HARD LIMIT: Max pages to crawl total
            'sufficient_results_threshold': 5,  # Stop if we get this many good results
            'quality_over_quantity': True   # Prefer fewer high-quality results
        }
        
        # Track seen URLs for deduplication
        self.seen_urls: Set[str] = set()
        self.url_hashes: Set[str] = set()
        
        logging.basicConfig(level=logging.INFO)
        self.logger = logging.getLogger(__name__)

    async def search(self, query: str, limit: Optional[int] = None) -> SearchResponse:
        """Execute intelligent search with parallel queries and enhanced pipeline"""
        
        start_time = datetime.now()
        self.logger.info(f"🔍 Starting intelligent search for: '{query}'")
        
        # Reset deduplication tracking
        self.seen_urls.clear()
        self.url_hashes.clear()
        
        try:
            # Step 1: Analyze query intent
            self.logger.info("📊 Analyzing query intent...")
            intent = self.query_intelligence.analyze_query(query)
            self.logger.info(f"   Category: {intent.primary_category.value}")
            if intent.industry:
                self.logger.info(f"   Industry: {intent.industry.value}")
            if intent.location:
                self.logger.info(f"   Location: {intent.location}")
            
            # Step 2: Generate parallel search queries
            parallel_queries = []
            if self.config['enable_parallel_queries']:
                self.logger.info("🔀 Generating parallel search queries...")
                parallel_queries = await self._generate_parallel_queries(query, intent)
                self.logger.info(f"   Generated {len(parallel_queries)} parallel queries")
                for pq in parallel_queries:
                    self.logger.info(f"   - {pq}")
            
            # Step 3: Discover sources for all queries in parallel
            all_sources = []
            early_stopped = False
            
            if parallel_queries:
                # Run source discovery for all queries in parallel
                discovery_tasks = [
                    self._discover_sources_for_query(q, intent)
                    for q in [query] + parallel_queries
                ]
                sources_lists = await asyncio.gather(*discovery_tasks)
                
                # Deduplicate and combine sources
                seen_domains = set()
                for sources_list in sources_lists:
                    for source in sources_list:
                        if source.domain not in seen_domains:
                            all_sources.append(source)
                            seen_domains.add(source.domain)
            else:
                # Single query source discovery
                all_sources = self.source_discovery.discover_sources(
                    intent,
                    max_sources=self.config['max_sources_per_query'],
                    raw_query=query
                )
            
            # Sort by relevance and limit
            all_sources.sort(key=lambda s: s.relevance_score, reverse=True)
            sources = all_sources[:self.config['max_sources_per_query']]
            
            self.logger.info(f"   Total unique sources: {len(sources)}")
            for source in sources:
                self.logger.info(f"   - {source.domain} (score: {source.relevance_score:.1f})")
            
            # Step 4: Execute focused crawling with smart budget management
            self.logger.info("🕷️  Starting focused crawling (depth=0, budget-controlled)...")
            crawl_results = []
            urls_deduped = 0
            pages_crawled = 0
            
            # Process sources one by one with intelligent stopping
            for source in sources:
                # Check hard budget limit
                if pages_crawled >= self.config['max_crawl_budget']:
                    self.logger.info(f"💰 Budget limit reached: {pages_crawled} pages crawled")
                    early_stopped = True
                    break
                
                # Check if we have sufficient good results
                good_results = [r for r in crawl_results if r.relevance_score >= self.config['min_relevance_score']]
                if len(good_results) >= self.config['sufficient_results_threshold']:
                    self.logger.info(f"✅ Sufficient quality results: {len(good_results)} good results found")
                    early_stopped = True
                    break
                
                # Crawl this source (limited pages per source)
                self.logger.info(f"🎯 Crawling {source.domain} (budget: {pages_crawled}/{self.config['max_crawl_budget']})")
                source_results = await self._crawl_with_dedup([source], intent)
                
                # Add results and track budget
                for result in source_results:
                    if self._is_duplicate_url(result.url):
                        urls_deduped += 1
                        continue
                    crawl_results.append(result)
                    pages_crawled += 1
                
                # Quality check: if this source gave us good results, we might be done
                new_good_results = [r for r in source_results if r.relevance_score >= self.config['min_relevance_score']]
                if len(new_good_results) >= 2:  # This source was productive
                    self.logger.info(f"🎯 Productive source found: {len(new_good_results)} good results from {source.domain}")
                
                # Brief pause between sources to be respectful
                await asyncio.sleep(0.5)
            
            self.logger.info(f"   Crawled {len(crawl_results)} unique pages ({urls_deduped} duplicates removed)")
            
            # Step 4: Process and rank results
            self.logger.info("🏆 Processing and ranking results...")
            search_results = self._process_crawl_results(crawl_results, intent, query)
            
            # Apply limit if specified
            if limit:
                search_results = search_results[:limit]
            
            # Step 5: Generate suggestions
            suggestions = self._generate_suggestions(intent, search_results)
            
            processing_time = (datetime.now() - start_time).total_seconds()
            
            response = SearchResponse(
                query=query,
                intent=intent,
                results=search_results,
                sources_used=[source.domain for source in sources],
                total_crawled=len(crawl_results),
                processing_time=processing_time,
                suggestions=suggestions,
                parallel_queries_used=parallel_queries,
                urls_deduped=urls_deduped,
                early_stopped=early_stopped
            )
            
            self.logger.info(f"✅ Search completed in {processing_time:.2f}s")
            self.logger.info(f"   Returned {len(search_results)} results")
            
            return response
            
        except Exception as e:
            self.logger.error(f"❌ Search failed: {e}")
            raise

    def _process_crawl_results(self, crawl_results: List[CrawlResult], intent: QueryIntent, query: str) -> List[SearchResult]:
        """Convert crawl results to search results with enhanced scoring"""
        
        search_results = []
        
        for crawl_result in crawl_results:
            # Enhanced relevance scoring
            enhanced_score = self._calculate_enhanced_score(crawl_result, intent, query)
            
            # Skip results below minimum threshold
            if enhanced_score < self.config['min_relevance_score']:
                continue
            
            # Generate snippet
            snippet = self._generate_snippet(crawl_result.content, query)
            
            search_result = SearchResult(
                title=crawl_result.title,
                url=crawl_result.url,
                snippet=snippet,
                score=enhanced_score,
                metadata=crawl_result.metadata,
                entities=crawl_result.extracted_entities,
                source_domain=crawl_result.metadata.get('domain', ''),
                timestamp=crawl_result.timestamp
            )
            
            search_results.append(search_result)
        
        # Sort by enhanced score
        search_results.sort(key=lambda x: x.score, reverse=True)
        
        # Apply diversity ranking to avoid too many results from same domain
        diverse_results = self._apply_diversity_ranking(search_results)
        
        return diverse_results[:self.config['max_total_results']]

    async def _generate_parallel_queries(self, query: str, intent: QueryIntent) -> List[str]:
        """Generate parallel search queries using LLM-based planning"""
        
        parallel_queries = []
        
        # Generate query variations based on intent
        if intent.location:
            # Location-based variations
            parallel_queries.append(f"{query} headquarters")
            parallel_queries.append(f"best {intent.primary_category.value} {intent.location}")
        
        if intent.industry:
            # Industry-specific variations
            industry_terms = intent.industry.value.replace('_', ' ')
            parallel_queries.append(f"{industry_terms} companies {intent.location or ''}")
            parallel_queries.append(f"leading {industry_terms} startups")
        
        if intent.technologies:
            # Technology-focused variations
            for tech in intent.technologies[:2]:  # Top 2 technologies
                parallel_queries.append(f"{tech} {intent.primary_category.value} companies")
        
        # Action-based variations (detect verbs in query)
        action_verbs = self._extract_action_verbs(query)
        if action_verbs:
            for verb in action_verbs[:1]:  # Top verb
                parallel_queries.append(f"how to {verb} {intent.primary_category.value}")
        
        # Temporal variations
        temporal_terms = ['latest', 'new', 'recent', '2024', '2025']
        if any(term in query.lower() for term in temporal_terms):
            parallel_queries.append(f"trending {intent.primary_category.value} {datetime.now().year}")
        
        # Limit and deduplicate
        seen = set()
        unique_queries = []
        for q in parallel_queries:
            if q and q.lower() not in seen and q.lower() != query.lower():
                seen.add(q.lower())
                unique_queries.append(q)
        
        return unique_queries[:self.config['max_parallel_queries']]
    
    def _extract_action_verbs(self, query: str) -> List[str]:
        """Extract action verbs from query for intent understanding"""
        
        action_verbs = [
            'find', 'search', 'get', 'locate', 'discover', 'identify',
            'build', 'create', 'develop', 'start', 'launch',
            'hire', 'recruit', 'employ', 'join',
            'invest', 'fund', 'raise', 'acquire'
        ]
        
        query_lower = query.lower()
        found_verbs = []
        
        for verb in action_verbs:
            if verb in query_lower:
                found_verbs.append(verb)
        
        return found_verbs
    
    async def _discover_sources_for_query(self, query: str, intent: QueryIntent) -> List[DynamicSource]:
        """Discover sources for a specific query"""
        
        try:
            return self.source_discovery.discover_sources(
                intent,
                max_sources=self.config['max_sources_per_query'] // 2,  # Fewer per query
                raw_query=query
            )
        except Exception as e:
            self.logger.warning(f"Failed to discover sources for '{query}': {e}")
            return []
    
    async def _crawl_with_dedup(self, sources: List[DynamicSource], intent: QueryIntent) -> List[CrawlResult]:
        """Crawl sources with URL deduplication"""
        
        results = await self.focused_crawler.crawl_sources(sources, intent)
        
        # Filter out duplicates
        unique_results = []
        for result in results:
            if not self._is_duplicate_url(result.url):
                unique_results.append(result)
                self._mark_url_seen(result.url)
        
        return unique_results
    
    def _is_duplicate_url(self, url: str) -> bool:
        """Check if URL is a duplicate using multiple strategies"""
        
        # Normalize URL
        normalized = self._normalize_url(url)
        
        # Check exact match
        if normalized in self.seen_urls:
            return True
        
        # Check content hash (for similar URLs with different params)
        url_hash = hashlib.md5(normalized.encode()).hexdigest()
        if url_hash in self.url_hashes:
            return True
        
        return False
    
    def _mark_url_seen(self, url: str):
        """Mark URL as seen for deduplication"""
        
        normalized = self._normalize_url(url)
        self.seen_urls.add(normalized)
        
        url_hash = hashlib.md5(normalized.encode()).hexdigest()
        self.url_hashes.add(url_hash)
    
    def _normalize_url(self, url: str) -> str:
        """Normalize URL for deduplication"""
        
        # Remove common tracking params
        url = re.sub(r'[?&](utm_[^&]+|ref=[^&]+|source=[^&]+)', '', url)
        
        # Remove trailing slashes
        url = url.rstrip('/')
        
        # Lowercase
        url = url.lower()
        
        # Remove www
        url = url.replace('://www.', '://')
        
        return url

    def _calculate_enhanced_score(self, crawl_result: CrawlResult, intent: QueryIntent, query: str) -> float:
        """Calculate enhanced relevance score with generic features"""
        
        base_score = crawl_result.relevance_score
        content_lower = f"{crawl_result.title} {crawl_result.content}".lower()
        
        # 1. Term Overlap Score (exact and fuzzy matching)
        query_terms = query.lower().split()
        term_overlap_score = 0
        for term in query_terms:
            # Exact match
            if term in content_lower:
                term_overlap_score += 1.0
                # Title bonus
                if term in crawl_result.title.lower():
                    term_overlap_score += 0.5
            # Fuzzy match (substring)
            elif any(term in word for word in content_lower.split()):
                term_overlap_score += 0.3
        
        # 2. Verb/Action Alignment Score
        action_score = 0
        action_verbs = self._extract_action_verbs(query)
        content_verbs = self._extract_action_verbs(crawl_result.content)
        
        for verb in action_verbs:
            if verb in content_verbs:
                action_score += 1.5  # High weight for action alignment
        
        # 3. Temporal Signal Score
        temporal_score = 0
        temporal_patterns = [
            (r'\b202[4-5]\b', 2.0),  # Current years
            (r'\b(today|yesterday|this week|this month)\b', 1.5),
            (r'\b(recent|recently|latest|new|updated)\b', 1.0),
            (r'\b(last year|201\d|200\d)\b', -0.5)  # Older content penalty
        ]
        
        for pattern, weight in temporal_patterns:
            if re.search(pattern, content_lower):
                temporal_score += weight
                break  # Use first match only
        
        # 4. Location Match Score
        location_score = 0
        if intent.location:
            location_lower = intent.location.lower()
            # Exact location match
            if location_lower in content_lower:
                location_score += 2.0
            # Partial match (e.g., "San Francisco" matches "SF")
            location_parts = location_lower.split()
            for part in location_parts:
                if len(part) > 2 and part in content_lower:
                    location_score += 0.5
        
        # 5. Novelty/Diversity Score
        novelty_score = 0
        # Check if this result brings new entities
        if crawl_result.extracted_entities:
            unique_entities = 0
            for entities in crawl_result.extracted_entities.values():
                # Count entities we haven't seen before (simplified)
                unique_entities += min(len(entities), 2)  # Cap per type
            novelty_score = unique_entities * 0.3
        
        # 6. Content Richness Score
        richness_score = 0
        # Length signals
        if len(crawl_result.content) > 300:
            richness_score += 0.5
        if len(crawl_result.content) > 500:
            richness_score += 0.3
        
        # Structure signals (lists, numbers, etc.)
        if re.findall(r'\d+\.', crawl_result.content):  # Numbered lists
            richness_score += 0.3
        if re.findall(r'[-•]', crawl_result.content):  # Bullet points
            richness_score += 0.2
        if re.findall(r'\$[\d,]+', crawl_result.content):  # Money amounts
            richness_score += 0.4
        
        # 7. Domain Authority Bonus (simplified)
        domain_score = 0
        authority_domains = {
            'crunchbase.com': 1.5,
            'ycombinator.com': 1.5,
            'techcrunch.com': 1.2,
            'linkedin.com': 1.0,
            'github.com': 1.0,
            'producthunt.com': 0.8
        }
        
        domain = crawl_result.metadata.get('domain', '')
        for auth_domain, bonus in authority_domains.items():
            if auth_domain in domain:
                domain_score = bonus
                break
        
        # 8. Query Intent Alignment
        intent_score = 0
        if intent.primary_category:
            category_keywords = {
                'startups': ['startup', 'founder', 'funding', 'seed', 'series'],
                'jobs': ['hiring', 'position', 'role', 'career', 'opportunity'],
                'news': ['announced', 'launches', 'raises', 'acquires'],
                'companies': ['company', 'corporation', 'business', 'enterprise']
            }
            
            keywords = category_keywords.get(intent.primary_category.value.lower(), [])
            for keyword in keywords:
                if keyword in content_lower:
                    intent_score += 0.4
        
        # Combine all scores with weights
        total_score = (
            base_score * 0.5 +  # Base relevance
            term_overlap_score * 1.0 +  # Term matching
            action_score * 1.2 +  # Action alignment
            temporal_score * 0.8 +  # Temporal relevance
            location_score * 1.0 +  # Location matching
            novelty_score * 0.6 +  # Diversity bonus
            richness_score * 0.7 +  # Content quality
            domain_score * 0.5 +  # Authority
            intent_score * 0.8  # Intent alignment
        )
        
        return max(total_score, 0.1)  # Minimum score

    def _generate_snippet(self, content: str, query: str, max_length: int = 200) -> str:
        """Generate contextual snippet highlighting query terms"""
        
        if not content:
            return ""
        
        query_terms = [term.lower() for term in query.split()]
        content_lower = content.lower()
        
        # Find the best position that contains query terms
        best_pos = 0
        best_score = 0
        
        for i in range(0, len(content) - max_length, 20):
            snippet = content[i:i + max_length].lower()
            score = sum(1 for term in query_terms if term in snippet)
            if score > best_score:
                best_score = score
                best_pos = i
        
        # Extract snippet
        snippet = content[best_pos:best_pos + max_length].strip()
        
        # Clean up snippet (don't start/end mid-word)
        if best_pos > 0:
            space_idx = snippet.find(' ')
            if space_idx > 0:
                snippet = snippet[space_idx:].strip()
        
        last_space = snippet.rfind(' ')
        if last_space > max_length * 0.8:
            snippet = snippet[:last_space].strip()
        
        # Add ellipsis if needed
        if len(snippet) < len(content) - best_pos:
            snippet += "..."
        
        return snippet

    def _apply_diversity_ranking(self, results: List[SearchResult]) -> List[SearchResult]:
        """Apply diversity ranking to ensure variety in sources"""
        
        diverse_results = []
        domain_counts = {}
        max_per_domain = 3
        
        for result in results:
            domain = result.source_domain
            domain_count = domain_counts.get(domain, 0)
            
            if domain_count < max_per_domain:
                diverse_results.append(result)
                domain_counts[domain] = domain_count + 1
            elif len(diverse_results) < 10:  # Allow more from same domain if we need results
                diverse_results.append(result)
        
        return diverse_results

    def _generate_suggestions(self, intent: QueryIntent, results: List[SearchResult]) -> List[str]:
        """Generate search suggestions based on intent and results"""
        
        suggestions = []
        
        # Location-based suggestions
        if intent.location:
            base_query = f"{intent.primary_category.value}"
            if intent.industry:
                base_query = f"{intent.industry.value.replace('_', ' ')} {base_query}"
            
            suggestions.extend([
                f"{base_query} near {intent.location}",
                f"Top {base_query} in {intent.location}",
                f"Remote {base_query}"
            ])
        
        # Industry-based suggestions
        if intent.industry:
            suggestions.extend([
                f"Latest {intent.industry.value.replace('_', ' ')} news",
                f"{intent.industry.value.replace('_', ' ')} market trends",
                f"Leading {intent.industry.value.replace('_', ' ')} companies"
            ])
        
        # Entity-based suggestions from results
        all_entities = {}
        for result in results[:5]:  # Top 5 results
            for entity_type, entities in result.entities.items():
                if entity_type not in all_entities:
                    all_entities[entity_type] = []
                all_entities[entity_type].extend(entities)
        
        # Add entity-based suggestions
        if 'companies' in all_entities:
            top_companies = list(set(all_entities['companies']))[:3]
            for company in top_companies:
                suggestions.append(f"{company} competitors")
        
        if 'technologies' in all_entities:
            top_techs = list(set(all_entities['technologies']))[:2]
            for tech in top_techs:
                suggestions.append(f"Companies using {tech}")
        
        return suggestions[:6]  # Limit to 6 suggestions

    def get_search_statistics(self) -> Dict[str, Any]:
        """Get search engine statistics"""
        
        # This could be enhanced with actual usage tracking
        return {
            'total_queries': 0,
            'avg_processing_time': 0.0,
            'cache_hit_rate': 0.0,
            'top_categories': [],
            'top_sources': []
        }

    def warm_cache(self, common_queries: List[str]):
        """Pre-warm cache with common queries"""
        
        async def warm_single_query(query: str):
            try:
                await self.search(query)
                self.logger.info(f"✅ Warmed cache for: {query}")
            except Exception as e:
                self.logger.error(f"❌ Failed to warm cache for '{query}': {e}")
        
        async def warm_all():
            tasks = [warm_single_query(query) for query in common_queries]
            await asyncio.gather(*tasks, return_exceptions=True)
        
        asyncio.run(warm_all())

# CLI interface for testing
async def main():
    """Test the intelligent search engine"""
    
    engine = IntelligentSearchEngine()
    
    test_queries = [
        "AI startups in San Francisco with less than 50 employees",
        "Software engineering jobs at fintech companies",
        "Latest news about cryptocurrency funding",
        "YC companies using React and Python"
    ]
    
    for query in test_queries:
        print(f"\n{'='*60}")
        print(f"🔍 Query: {query}")
        print('='*60)
        
        try:
            response = await engine.search(query, limit=5)
            
            print(f"\n📊 Search Summary:")
            print(f"   Category: {response.intent.primary_category.value}")
            print(f"   Sources: {', '.join(response.sources_used)}")
            print(f"   Processing time: {response.processing_time:.2f}s")
            print(f"   Total crawled: {response.total_crawled}")
            print(f"   Results returned: {len(response.results)}")
            
            print(f"\n🏆 Top Results:")
            for i, result in enumerate(response.results, 1):
                print(f"\n{i}. {result.title}")
                print(f"   🔗 {result.url}")
                print(f"   📊 Score: {result.score:.1f} | Source: {result.source_domain}")
                print(f"   📝 {result.snippet}")
                if result.entities:
                    entities_str = ", ".join([f"{k}: {len(v)}" for k, v in result.entities.items()])
                    print(f"   🏷️  Entities: {entities_str}")
            
            if response.suggestions:
                print(f"\n💡 Suggestions:")
                for suggestion in response.suggestions:
                    print(f"   - {suggestion}")
        
        except Exception as e:
            print(f"❌ Search failed: {e}")
        
        print()

if __name__ == "__main__":
    asyncio.run(main())