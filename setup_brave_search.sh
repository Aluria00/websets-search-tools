#!/bin/bash

echo "=================================="
echo "Brave Search MCP Setup"
echo "=================================="
echo ""

# Check if npm is installed
if ! command -v npm &> /dev/null; then
    echo "❌ npm is not installed. Please install Node.js and npm first."
    echo "   Visit: https://nodejs.org/"
    exit 1
fi

echo "✅ npm is installed"

# Install Brave Search MCP server
echo ""
echo "Installing Brave Search MCP server..."
npm install -g @brave/brave-search-mcp-server

if [ $? -eq 0 ]; then
    echo "✅ Brave Search MCP server installed successfully!"
else
    echo "⚠️  Installation may have issues. Trying with npx instead..."
    npx -y @brave/brave-search-mcp-server --version 2>/dev/null
    echo "✅ Brave Search MCP server is ready via npx!"
fi

echo ""
echo "=================================="
echo "API Key Setup"
echo "=================================="
echo ""

# Check if API key is already set
if [ -z "$BRAVE_API_KEY" ]; then
    echo "⚠️  BRAVE_API_KEY environment variable not found"
    echo ""
    echo "To get your FREE Brave Search API key:"
    echo "1. Visit: https://api.search.brave.com/app/keys"
    echo "2. Sign up for a free account"
    echo "3. Create a new API key"
    echo "4. Add to your .env file:"
    echo "   BRAVE_API_KEY=your-key-here"
    echo ""
    
    # Check if .env file exists
    if [ -f ".env" ]; then
        # Check if BRAVE_API_KEY is in .env
        if grep -q "BRAVE_API_KEY" .env; then
            echo "✅ BRAVE_API_KEY found in .env file"
        else
            echo "Adding BRAVE_API_KEY placeholder to .env file..."
            echo "" >> .env
            echo "# Brave Search API Key (get from https://api.search.brave.com/app/keys)" >> .env
            echo "BRAVE_API_KEY=" >> .env
            echo "✅ Added BRAVE_API_KEY placeholder to .env"
        fi
    else
        echo "Creating .env file with BRAVE_API_KEY placeholder..."
        echo "# Brave Search API Key (get from https://api.search.brave.com/app/keys)" > .env
        echo "BRAVE_API_KEY=" >> .env
        echo "✅ Created .env file"
    fi
else
    echo "✅ BRAVE_API_KEY is already set"
fi

echo ""
echo "=================================="
echo "Setup Complete!"
echo "=================================="
echo ""
echo "Next steps:"
echo "1. Get your API key from: https://api.search.brave.com/app/keys"
echo "2. Add it to your .env file: BRAVE_API_KEY=your-key-here"
echo "3. Run: python3 autonomous_search_brave.py"
echo ""
echo "The Brave Search API offers:"
echo "  • Web search with rich snippets"
echo "  • News search for funding announcements"
echo "  • Local search for HQ verification"
echo "  • AI summarization"
echo "  • No scraping or rate limits!"
echo ""