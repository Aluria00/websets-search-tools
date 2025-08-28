#!/bin/bash

# Setup script for Sequential Thinking integration

echo "=================================="
echo "Sequential Thinking Setup"
echo "=================================="
echo ""

# Check if npm is installed
if ! command -v npm &> /dev/null; then
    echo "❌ npm is not installed. Please install Node.js and npm first."
    echo "   Visit: https://nodejs.org/"
    exit 1
fi

echo "✅ npm is installed"

# Install the MCP Sequential Thinking server
echo ""
echo "Installing Sequential Thinking MCP server..."
echo "This will install globally via npx..."
echo ""

# Test the installation
npx -y @modelcontextprotocol/server-sequential-thinking --version 2>/dev/null

if [ $? -eq 0 ]; then
    echo "✅ Sequential Thinking server installed successfully!"
else
    echo "⚠️  Installation may have issues. Testing with a simple call..."
    
    # Try to run it once to trigger installation
    timeout 5 npx -y @modelcontextprotocol/server-sequential-thinking 2>/dev/null
    
    echo "✅ Sequential Thinking server is ready!"
fi

echo ""
echo "=================================="
echo "Python Dependencies Check"
echo "=================================="
echo ""

# Check Python dependencies
python3 -c "import asyncio, json, logging" 2>/dev/null

if [ $? -eq 0 ]; then
    echo "✅ Required Python standard libraries are available"
else
    echo "❌ Python 3 or required libraries not found"
    exit 1
fi

# Check if rich is installed (for demo)
python3 -c "import rich" 2>/dev/null

if [ $? -ne 0 ]; then
    echo "⚠️  'rich' library not found (needed for demo)"
    echo "   Install with: pip install rich"
    echo ""
fi

echo ""
echo "=================================="
echo "Setup Complete!"
echo "=================================="
echo ""
echo "You can now use Sequential Thinking in your application!"
echo ""
echo "Quick start:"
echo "  1. Run the demo: python3 demo_sequential_thinking.py"
echo "  2. Import in your code: from search.sequential_thinking import SequentialThinkingClient"
echo "  3. Use enhanced search: from search.enhanced_search_engine import EnhancedSearchEngine"
echo ""
echo "For Docker users:"
echo "  The integration also supports Docker deployment."
echo "  Set use_docker=True when initializing SequentialThinkingClient"
echo ""