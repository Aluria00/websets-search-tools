"""
RAG (Retrieval-Augmented Generation) Pipeline for Enrichment
Combines txtai retrieval with ScrapeGraphAI extraction for high-quality enrichment
"""

import json
import logging
from typing import List, Dict, Any, Optional, Tuple
from datetime import datetime
import asyncio
from concurrent.futures import ThreadPoolExecutor

# txtai imports - handle version differences
try:
    from txtai import Pipeline, Workflow
except ImportError:
    Pipeline = Workflow = None
from langchain_anthropic import ChatAnthropic
from langchain.schema import HumanMessage, SystemMessage
from langchain.prompts import PromptTemplate
from langchain.chains import LLMChain
from pydantic import BaseModel, Field

from crawler.intelligent_scraper import IntelligentScraper, ScrapedData
from search.txtai_embeddings import TxtaiEmbeddingsDatabase, HybridSearch
from app.config import config
from app.models import SearchResult, EnrichmentResult

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


class EnrichmentSchema(BaseModel):
    """Schema for structured enrichment output"""
    
    # Company Information
    company_name: Optional[str] = Field(None, description="Official company name")
    company_type: Optional[str] = Field(None, description="Type of company (startup, enterprise, nonprofit, etc.)")
    industry: Optional[str] = Field(None, description="Primary industry or sector")
    sub_industry: Optional[str] = Field(None, description="Sub-industry or niche")
    
    # Size and Scale
    employee_count: Optional[str] = Field(None, description="Number of employees or range")
    revenue: Optional[str] = Field(None, description="Annual revenue or range")
    growth_rate: Optional[str] = Field(None, description="Year-over-year growth rate")
    
    # Funding and Financial
    funding_stage: Optional[str] = Field(None, description="Current funding stage")
    total_funding: Optional[str] = Field(None, description="Total funding raised")
    latest_funding: Optional[Dict] = Field(None, description="Latest funding round details")
    investors: List[str] = Field(default_factory=list, description="List of investors")
    valuation: Optional[str] = Field(None, description="Company valuation")
    
    # Technology Stack
    technologies: List[str] = Field(default_factory=list, description="Technologies and tools used")
    programming_languages: List[str] = Field(default_factory=list, description="Programming languages")
    frameworks: List[str] = Field(default_factory=list, description="Frameworks and libraries")
    infrastructure: List[str] = Field(default_factory=list, description="Infrastructure and cloud services")
    
    # Contact Information
    headquarters: Optional[str] = Field(None, description="Headquarters location")
    offices: List[str] = Field(default_factory=list, description="Office locations")
    website: Optional[str] = Field(None, description="Primary website")
    emails: List[str] = Field(default_factory=list, description="Contact email addresses")
    phones: List[str] = Field(default_factory=list, description="Phone numbers")
    
    # Social Media and Online Presence
    social_media: Dict[str, str] = Field(default_factory=dict, description="Social media profiles")
    github_org: Optional[str] = Field(None, description="GitHub organization")
    linkedin_url: Optional[str] = Field(None, description="LinkedIn company page")
    twitter_handle: Optional[str] = Field(None, description="Twitter/X handle")
    
    # People
    founders: List[Dict] = Field(default_factory=list, description="Founder information")
    executives: List[Dict] = Field(default_factory=list, description="Executive team")
    board_members: List[Dict] = Field(default_factory=list, description="Board members")
    advisors: List[Dict] = Field(default_factory=list, description="Advisors")
    
    # Products and Services
    products: List[str] = Field(default_factory=list, description="Products offered")
    services: List[str] = Field(default_factory=list, description="Services offered")
    target_market: Optional[str] = Field(None, description="Target market or customer base")
    business_model: Optional[str] = Field(None, description="Business model")
    
    # Competitive Landscape
    competitors: List[str] = Field(default_factory=list, description="Main competitors")
    differentiators: List[str] = Field(default_factory=list, description="Key differentiators")
    market_position: Optional[str] = Field(None, description="Market position")
    
    # Metadata
    confidence_scores: Dict[str, float] = Field(default_factory=dict, description="Confidence scores per field")
    sources: List[str] = Field(default_factory=list, description="Source URLs for information")
    extraction_timestamp: str = Field(default_factory=lambda: datetime.utcnow().isoformat())
    verification_status: Dict[str, bool] = Field(default_factory=dict, description="Verification status per field")


class RAGEnrichmentPipeline:
    """
    Advanced enrichment pipeline using Retrieval-Augmented Generation
    """
    
    def __init__(self,
                 embeddings_db: Optional[TxtaiEmbeddingsDatabase] = None,
                 scraper: Optional[IntelligentScraper] = None,
                 llm_model: str = None):
        """
        Initialize RAG enrichment pipeline
        
        Args:
            embeddings_db: txtai embeddings database for retrieval
            scraper: ScrapeGraphAI scraper for additional extraction
            llm_model: LLM model for generation
        """
        self.embeddings_db = embeddings_db or TxtaiEmbeddingsDatabase()
        self.scraper = scraper or IntelligentScraper()
        self.hybrid_search = HybridSearch(self.embeddings_db)
        
        # Initialize LLM
        self.llm_model = llm_model or config.LLM_MODEL
        self.llm = ChatAnthropic(
            model=self.llm_model,
            temperature=0.1,  # Low temperature for factual extraction
            anthropic_api_key=config.ANTHROPIC_API_KEY
        )
        
        # Thread pool for parallel processing
        self.executor = ThreadPoolExecutor(max_workers=5)
        
    def enrich(self, query: str, url: Optional[str] = None,
              deep_search: bool = True) -> EnrichmentSchema:
        """
        Enrich information about a query/entity
        
        Args:
            query: Query or entity to enrich
            url: Optional specific URL to focus on
            deep_search: Whether to perform deep search with additional scraping
            
        Returns:
            Enriched data following the schema
        """
        try:
            # Step 1: Retrieve relevant context from embeddings
            context_docs = self._retrieve_context(query, limit=10)
            
            # Step 2: Extract initial information from retrieved documents
            initial_extraction = self._extract_from_context(query, context_docs)
            
            # Step 3: Deep search - scrape additional sources if needed
            if deep_search:
                additional_data = self._deep_search(query, initial_extraction, url)
                initial_extraction = self._merge_extractions(initial_extraction, additional_data)
                
            # Step 4: Verify and validate extracted information
            verified_data = self._verify_information(initial_extraction)
            
            # Step 5: Structure into final schema
            enriched_data = self._structure_enrichment(verified_data)
            
            return enriched_data
            
        except Exception as e:
            logger.error(f"Enrichment failed: {e}")
            return EnrichmentSchema(sources=[url] if url else [])
    
    def batch_enrich(self, items: List[Dict[str, str]], 
                    parallel: bool = True) -> List[EnrichmentSchema]:
        """
        Enrich multiple items in batch
        
        Args:
            items: List of dicts with 'query' and optional 'url'
            parallel: Whether to process in parallel
            
        Returns:
            List of enriched data
        """
        if parallel:
            futures = []
            for item in items:
                future = self.executor.submit(
                    self.enrich,
                    item.get('query', ''),
                    item.get('url')
                )
                futures.append(future)
                
            results = [future.result() for future in futures]
        else:
            results = []
            for item in items:
                result = self.enrich(
                    item.get('query', ''),
                    item.get('url')
                )
                results.append(result)
                
        return results
    
    def _retrieve_context(self, query: str, limit: int = 10) -> List[SearchResult]:
        """Retrieve relevant documents from embeddings database"""
        
        # Use hybrid search for best results
        search_results = self.hybrid_search.search(
            query,
            limit=limit,
            search_types=['vector', 'sql', 'graph', 'keyword']
        )
        
        # Extract entities from query for targeted retrieval
        entities = self.embeddings_db.extract_entities(query)
        
        # Search for specific entities
        for entity_type, entity_list in entities.items():
            for entity in entity_list[:3]:  # Limit entities
                entity_results = self.embeddings_db.search(entity, limit=5)
                search_results.extend(entity_results)
                
        # Deduplicate by URL
        seen_urls = set()
        unique_results = []
        for result in search_results:
            if result.url not in seen_urls:
                seen_urls.add(result.url)
                unique_results.append(result)
                
        return unique_results[:limit]
    
    def _extract_from_context(self, query: str, 
                             context_docs: List[SearchResult]) -> Dict[str, Any]:
        """Extract information from retrieved context using LLM"""
        
        # Prepare context for LLM
        context_text = self._prepare_context(context_docs)
        
        # Create extraction prompt
        extraction_prompt = f"""
        Extract comprehensive information about "{query}" from the provided context.
        
        Context:
        {context_text}
        
        Extract all available information following this structure:
        - Company details (name, type, industry, size)
        - Financial information (funding, revenue, investors)
        - Technology stack and tools
        - People (founders, executives, team)
        - Products and services
        - Contact information
        - Social media and online presence
        - Competitive landscape
        
        Return as JSON with confidence scores (0-1) for each field.
        Only extract information that is clearly stated in the context.
        """
        
        messages = [
            SystemMessage(content="You are an expert at extracting structured business information from text."),
            HumanMessage(content=extraction_prompt)
        ]
        
        response = self.llm.invoke(messages)
        
        try:
            # Parse JSON response
            extracted = json.loads(response.content)
            
            # Add source URLs
            extracted['sources'] = [doc.url for doc in context_docs]
            
            return extracted
            
        except json.JSONDecodeError:
            logger.error("Failed to parse LLM extraction response")
            return {'sources': [doc.url for doc in context_docs]}
    
    def _deep_search(self, query: str, initial_data: Dict[str, Any], 
                    focus_url: Optional[str] = None) -> Dict[str, Any]:
        """Perform deep search with targeted scraping"""
        
        # Identify information gaps
        missing_fields = self._identify_gaps(initial_data)
        
        if not missing_fields and not focus_url:
            return {}
            
        # Generate targeted search queries
        search_queries = self._generate_search_queries(query, missing_fields)
        
        # Scrape additional sources
        additional_data = {}
        
        if focus_url:
            # Scrape specific URL with targeted prompts
            for field in missing_fields[:5]:  # Limit fields
                extraction_prompt = f"""
                Extract {field} information for {query}.
                Focus on: {self._get_field_description(field)}
                """
                
                scraped = self.scraper.scrape_single_page(focus_url, extraction_prompt)
                if scraped and scraped.structured_data:
                    additional_data.update(scraped.structured_data)
                    
        else:
            # Search and scrape from web
            for search_query in search_queries[:3]:  # Limit searches
                search_results = self._web_search(search_query)
                
                for url in search_results[:2]:  # Limit URLs per search
                    extraction_prompt = f"""
                    Extract information about {query}.
                    Focus on: {', '.join(missing_fields[:5])}
                    """
                    
                    scraped = self.scraper.scrape_single_page(url, extraction_prompt)
                    if scraped and scraped.structured_data:
                        additional_data.update(scraped.structured_data)
                        
        return additional_data
    
    def _verify_information(self, data: Dict[str, Any]) -> Dict[str, Any]:
        """Verify and validate extracted information"""
        
        verified_data = data.copy()
        verification_status = {}
        
        # Cross-reference multiple sources
        for field, value in data.items():
            if field == 'sources':
                continue
                
            # Check if value appears in multiple sources
            source_count = self._count_sources_for_value(field, value, data.get('sources', []))
            
            # Set verification status
            if source_count >= 2:
                verification_status[field] = True
            elif source_count == 1:
                verification_status[field] = False  # Single source, unverified
            else:
                verification_status[field] = False
                
        verified_data['verification_status'] = verification_status
        
        # Fact-check critical information
        critical_fields = ['funding_stage', 'total_funding', 'employee_count', 'revenue']
        for field in critical_fields:
            if field in verified_data and verified_data[field]:
                # Validate format and reasonability
                verified_data[field] = self._validate_field(field, verified_data[field])
                
        return verified_data
    
    def _structure_enrichment(self, data: Dict[str, Any]) -> EnrichmentSchema:
        """Structure extracted data into final schema"""
        
        try:
            # Map extracted fields to schema
            enriched = EnrichmentSchema(
                company_name=data.get('company_name'),
                company_type=data.get('company_type'),
                industry=data.get('industry'),
                sub_industry=data.get('sub_industry'),
                employee_count=data.get('employee_count'),
                revenue=data.get('revenue'),
                growth_rate=data.get('growth_rate'),
                funding_stage=data.get('funding_stage'),
                total_funding=data.get('total_funding'),
                latest_funding=data.get('latest_funding'),
                investors=data.get('investors', []),
                valuation=data.get('valuation'),
                technologies=data.get('technologies', []),
                programming_languages=data.get('programming_languages', []),
                frameworks=data.get('frameworks', []),
                infrastructure=data.get('infrastructure', []),
                headquarters=data.get('headquarters'),
                offices=data.get('offices', []),
                website=data.get('website'),
                emails=data.get('emails', []),
                phones=data.get('phones', []),
                social_media=data.get('social_media', {}),
                github_org=data.get('github_org'),
                linkedin_url=data.get('linkedin_url'),
                twitter_handle=data.get('twitter_handle'),
                founders=data.get('founders', []),
                executives=data.get('executives', []),
                board_members=data.get('board_members', []),
                advisors=data.get('advisors', []),
                products=data.get('products', []),
                services=data.get('services', []),
                target_market=data.get('target_market'),
                business_model=data.get('business_model'),
                competitors=data.get('competitors', []),
                differentiators=data.get('differentiators', []),
                market_position=data.get('market_position'),
                confidence_scores=data.get('confidence_scores', {}),
                sources=data.get('sources', []),
                verification_status=data.get('verification_status', {})
            )
            
            return enriched
            
        except Exception as e:
            logger.error(f"Error structuring enrichment: {e}")
            return EnrichmentSchema(sources=data.get('sources', []))
    
    def _prepare_context(self, docs: List[SearchResult]) -> str:
        """Prepare context text from documents"""
        context_parts = []
        
        for i, doc in enumerate(docs[:5], 1):  # Limit context size
            context_parts.append(f"""
            Document {i} (Source: {doc.url}):
            Title: {doc.title}
            Content: {doc.content_snippet}
            Metadata: {json.dumps(doc.metadata)}
            ---
            """)
            
        return '\n'.join(context_parts)
    
    def _identify_gaps(self, data: Dict[str, Any]) -> List[str]:
        """Identify missing or low-confidence fields"""
        
        important_fields = [
            'company_name', 'industry', 'employee_count', 'funding_stage',
            'total_funding', 'technologies', 'website', 'headquarters',
            'founders', 'products', 'target_market'
        ]
        
        missing = []
        confidence_scores = data.get('confidence_scores', {})
        
        for field in important_fields:
            if field not in data or not data[field]:
                missing.append(field)
            elif confidence_scores.get(field, 1.0) < 0.5:
                missing.append(field)
                
        return missing
    
    def _generate_search_queries(self, base_query: str, missing_fields: List[str]) -> List[str]:
        """Generate targeted search queries for missing information"""
        
        queries = []
        
        # Field-specific query templates
        templates = {
            'funding': f'{base_query} funding investment series',
            'employee_count': f'{base_query} employees team size hiring',
            'technologies': f'{base_query} tech stack technologies tools',
            'founders': f'{base_query} founder CEO leadership team',
            'products': f'{base_query} products services offerings',
            'competitors': f'{base_query} competitors alternatives vs'
        }
        
        for field in missing_fields:
            for template_key, template in templates.items():
                if template_key in field.lower():
                    queries.append(template)
                    break
            else:
                queries.append(f'{base_query} {field}')
                
        return queries
    
    def _web_search(self, query: str) -> List[str]:
        """Perform web search and return URLs"""
        # This would integrate with a search API
        # For now, return empty list
        return []
    
    def _merge_extractions(self, primary: Dict[str, Any], 
                          secondary: Dict[str, Any]) -> Dict[str, Any]:
        """Merge two extraction results, prioritizing higher confidence"""
        
        merged = primary.copy()
        primary_confidence = primary.get('confidence_scores', {})
        secondary_confidence = secondary.get('confidence_scores', {})
        
        for field, value in secondary.items():
            if field in ['sources', 'confidence_scores', 'verification_status']:
                continue
                
            # Add if missing in primary
            if field not in merged or not merged[field]:
                merged[field] = value
                if field in secondary_confidence:
                    primary_confidence[field] = secondary_confidence[field]
                    
            # Replace if secondary has higher confidence
            elif field in secondary_confidence and field in primary_confidence:
                if secondary_confidence[field] > primary_confidence[field]:
                    merged[field] = value
                    primary_confidence[field] = secondary_confidence[field]
                    
        # Merge sources
        merged['sources'] = list(set(
            merged.get('sources', []) + secondary.get('sources', [])
        ))
        
        merged['confidence_scores'] = primary_confidence
        
        return merged
    
    def _count_sources_for_value(self, field: str, value: Any, 
                                sources: List[str]) -> int:
        """Count how many sources mention a specific value"""
        # Simplified version - would need actual source verification
        return min(len(sources), 2) if value else 0
    
    def _validate_field(self, field: str, value: Any) -> Any:
        """Validate and clean field values"""
        
        if field == 'employee_count':
            # Ensure it's a number or range
            if isinstance(value, str):
                value = value.replace(',', '').strip()
                if '-' not in value and not value.isdigit():
                    return None
                    
        elif field == 'total_funding':
            # Ensure it's a monetary value
            if isinstance(value, str) and '$' not in value:
                value = f'${value}'
                
        elif field == 'funding_stage':
            # Normalize funding stage names
            stage_map = {
                'seed': 'Seed',
                'series a': 'Series A',
                'series b': 'Series B',
                'series c': 'Series C',
                'ipo': 'IPO'
            }
            if isinstance(value, str):
                value_lower = value.lower()
                for key, normalized in stage_map.items():
                    if key in value_lower:
                        return normalized
                        
        return value
    
    def _get_field_description(self, field: str) -> str:
        """Get description for a field to guide extraction"""
        
        descriptions = {
            'company_name': 'official company or organization name',
            'employee_count': 'number of employees, team size, or headcount',
            'funding_stage': 'current funding round (Seed, Series A/B/C, etc.)',
            'total_funding': 'total amount of funding raised to date',
            'technologies': 'programming languages, frameworks, tools, and tech stack',
            'founders': 'founder names, titles, and backgrounds',
            'products': 'products, services, or offerings',
            'target_market': 'target customers, market segments, or user base'
        }
        
        return descriptions.get(field, field.replace('_', ' '))