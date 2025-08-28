from typing import List, Dict, Any, Optional
from dataclasses import dataclass
from search.query_intelligence import QueryIntent, QueryCategory, IndustryType, SourceRecommendation
import re

@dataclass
class CrawlTarget:
    base_url: str
    search_patterns: List[str]  # URL patterns to search within this source
    selectors: Dict[str, str]   # CSS selectors for extracting content
    rate_limit: float           # Delay between requests
    max_pages: int              # Maximum pages to crawl from this source
    priority: int               # 1-10, higher is better
    requires_js: bool = False   # Whether this site requires JavaScript rendering

class SourceIntelligence:
    def __init__(self):
        self.source_database = self._build_source_database()
        
    def _build_source_database(self) -> Dict[str, Dict[str, List[CrawlTarget]]]:
        """Build comprehensive database of sources organized by category and industry"""
        
        return {
            # STARTUP SOURCES
            QueryCategory.STARTUPS.value: {
                IndustryType.AI_ML.value: [
                    CrawlTarget(
                        base_url="https://www.crunchbase.com",
                        search_patterns=[
                            "/discover/organization.companies/f/categories/artificial-intelligence",
                            "/discover/organization.companies/f/categories/machine-learning"
                        ],
                        selectors={
                            "title": ".profile-header h1",
                            "description": ".description-content",
                            "location": ".location-section",
                            "funding": ".funding-rounds-section"
                        },
                        rate_limit=2.0,
                        max_pages=20,
                        priority=9
                    ),
                    CrawlTarget(
                        base_url="https://www.ycombinator.com",
                        search_patterns=[
                            "/companies?batch=all&industry=ai",
                            "/topcompanies"
                        ],
                        selectors={
                            "title": ".company-name",
                            "description": ".company-description",
                            "batch": ".batch-name"
                        },
                        rate_limit=1.5,
                        max_pages=15,
                        priority=8
                    ),
                    CrawlTarget(
                        base_url="https://angel.co",
                        search_patterns=[
                            "/companies?keywords=artificial%20intelligence",
                            "/companies?keywords=machine%20learning"
                        ],
                        selectors={
                            "title": ".startup-link",
                            "description": ".pitch",
                            "location": ".location"
                        },
                        rate_limit=2.0,
                        max_pages=25,
                        priority=8
                    ),
                    CrawlTarget(
                        base_url="https://www.producthunt.com",
                        search_patterns=[
                            "/topics/artificial-intelligence",
                            "/topics/developer-tools"
                        ],
                        selectors={
                            "title": "[data-test=product-name]",
                            "description": "[data-test=product-description]"
                        },
                        rate_limit=1.0,
                        max_pages=10,
                        priority=6
                    )
                ],
                IndustryType.FINTECH.value: [
                    CrawlTarget(
                        base_url="https://www.crunchbase.com",
                        search_patterns=[
                            "/discover/organization.companies/f/categories/financial-services",
                            "/discover/organization.companies/f/categories/fintech"
                        ],
                        selectors={
                            "title": ".profile-header h1",
                            "description": ".description-content"
                        },
                        rate_limit=2.0,
                        max_pages=20,
                        priority=9
                    ),
                    CrawlTarget(
                        base_url="https://fintechweekly.com",
                        search_patterns=[
                            "/directory",
                            "/startups"
                        ],
                        selectors={
                            "title": ".company-title",
                            "description": ".company-desc"
                        },
                        rate_limit=1.5,
                        max_pages=15,
                        priority=7
                    )
                ],
                "general": [
                    CrawlTarget(
                        base_url="https://news.ycombinator.com",
                        search_patterns=["/"],
                        selectors={
                            "title": ".titleline a",
                            "score": ".score",
                            "comments": ".subtext a:last-child"
                        },
                        rate_limit=1.0,
                        max_pages=5,
                        priority=7
                    ),
                    CrawlTarget(
                        base_url="https://techcrunch.com",
                        search_patterns=[
                            "/category/startups/",
                            "/tag/funding/"
                        ],
                        selectors={
                            "title": "h1",
                            "content": ".entry-content",
                            "author": ".author"
                        },
                        rate_limit=1.5,
                        max_pages=10,
                        priority=8
                    )
                ]
            },
            
            # JOBS SOURCES  
            QueryCategory.JOBS.value: {
                "general": [
                    CrawlTarget(
                        base_url="https://www.linkedin.com",
                        search_patterns=[
                            "/jobs/search/?keywords=software%20engineer",
                            "/jobs/search/?keywords=startup"
                        ],
                        selectors={
                            "title": ".job-title",
                            "company": ".company-name",
                            "location": ".job-location"
                        },
                        rate_limit=3.0,
                        max_pages=15,
                        priority=9,
                        requires_js=True
                    ),
                    CrawlTarget(
                        base_url="https://jobs.ycombinator.com",
                        search_patterns=["/"],
                        selectors={
                            "title": ".job-title",
                            "company": ".company",
                            "location": ".location"
                        },
                        rate_limit=1.0,
                        max_pages=20,
                        priority=8
                    ),
                    CrawlTarget(
                        base_url="https://angel.co",
                        search_patterns=["/jobs"],
                        selectors={
                            "title": ".job-title",
                            "company": ".startup-link",
                            "salary": ".salary"
                        },
                        rate_limit=2.0,
                        max_pages=25,
                        priority=7
                    )
                ]
            },
            
            # NEWS SOURCES
            QueryCategory.NEWS.value: {
                "general": [
                    CrawlTarget(
                        base_url="https://techcrunch.com",
                        search_patterns=[
                            "/",
                            "/category/startups/",
                            "/category/venture/"
                        ],
                        selectors={
                            "title": "h1",
                            "content": ".entry-content",
                            "date": ".wp-block-post-date"
                        },
                        rate_limit=1.5,
                        max_pages=15,
                        priority=9
                    ),
                    CrawlTarget(
                        base_url="https://www.theverge.com",
                        search_patterns=[
                            "/tech",
                            "/business"
                        ],
                        selectors={
                            "title": "h1",
                            "content": ".duet--article--article-body"
                        },
                        rate_limit=2.0,
                        max_pages=10,
                        priority=8
                    )
                ]
            },
            
            # GENERAL COMPANY SOURCES
            QueryCategory.COMPANIES.value: {
                "general": [
                    CrawlTarget(
                        base_url="https://www.crunchbase.com",
                        search_patterns=["/discover/organization.companies"],
                        selectors={
                            "title": ".profile-header h1",
                            "description": ".description-content",
                            "employees": ".employees-section"
                        },
                        rate_limit=2.0,
                        max_pages=20,
                        priority=9
                    )
                ]
            }
        }
    
    def select_sources(self, intent: QueryIntent, max_sources: int = 5) -> List[SourceRecommendation]:
        """Select the best sources for a given query intent"""
        
        recommendations = []
        
        # Get category-specific sources
        category_sources = self.source_database.get(intent.primary_category.value, {})
        
        # Get industry-specific sources if available
        if intent.industry:
            industry_sources = category_sources.get(intent.industry.value, [])
            for source in industry_sources:
                rec = self._convert_to_recommendation(source, intent)
                recommendations.append(rec)
        
        # Add general sources for the category
        general_sources = category_sources.get("general", [])
        for source in general_sources:
            rec = self._convert_to_recommendation(source, intent)
            recommendations.append(rec)
        
        # Apply location-based filtering and priority boosting
        recommendations = self._apply_location_filtering(recommendations, intent)
        
        # Apply technology-based priority boosting
        recommendations = self._apply_tech_boosting(recommendations, intent)
        
        # Sort by priority and return top results
        recommendations.sort(key=lambda x: x.priority, reverse=True)
        
        return recommendations[:max_sources]
    
    def _convert_to_recommendation(self, source: CrawlTarget, intent: QueryIntent) -> SourceRecommendation:
        """Convert a CrawlTarget to a SourceRecommendation"""
        
        # Build specific URL patterns based on intent
        url_patterns = []
        for pattern in source.search_patterns:
            # Customize pattern based on query intent
            customized_pattern = self._customize_url_pattern(source.base_url + pattern, intent)
            url_patterns.append(customized_pattern)
        
        # Generate reason
        reason = f"Relevant for {intent.primary_category.value}"
        if intent.industry:
            reason += f" in {intent.industry.value}"
        if intent.location:
            reason += f" located in {intent.location}"
        
        return SourceRecommendation(
            source_name=self._extract_domain(source.base_url),
            url_patterns=url_patterns,
            priority=source.priority,
            crawl_depth=2 if source.priority > 7 else 1,
            reason=reason,
            expected_result_count=source.max_pages * 2
        )
    
    def _customize_url_pattern(self, base_pattern: str, intent: QueryIntent) -> str:
        """Customize URL patterns based on query intent"""
        
        # Add location parameters if available
        if intent.location and "crunchbase.com" in base_pattern:
            location_param = intent.location.lower().replace(" ", "-")
            if "?" in base_pattern:
                base_pattern += f"&locations={location_param}"
            else:
                base_pattern += f"?locations={location_param}"
        
        # Add technology keywords for search
        if intent.technologies:
            tech_keywords = "+".join(intent.technologies[:3])  # Top 3 techs
            if "angel.co" in base_pattern and "keywords=" not in base_pattern:
                if "?" in base_pattern:
                    base_pattern += f"&keywords={tech_keywords}"
                else:
                    base_pattern += f"?keywords={tech_keywords}"
        
        return base_pattern
    
    def _apply_location_filtering(self, recommendations: List[SourceRecommendation], intent: QueryIntent) -> List[SourceRecommendation]:
        """Apply location-based filtering and priority adjustments"""
        
        if not intent.location:
            return recommendations
        
        for rec in recommendations:
            # Boost priority for location-aware sources
            if any("location" in url for url in rec.url_patterns):
                rec.priority += 1
            
            # Boost specific sources for certain locations
            if intent.location.lower() in ["san francisco", "sf", "bay area"]:
                if "ycombinator" in rec.source_name or "angel.co" in rec.source_name:
                    rec.priority += 2
        
        return recommendations
    
    def _apply_tech_boosting(self, recommendations: List[SourceRecommendation], intent: QueryIntent) -> List[SourceRecommendation]:
        """Apply technology-based priority boosting"""
        
        if not intent.technologies:
            return recommendations
        
        for rec in recommendations:
            # Boost GitHub/tech-focused sources for technology queries
            if any(tech in intent.technologies for tech in ["react", "python", "javascript"]):
                if "producthunt" in rec.source_name:
                    rec.priority += 1
        
        return recommendations
    
    def _extract_domain(self, url: str) -> str:
        """Extract domain name from URL"""
        domain = re.sub(r'https?://', '', url)
        domain = re.sub(r'/.*', '', domain)
        return domain.replace('www.', '')

# Test the source intelligence system
def test_source_intelligence():
    """Test the source intelligence system"""
    
    from search.query_intelligence import QueryIntelligence
    
    qi = QueryIntelligence()
    si = SourceIntelligence()
    
    test_queries = [
        "AI startups in San Francisco with <50 employees using React",
        "Fintech companies in New York that raised Series A funding",
        "Software engineering jobs at startups in Seattle",
        "Recent news about crypto companies"
    ]
    
    for query in test_queries:
        print(f"\n🔍 Query: {query}")
        intent = qi.analyze_query(query)
        sources = si.select_sources(intent, max_sources=3)
        
        print(f"  📊 Selected {len(sources)} sources:")
        for i, source in enumerate(sources, 1):
            print(f"    {i}. {source.source_name} (priority: {source.priority})")
            print(f"       📍 URLs: {source.url_patterns[0]}")
            print(f"       💡 Reason: {source.reason}")

if __name__ == "__main__":
    test_source_intelligence()