from typing import Dict, List, Optional, Set, Any
from dataclasses import dataclass
from enum import Enum
import re
from langchain_anthropic import ChatAnthropic
from langchain.schema import HumanMessage, SystemMessage
import json
from app.config import config

class QueryCategory(Enum):
    STARTUPS = "startups"
    COMPANIES = "companies" 
    JOBS = "jobs"
    TECHNOLOGY = "technology"
    FUNDING = "funding"
    PEOPLE = "people"
    PRODUCTS = "products"
    NEWS = "news"
    RESEARCH = "research"
    GENERAL = "general"

class IndustryType(Enum):
    AI_ML = "ai_ml"
    FINTECH = "fintech"
    HEALTHCARE = "healthcare"
    ECOMMERCE = "ecommerce"
    SAAS = "saas"
    CRYPTO = "crypto"
    BIOTECH = "biotech"
    CLEANTECH = "cleantech"
    EDTECH = "edtech"
    GAMING = "gaming"
    GENERAL_TECH = "general_tech"

@dataclass
class QueryIntent:
    primary_category: QueryCategory
    secondary_categories: List[QueryCategory]
    industry: Optional[IndustryType]
    location: Optional[str]
    company_stage: Optional[str]  # seed, series_a, series_b, etc.
    company_size: Optional[str]   # <10, 10-50, 50-200, etc.
    technologies: List[str]
    time_frame: Optional[str]     # last_year, recent, etc.
    funding_info: Dict[str, Any]
    extracted_entities: Dict[str, List[str]]
    confidence_score: float

@dataclass 
class SourceRecommendation:
    source_name: str
    url_patterns: List[str]
    priority: int  # 1-10, higher is more important
    crawl_depth: int
    reason: str
    expected_result_count: int

class QueryIntelligence:
    def __init__(self):
        self.llm = ChatAnthropic(
            model=config.LLM_MODEL,
            temperature=0.1,
            anthropic_api_key=config.ANTHROPIC_API_KEY
        )
        
        # Knowledge base of patterns and mappings
        self.location_patterns = {
            r'\b(?:in|at|from)\s+(San Francisco|SF|Bay Area)\b': 'San Francisco',
            r'\b(?:in|at|from)\s+(New York|NYC|Manhattan)\b': 'New York',
            r'\b(?:in|at|from)\s+(Los Angeles|LA)\b': 'Los Angeles',
            r'\b(?:in|at|from)\s+(Seattle|WA)\b': 'Seattle',
            r'\b(?:in|at|from)\s+(Austin|Texas|TX)\b': 'Austin',
            r'\b(?:in|at|from)\s+(Boston|Cambridge)\b': 'Boston',
            r'\b(?:in|at|from)\s+(London|UK)\b': 'London',
            r'\b(?:in|at|from)\s+(Berlin|Germany)\b': 'Berlin',
        }
        
        self.stage_patterns = {
            r'\bpre-?seed\b': 'pre_seed',
            r'\bseed(?:\s+stage|\s+round)?\b': 'seed',
            r'\bseries\s*[aA]\b': 'series_a',
            r'\bseries\s*[bB]\b': 'series_b', 
            r'\bseries\s*[cC]\b': 'series_c',
            r'\b(?:growth|late)\s+stage\b': 'growth',
            r'\bIPO\b': 'public',
        }
        
        self.size_patterns = {
            r'<\s*(\d+)\s+employees?': 'under_{size}',
            r'(\d+)\s*-\s*(\d+)\s+employees?': '{min}-{max}',
            r'(\d+)\+\s+employees?': 'over_{size}',
            r'\bsmall\s+(?:team|company)\b': 'under_20',
            r'\bmedium\s+(?:team|company)\b': '20-100',
            r'\blarge\s+(?:team|company)\b': 'over_100',
        }
        
        self.technology_keywords = {
            'react', 'vue', 'angular', 'javascript', 'python', 'java', 'go', 'rust',
            'node.js', 'typescript', 'docker', 'kubernetes', 'aws', 'gcp', 'azure',
            'machine learning', 'ai', 'blockchain', 'web3', 'saas', 'api', 'mobile'
        }
        
        self.industry_keywords = {
            IndustryType.AI_ML: {'ai', 'artificial intelligence', 'machine learning', 'ml', 'deep learning', 'nlp', 'computer vision'},
            IndustryType.FINTECH: {'fintech', 'finance', 'banking', 'payments', 'cryptocurrency', 'trading', 'lending'},
            IndustryType.HEALTHCARE: {'healthcare', 'healthtech', 'medical', 'biotech', 'pharma', 'telemedicine'},
            IndustryType.ECOMMERCE: {'ecommerce', 'e-commerce', 'retail', 'marketplace', 'shopping'},
            IndustryType.SAAS: {'saas', 'software as a service', 'b2b software', 'enterprise software'},
            IndustryType.CRYPTO: {'crypto', 'cryptocurrency', 'blockchain', 'web3', 'defi', 'nft'},
        }

    def analyze_query(self, query: str) -> QueryIntent:
        """Analyze user query to understand intent and extract structured information"""
        
        # Use LLM for sophisticated analysis
        structured_analysis = self._llm_analyze_query(query)
        
        # Extract basic patterns
        basic_analysis = self._extract_basic_patterns(query)
        
        # Combine LLM and pattern-based analysis
        intent = self._combine_analysis(query, structured_analysis, basic_analysis)
        
        return intent
    
    def _llm_analyze_query(self, query: str) -> Dict[str, Any]:
        """Use LLM to understand complex query intent"""
        
        system_prompt = """You are a query analysis expert. Analyze the user's search query and extract structured information.

Return a JSON object with these fields:
- primary_intent: main goal (find_companies, find_jobs, find_people, find_news, etc.)
- industry: specific industry if mentioned (ai, fintech, healthcare, etc.)
- location: geographic location if mentioned
- company_stage: funding stage (seed, series_a, etc.)
- company_size: team size requirements
- technologies: list of technologies mentioned
- time_constraints: temporal requirements (recent, last_year, etc.)
- specific_criteria: other specific requirements
- confidence: confidence score 0-1

Be precise and only extract information that is clearly stated or strongly implied."""

        messages = [
            SystemMessage(content=system_prompt),
            HumanMessage(content=f"Query: '{query}'")
        ]
        
        try:
            response = self.llm.invoke(messages)
            content = response.content.strip()
            
            # Clean up common JSON formatting issues
            if content.startswith('```json'):
                content = content[7:]
            if content.endswith('```'):
                content = content[:-3]
            content = content.strip()
            
            # Try to extract JSON from the response if it's embedded in text
            json_match = re.search(r'\{.*\}', content, re.DOTALL)
            if json_match:
                content = json_match.group()
            
            return json.loads(content)
        except json.JSONDecodeError as e:
            print(f"LLM analysis failed: JSON parsing error: {e}")
            print(f"Raw response: {response.content[:200]}...")
            return {}
        except Exception as e:
            print(f"LLM analysis failed: {e}")
            return {}
    
    def _extract_basic_patterns(self, query: str) -> Dict[str, Any]:
        """Extract information using regex patterns"""
        
        analysis = {
            'location': None,
            'stage': None,
            'size': None,
            'technologies': [],
            'time_frame': None
        }
        
        # Extract location
        for pattern, location in self.location_patterns.items():
            if re.search(pattern, query, re.IGNORECASE):
                analysis['location'] = location
                break
        
        # Extract funding stage
        for pattern, stage in self.stage_patterns.items():
            if re.search(pattern, query, re.IGNORECASE):
                analysis['stage'] = stage
                break
        
        # Extract company size
        for pattern, size_template in self.size_patterns.items():
            match = re.search(pattern, query, re.IGNORECASE)
            if match:
                if '{size}' in size_template:
                    analysis['size'] = size_template.format(size=match.group(1))
                elif '{min}' in size_template and '{max}' in size_template:
                    analysis['size'] = size_template.format(min=match.group(1), max=match.group(2))
                else:
                    analysis['size'] = size_template
                break
        
        # Extract technologies
        query_lower = query.lower()
        for tech in self.technology_keywords:
            if tech.lower() in query_lower:
                analysis['technologies'].append(tech)
        
        # Extract time frame
        if re.search(r'\b(?:recent|recently|last\s+(?:year|month)|this\s+year)\b', query, re.IGNORECASE):
            analysis['time_frame'] = 'recent'
        
        return analysis
    
    def _combine_analysis(self, query: str, llm_analysis: Dict, basic_analysis: Dict) -> QueryIntent:
        """Combine LLM and pattern-based analysis into structured intent"""
        
        # Determine primary category
        primary_category = self._determine_primary_category(query, llm_analysis)
        
        # Determine industry
        industry = self._determine_industry(query, llm_analysis)
        
        # Extract location (prefer LLM, fallback to patterns)
        location = llm_analysis.get('location') or basic_analysis.get('location')
        
        # Extract other fields
        llm_tech = llm_analysis.get('technologies') or []
        basic_tech = basic_analysis.get('technologies') or []
        technologies = list(set(llm_tech + basic_tech))
        
        # Calculate confidence
        confidence = self._calculate_confidence(llm_analysis, basic_analysis)
        
        return QueryIntent(
            primary_category=primary_category,
            secondary_categories=[],
            industry=industry,
            location=location,
            company_stage=llm_analysis.get('company_stage') or basic_analysis.get('stage'),
            company_size=llm_analysis.get('company_size') or basic_analysis.get('size'),
            technologies=technologies,
            time_frame=llm_analysis.get('time_constraints') or basic_analysis.get('time_frame'),
            funding_info={},
            extracted_entities=llm_analysis.get('specific_criteria', {}),
            confidence_score=confidence
        )
    
    def _determine_primary_category(self, query: str, llm_analysis: Dict) -> QueryCategory:
        """Determine the primary search category"""
        
        query_lower = query.lower()
        
        # Check LLM analysis first
        primary_intent = llm_analysis.get('primary_intent', '').lower()
        
        if 'startup' in query_lower or 'startup' in primary_intent:
            return QueryCategory.STARTUPS
        elif 'job' in query_lower or 'hiring' in query_lower or 'job' in primary_intent:
            return QueryCategory.JOBS
        elif 'company' in query_lower or 'companies' in query_lower:
            return QueryCategory.COMPANIES
        elif 'funding' in query_lower or 'funding' in primary_intent:
            return QueryCategory.FUNDING
        elif 'news' in query_lower or 'news' in primary_intent:
            return QueryCategory.NEWS
        elif any(tech in query_lower for tech in self.technology_keywords):
            return QueryCategory.TECHNOLOGY
        else:
            return QueryCategory.GENERAL
    
    def _determine_industry(self, query: str, llm_analysis: Dict) -> Optional[IndustryType]:
        """Determine the industry from query"""
        
        query_lower = query.lower()
        
        # Retail/restaurant markers should not be classified as tech industries
        retail_markers = {
            'restaurant', 'restaurants', 'toy', 'toys', 'store', 'stores', 'bar', 'cafe', 'coffee',
            'eatery', 'diner', 'food', 'opening', 'grand opening', 'coming soon'
        }
        if any(marker in query_lower for marker in retail_markers):
            return None

        # Consider LLM-proposed industry only if confidence is high
        llm_confidence = 0.0
        try:
            llm_confidence = float(llm_analysis.get('confidence', 0) or 0)
        except Exception:
            llm_confidence = 0.0
        llm_industry = (llm_analysis.get('industry') or '').lower()

        for industry, keywords in self.industry_keywords.items():
            # Accept if keyword explicitly appears in the user's query
            if any(keyword in query_lower for keyword in keywords):
                return industry
            # Or accept LLM-proposed match only when confidence is high
            if llm_confidence >= 0.7 and any(keyword in llm_industry for keyword in keywords):
                return industry
        
        return None
    
    def _calculate_confidence(self, llm_analysis: Dict, basic_analysis: Dict) -> float:
        """Calculate confidence score for the analysis"""
        
        base_confidence = 0.5
        
        # Boost confidence if LLM analysis succeeded
        if llm_analysis.get('confidence'):
            base_confidence += 0.3 * llm_analysis['confidence']
        
        # Boost confidence for pattern matches
        pattern_matches = sum(1 for v in basic_analysis.values() if v)
        base_confidence += min(0.2, pattern_matches * 0.05)
        
        return min(1.0, base_confidence)

# Test the system
def test_query_intelligence():
    """Test the query intelligence system"""
    
    qi = QueryIntelligence()
    
    test_queries = [
        "AI startups in San Francisco with <50 employees using React",
        "Fintech companies in New York that raised Series A funding",
        "Healthcare startups using machine learning in Boston",
        "Find recent news about crypto companies",
        "Software engineering jobs at tech companies in Seattle"
    ]
    
    for query in test_queries:
        print(f"\n🔍 Query: {query}")
        intent = qi.analyze_query(query)
        print(f"  📊 Category: {intent.primary_category.value}")
        print(f"  🏢 Industry: {intent.industry.value if intent.industry else 'None'}")
        print(f"  📍 Location: {intent.location}")
        print(f"  👥 Size: {intent.company_size}")
        print(f"  💻 Tech: {intent.technologies}")
        print(f"  ✅ Confidence: {intent.confidence_score:.2f}")

if __name__ == "__main__":
    test_query_intelligence()