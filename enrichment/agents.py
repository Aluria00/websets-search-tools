from typing import List, Dict, Any, Optional
from langchain_anthropic import ChatAnthropic
from langchain.agents import AgentExecutor, create_react_agent, Tool
from langchain.prompts import PromptTemplate
from langchain.output_parsers import PydanticOutputParser
from langchain.schema import HumanMessage, SystemMessage
from pydantic import BaseModel, Field
from enrichment.tools import EnrichmentTools
from app.config import config
from app.models import SearchResult, EnrichmentResult, WebsetProperty
import logging
import json

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

class EnrichedEntity(BaseModel):
    company_name: Optional[str] = Field(None, description="Company or organization name")
    company_size: Optional[str] = Field(None, description="Number of employees")
    funding_stage: Optional[str] = Field(None, description="Funding stage (Seed, Series A, etc.)")
    total_funding: Optional[str] = Field(None, description="Total funding raised")
    tech_stack: List[str] = Field([], description="Technologies used")
    contact_email: Optional[str] = Field(None, description="Primary contact email")
    phone_number: Optional[str] = Field(None, description="Contact phone number")
    location: Optional[str] = Field(None, description="Company location")
    industry: Optional[str] = Field(None, description="Industry or sector")
    founded_year: Optional[str] = Field(None, description="Year founded")
    website: Optional[str] = Field(None, description="Company website")
    social_media: Dict[str, str] = Field({}, description="Social media profiles")
    key_people: List[str] = Field([], description="Founders, executives, key people")
    description: Optional[str] = Field(None, description="Brief company description")
    reasoning: str = Field(..., description="Explanation of how information was extracted")
    confidence: float = Field(..., description="Confidence score 0-1", ge=0, le=1)
    sources: List[str] = Field([], description="URLs or references for the information")

class EnrichmentAgent:
    def __init__(self, llm_model: str = None):
        self.llm_model = llm_model or config.LLM_MODEL
        self.llm = ChatAnthropic(
            model=self.llm_model,
            temperature=config.LLM_TEMPERATURE,
            anthropic_api_key=config.ANTHROPIC_API_KEY
        )
        self.tools_instance = EnrichmentTools()
        self.parser = PydanticOutputParser(pydantic_object=EnrichedEntity)
        
        self.tools = self._create_tools()
        self.agent = self._create_agent()
    
    def _create_tools(self) -> List[Tool]:
        return [
            Tool(
                name="extract_emails",
                func=lambda text: str(self.tools_instance.extract_emails(text)),
                description="Extract email addresses from text"
            ),
            Tool(
                name="extract_phone_numbers",
                func=lambda text: str(self.tools_instance.extract_phone_numbers(text)),
                description="Extract phone numbers from text"
            ),
            Tool(
                name="extract_social_media",
                func=lambda url_html: str(self.tools_instance.extract_social_media(url_html, "")),
                description="Extract social media links from URL/HTML"
            ),
            Tool(
                name="detect_tech_stack",
                func=lambda html: str(self.tools_instance.detect_tech_stack(html)),
                description="Detect technologies used from HTML"
            ),
            Tool(
                name="extract_company_info",
                func=lambda text: str(self.tools_instance.extract_company_info(text)),
                description="Extract company information (size, funding, etc.)"
            ),
            Tool(
                name="extract_location",
                func=lambda text: str(self.tools_instance.extract_location(text)),
                description="Extract location information from text"
            ),
            Tool(
                name="fetch_page",
                func=lambda url: self.tools_instance.fetch_page_content(url)[:5000] if self.tools_instance.fetch_page_content(url) else "Failed to fetch",
                description="Fetch content from a URL"
            )
        ]
    
    def _create_agent(self) -> AgentExecutor:
        prompt = PromptTemplate(
            input_variables=["input", "tools", "tool_names", "agent_scratchpad"],
            template="""You are an expert data enrichment agent. Your task is to extract structured information about companies and entities from provided data.

Available tools:
{tools}

Tool names: {tool_names}

Input data to enrich:
{input}

You should:
1. Extract all available information using the tools
2. Be thorough but avoid making assumptions
3. Provide confidence scores based on data quality
4. Cite sources for information found
5. Use tools sparingly and efficiently

Begin by analyzing the input and using appropriate tools to extract information.

{agent_scratchpad}"""
        )
        
        agent = create_react_agent(
            llm=self.llm,
            tools=self.tools,
            prompt=prompt
        )
        
        return AgentExecutor(
            agent=agent,
            tools=self.tools,
            verbose=False,
            max_iterations=5,
            handle_parsing_errors=True
        )
    
    def enrich_single(self, item: SearchResult) -> EnrichmentResult:
        try:
            input_data = f"""
URL: {item.url}
Title: {item.title}
Content: {item.content_snippet}
Metadata: {json.dumps(item.metadata)}
"""
            
            enriched_data = self._extract_with_llm(input_data)
            
            properties = {}
            for field, value in enriched_data.dict().items():
                if field not in ['reasoning', 'confidence', 'sources'] and value:
                    properties[field] = value
            
            return EnrichmentResult(
                original=item,
                properties=properties,
                reasoning=enriched_data.reasoning,
                confidence=enriched_data.confidence,
                sources=enriched_data.sources
            )
        
        except Exception as e:
            logger.error(f"Enrichment failed for {item.url}: {e}")
            return EnrichmentResult(
                original=item,
                properties={},
                reasoning=f"Enrichment failed: {str(e)}",
                confidence=0.0,
                sources=[]
            )
    
    def enrich_batch(self, items: List[SearchResult]) -> List[EnrichmentResult]:
        results = []
        for item in items:
            result = self.enrich_single(item)
            results.append(result)
        return results
    
    def _extract_with_llm(self, input_data: str) -> EnrichedEntity:
        system_prompt = f"""You are an expert at extracting structured company information from web data.
        
Extract the following information if available:
- Company name, size, and industry
- Funding information and stage
- Technology stack
- Contact information (emails, phone)
- Location and social media
- Key people and founding year

Important:
- Only extract information that is clearly stated or strongly implied
- Provide reasoning for your extractions
- Rate your confidence (0-1) based on data quality
- List sources/URLs for verification
- If information is not available, leave the field as null

{self.parser.get_format_instructions()}"""
        
        messages = [
            SystemMessage(content=system_prompt),
            HumanMessage(content=input_data)
        ]
        
        response = self.llm.invoke(messages)
        
        try:
            return self.parser.parse(response.content)
        except Exception as e:
            logger.error(f"Failed to parse LLM response: {e}")
            
            return EnrichedEntity(
                reasoning="Failed to parse structured output",
                confidence=0.1,
                sources=[]
            )
    
    def create_webset_item(self, search_result: SearchResult, enrichment: EnrichmentResult) -> Dict[str, Any]:
        properties = []
        
        for key, value in enrichment.properties.items():
            if value:
                prop = WebsetProperty(
                    name=key,
                    value=value,
                    confidence=enrichment.confidence,
                    source=search_result.url
                )
                properties.append(prop.dict())
        
        return {
            'url': search_result.url,
            'title': search_result.title,
            'content_snippet': search_result.content_snippet,
            'properties': properties,
            'reasoning': enrichment.reasoning,
            'references': enrichment.sources,
            'verified': enrichment.confidence > 0.7,
            'score': search_result.score,
            'enriched_at': None
        }

class QueryUnderstandingAgent:
    def __init__(self):
        self.llm = ChatAnthropic(
            model=config.LLM_MODEL,
            temperature=0.1,
            anthropic_api_key=config.ANTHROPIC_API_KEY
        )
    
    def parse_query(self, query: str) -> Dict[str, Any]:
        prompt = f"""Parse this search query into structured criteria:
Query: "{query}"

Extract:
1. Main search intent
2. Specific filters (location, size, funding, tech, etc.)
3. Required properties to extract
4. Search keywords

Return as JSON with keys: intent, filters, properties, keywords"""
        
        response = self.llm.invoke([HumanMessage(content=prompt)])
        
        try:
            return json.loads(response.content)
        except:
            return {
                'intent': query,
                'filters': {},
                'properties': ['company_name', 'location', 'tech_stack'],
                'keywords': query.split()
            }
    
    def expand_query(self, query: str) -> List[str]:
        prompt = f"""Generate 3 alternative search queries for: "{query}"
        
Make them semantically similar but with different wording.
Return as a JSON list of strings."""
        
        response = self.llm.invoke([HumanMessage(content=prompt)])
        
        try:
            queries = json.loads(response.content)
            return [query] + queries[:2]
        except:
            return [query]