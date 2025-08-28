#!/usr/bin/env python3
"""
Test Brave Search MCP server connection
"""

import os
import asyncio
import json
import subprocess
from dotenv import load_dotenv

load_dotenv()

async def test_brave_mcp():
    """Test MCP server connection"""
    
    api_key = os.getenv("BRAVE_API_KEY")
    if not api_key:
        print("❌ No BRAVE_API_KEY found")
        return False
    
    print(f"🦁 Testing Brave Search MCP server...")
    print(f"🔑 API Key: {api_key[:10]}...")
    
    # Set up environment
    env = os.environ.copy()
    env["BRAVE_API_KEY"] = api_key
    
    try:
        # Start MCP server in STDIO mode
        cmd = ["npx", "@brave/brave-search-mcp-server", "--transport", "stdio", "--brave-api-key", api_key]
        
        process = await asyncio.create_subprocess_exec(
            *cmd,
            stdin=asyncio.subprocess.PIPE,
            stdout=asyncio.subprocess.PIPE,
            stderr=asyncio.subprocess.PIPE,
            env=env
        )
        
        print("✅ MCP server started")
        
        # Test web search
        request = {
            "jsonrpc": "2.0",
            "method": "tools/call",
            "params": {
                "name": "brave_web_search",
                "arguments": {
                    "query": "test search",
                    "count": 3
                }
            },
            "id": 1
        }
        
        print("🔍 Sending test search request...")
        
        # Send request
        request_json = json.dumps(request) + "\n"
        process.stdin.write(request_json.encode())
        await process.stdin.drain()
        
        # Wait for response with timeout
        try:
            response_line = await asyncio.wait_for(process.stdout.readline(), timeout=10)
        except asyncio.TimeoutError:
            print("⚠️ MCP server response timeout")
            process.terminate()
            return False
        
        if not response_line:
            print("❌ No response from MCP server")
            process.terminate()
            return False
        
        response_text = response_line.decode().strip()
        print(f"📨 Response: {response_text[:100]}...")
        
        try:
            response = json.loads(response_text)
            
            if "error" in response:
                print(f"❌ MCP error: {response['error']}")
                process.terminate()
                return False
            
            result = response.get("result", {})
            
            # Parse MCP result format
            if "content" in result:
                results = []
                for content_item in result["content"]:
                    if content_item.get("type") == "text":
                        try:
                            result_data = json.loads(content_item["text"])
                            results.append(result_data)
                        except json.JSONDecodeError:
                            continue
                
                print(f"✅ MCP working! Found {len(results)} results")
                
                if results:
                    print(f"   First result: {results[0].get('title', 'No title')}")
                
                process.terminate()
                return True
            else:
                print(f"⚠️ Unexpected result format: {result}")
                process.terminate()
                return False
                
        except json.JSONDecodeError as e:
            print(f"❌ JSON decode error: {e}")
            print(f"Raw response: {response_text}")
            process.terminate()
            return False
            
    except Exception as e:
        print(f"❌ MCP test failed: {e}")
        if 'process' in locals():
            process.terminate()
        return False

async def main():
    print("🔧 BRAVE SEARCH MCP TEST")
    print("=" * 40)
    
    success = await test_brave_mcp()
    
    print("\n" + "=" * 40)
    if success:
        print("✅ Brave Search MCP is working!")
        print("   Ready for integration with your search system")
    else:
        print("❌ Brave Search MCP test failed")
        print("   Check API key and MCP server installation")

if __name__ == "__main__":
    asyncio.run(main())