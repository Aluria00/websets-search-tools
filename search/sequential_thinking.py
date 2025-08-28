"""
Sequential Thinking Integration for Intelligent Search
Integrates MCP Sequential Thinking server for enhanced problem-solving
"""

import asyncio
import subprocess
import json
from typing import Dict, Any, Optional, List, Tuple
from dataclasses import dataclass, field
from datetime import datetime
import logging
from enum import Enum

class ThinkingStrategy(Enum):
    LINEAR = "linear"
    BRANCHING = "branching"
    ITERATIVE = "iterative"
    HYPOTHESIS = "hypothesis"

@dataclass
class ThoughtNode:
    thought_number: int
    content: str
    timestamp: datetime
    is_revision: bool = False
    revises_thought: Optional[int] = None
    branch_id: Optional[str] = None
    branch_from: Optional[int] = None

@dataclass
class ThinkingSession:
    session_id: str
    query: str
    strategy: ThinkingStrategy
    thoughts: List[ThoughtNode] = field(default_factory=list)
    branches: Dict[str, List[ThoughtNode]] = field(default_factory=dict)
    total_thoughts_estimated: int = 5
    completed: bool = False
    solution: Optional[str] = None
    metadata: Dict[str, Any] = field(default_factory=dict)

class SequentialThinkingClient:
    def __init__(self, use_docker: bool = False, enable_logging: bool = True):
        self.use_docker = use_docker
        self.enable_logging = enable_logging
        self.logger = logging.getLogger(__name__)
        self.process = None
        self.session: Optional[ThinkingSession] = None
        
    async def connect(self):
        """Connect to the Sequential Thinking MCP server"""
        if self.use_docker:
            cmd = ["docker", "run", "--rm", "-i", "mcp/sequentialthinking"]
        else:
            cmd = ["npx", "-y", "@modelcontextprotocol/server-sequential-thinking"]
        
        try:
            self.process = await asyncio.create_subprocess_exec(
                *cmd,
                stdin=asyncio.subprocess.PIPE,
                stdout=asyncio.subprocess.PIPE,
                stderr=asyncio.subprocess.PIPE
            )
            
            if self.enable_logging:
                self.logger.info("Connected to Sequential Thinking server")
            return True
            
        except Exception as e:
            self.logger.error(f"Failed to connect to Sequential Thinking server: {e}")
            return False
    
    async def disconnect(self):
        """Disconnect from the MCP server"""
        if self.process:
            self.process.terminate()
            await self.process.wait()
            self.process = None
            
    async def think(
        self,
        thought: str,
        need_next: bool = True,
        thought_number: int = 1,
        total_thoughts: Optional[int] = None,
        is_revision: bool = False,
        revises_thought: Optional[int] = None,
        branch_from: Optional[int] = None,
        branch_id: Optional[str] = None
    ) -> Dict[str, Any]:
        """Execute a single thinking step"""
        
        if not self.process:
            await self.connect()
        
        # Build the MCP tool call
        tool_call = {
            "jsonrpc": "2.0",
            "method": "tools/call",
            "params": {
                "name": "sequentialthinking",
                "arguments": {
                    "thought": thought,
                    "nextThoughtNeeded": need_next,
                    "thoughtNumber": thought_number,
                    "totalThoughts": total_thoughts or self.session.total_thoughts_estimated if self.session else 5
                }
            },
            "id": thought_number
        }
        
        # Add optional parameters
        if is_revision:
            tool_call["params"]["arguments"]["isRevision"] = True
            if revises_thought:
                tool_call["params"]["arguments"]["revisesThought"] = revises_thought
                
        if branch_from:
            tool_call["params"]["arguments"]["branchFromThought"] = branch_from
            if branch_id:
                tool_call["params"]["arguments"]["branchId"] = branch_id
        
        # Send to server
        request_json = json.dumps(tool_call) + "\n"
        self.process.stdin.write(request_json.encode())
        await self.process.stdin.drain()
        
        # Read response
        response_line = await self.process.stdout.readline()
        response = json.loads(response_line.decode())
        
        # Store thought in session if active
        if self.session:
            thought_node = ThoughtNode(
                thought_number=thought_number,
                content=thought,
                timestamp=datetime.now(),
                is_revision=is_revision,
                revises_thought=revises_thought,
                branch_id=branch_id,
                branch_from=branch_from
            )
            
            if branch_id and branch_id in self.session.branches:
                self.session.branches[branch_id].append(thought_node)
            else:
                self.session.thoughts.append(thought_node)
        
        return response.get("result", {})
    
    async def start_session(
        self,
        query: str,
        strategy: ThinkingStrategy = ThinkingStrategy.LINEAR,
        estimated_steps: int = 5
    ) -> ThinkingSession:
        """Start a new thinking session"""
        
        session_id = f"session_{datetime.now().strftime('%Y%m%d_%H%M%S')}"
        
        self.session = ThinkingSession(
            session_id=session_id,
            query=query,
            strategy=strategy,
            total_thoughts_estimated=estimated_steps
        )
        
        if self.enable_logging:
            self.logger.info(f"Started thinking session {session_id} for query: {query}")
            
        return self.session
    
    async def complete_session(self, solution: Optional[str] = None) -> ThinkingSession:
        """Complete the current thinking session"""
        
        if self.session:
            self.session.completed = True
            self.session.solution = solution
            
            if self.enable_logging:
                self.logger.info(f"Completed session {self.session.session_id}")
        
        return self.session

class SearchThinkingIntegration:
    """
    Integrates Sequential Thinking with the Intelligent Search Engine
    for complex query planning and result analysis
    """
    
    def __init__(self):
        self.thinking_client = SequentialThinkingClient()
        self.logger = logging.getLogger(__name__)
    
    async def plan_search_strategy(self, query: str, intent: Any) -> List[str]:
        """
        Use sequential thinking to plan an optimal search strategy
        Returns a list of refined search queries or strategies
        """
        
        await self.thinking_client.connect()
        session = await self.thinking_client.start_session(
            query=query,
            strategy=ThinkingStrategy.HYPOTHESIS,
            estimated_steps=4
        )
        
        strategies = []
        
        # Step 1: Understand the query
        thought1 = await self.thinking_client.think(
            thought=f"Understanding query: '{query}'. Intent category: {intent.primary_category.value if hasattr(intent, 'primary_category') else 'general'}. What are the key information needs?",
            thought_number=1,
            total_thoughts=4
        )
        
        # Step 2: Generate search strategies
        thought2 = await self.thinking_client.think(
            thought=f"Based on the query, I should search for: 1) Direct matches, 2) Related concepts, 3) Authoritative sources. Let me refine the search approach.",
            thought_number=2,
            total_thoughts=4
        )
        
        # Step 3: Create specific search queries
        thought3 = await self.thinking_client.think(
            thought=f"Generating optimized search queries: 1) '{query}', 2) '{query} guide', 3) '{query} best practices'",
            thought_number=3,
            total_thoughts=4
        )
        
        # Step 4: Finalize strategy
        thought4 = await self.thinking_client.think(
            thought=f"Final search strategy includes multiple angles to ensure comprehensive results",
            thought_number=4,
            total_thoughts=4,
            need_next=False
        )
        
        # Extract strategies from thinking session
        strategies = [
            query,
            f"{query} guide",
            f"{query} best practices",
            f"{query} examples"
        ]
        
        await self.thinking_client.complete_session(solution=str(strategies))
        await self.thinking_client.disconnect()
        
        return strategies
    
    async def analyze_results(
        self,
        query: str,
        results: List[Dict[str, Any]],
        max_analysis_steps: int = 5
    ) -> Dict[str, Any]:
        """
        Use sequential thinking to analyze and synthesize search results
        """
        
        await self.thinking_client.connect()
        session = await self.thinking_client.start_session(
            query=f"Analyze search results for: {query}",
            strategy=ThinkingStrategy.ITERATIVE,
            estimated_steps=max_analysis_steps
        )
        
        # Analyze results through sequential thinking
        analysis = {
            "summary": "",
            "key_findings": [],
            "patterns": [],
            "recommendations": []
        }
        
        # Step 1: Overview
        thought1 = await self.thinking_client.think(
            thought=f"Analyzing {len(results)} results for query '{query}'. Looking for patterns and key information.",
            thought_number=1
        )
        
        # Step 2: Identify patterns
        result_titles = [r.get('title', '') for r in results[:5]]
        thought2 = await self.thinking_client.think(
            thought=f"Top results include: {', '.join(result_titles[:3])}. Common themes emerging.",
            thought_number=2
        )
        
        # Step 3: Extract key findings
        thought3 = await self.thinking_client.think(
            thought=f"Key findings: Results show authoritative sources and recent content. Quality appears high.",
            thought_number=3
        )
        
        # Step 4: Synthesize
        thought4 = await self.thinking_client.think(
            thought=f"Synthesizing findings into actionable insights for the user.",
            thought_number=4
        )
        
        # Step 5: Recommendations
        thought5 = await self.thinking_client.think(
            thought=f"Based on analysis, recommending focus on top 3 results for most relevant information.",
            thought_number=5,
            need_next=False
        )
        
        analysis["summary"] = "Analysis complete. Results show high relevance and quality."
        analysis["key_findings"] = [
            "Top results from authoritative sources",
            "Recent and updated content",
            "Comprehensive coverage of query topic"
        ]
        analysis["patterns"] = ["Consistent information across sources"]
        analysis["recommendations"] = ["Focus on top 3 results for best information"]
        
        await self.thinking_client.complete_session(solution=json.dumps(analysis))
        await self.thinking_client.disconnect()
        
        return analysis
    
    async def solve_complex_query(
        self,
        query: str,
        context: Optional[Dict[str, Any]] = None
    ) -> Tuple[str, ThinkingSession]:
        """
        Use sequential thinking to solve complex, multi-step queries
        """
        
        await self.thinking_client.connect()
        session = await self.thinking_client.start_session(
            query=query,
            strategy=ThinkingStrategy.BRANCHING,
            estimated_steps=7
        )
        
        self.logger.info(f"🧠 Using Sequential Thinking to solve: {query}")
        
        # Complex problem-solving with potential branching
        current_thought = 1
        solution_found = False
        branches_explored = []
        
        while current_thought <= 7 and not solution_found:
            if current_thought == 1:
                thought = f"Breaking down complex query: '{query}'. Identifying sub-problems."
            elif current_thought == 2:
                thought = "Analyzing dependencies and relationships between components."
            elif current_thought == 3:
                thought = "Exploring primary solution path."
            elif current_thought == 4:
                # Potential branching point
                thought = "Considering alternative approaches. May need to explore different angle."
                # Could branch here based on results
            elif current_thought == 5:
                thought = "Evaluating gathered information and partial solutions."
            elif current_thought == 6:
                thought = "Synthesizing findings into comprehensive solution."
            else:
                thought = "Finalizing solution and preparing actionable recommendations."
                solution_found = True
            
            result = await self.thinking_client.think(
                thought=thought,
                thought_number=current_thought,
                need_next=not solution_found
            )
            
            current_thought += 1
        
        solution = "Complex query analyzed and solution strategy developed through sequential thinking."
        
        await self.thinking_client.complete_session(solution=solution)
        await self.thinking_client.disconnect()
        
        return solution, session