#!/usr/bin/env python3

import subprocess
import sys
import os
import time
from pathlib import Path

def check_requirements():
    """Check if required dependencies are installed"""
    try:
        import redis
        import fastapi
        import celery
        import sentence_transformers
        import langchain_anthropic
        return True
    except ImportError as e:
        print(f"Missing dependency: {e}")
        return False

def start_redis():
    """Start Redis server if not running"""
    try:
        import redis
        r = redis.Redis(host='localhost', port=6379, db=0)
        r.ping()
        print("✓ Redis is already running")
        return True
    except:
        print("Starting Redis server...")
        try:
            subprocess.Popen(['redis-server'], 
                           stdout=subprocess.DEVNULL, 
                           stderr=subprocess.DEVNULL)
            time.sleep(2)
            
            r = redis.Redis(host='localhost', port=6379, db=0)
            r.ping()
            print("✓ Redis started successfully")
            return True
        except:
            print("✗ Failed to start Redis. Please install and start Redis manually.")
            return False

def setup_environment():
    """Set up environment and directories"""
    Path('data').mkdir(exist_ok=True)
    Path('logs').mkdir(exist_ok=True)
    
    if not Path('.env').exists():
        if Path('.env.example').exists():
            import shutil
            shutil.copy('.env.example', '.env')
            print("✓ Created .env file from template")
            print("⚠ Please update .env with your API keys")
        else:
            print("✗ .env.example not found")
            return False
    return True

def start_services():
    """Start the API and Celery worker"""
    processes = []
    
    # Start Celery worker
    print("Starting Celery worker...")
    celery_cmd = [sys.executable, "-m", "celery", "-A", "app.tasks", "worker", "--loglevel=info"]
    celery_process = subprocess.Popen(celery_cmd)
    processes.append(celery_process)
    
    time.sleep(2)
    
    # Start FastAPI server
    print("Starting FastAPI server...")
    api_cmd = [sys.executable, "-m", "uvicorn", "app.main:app", "--reload", "--host", "0.0.0.0", "--port", "8000"]
    api_process = subprocess.Popen(api_cmd)
    processes.append(api_process)
    
    print("\n" + "="*50)
    print("🚀 FS - Websets Clone is now running!")
    print("="*50)
    print("📊 API: http://localhost:8000")
    print("📋 Docs: http://localhost:8000/docs")
    print("🔍 Health: http://localhost:8000/health")
    print("="*50)
    print("\nPress Ctrl+C to stop all services")
    
    try:
        for process in processes:
            process.wait()
    except KeyboardInterrupt:
        print("\nShutting down services...")
        for process in processes:
            process.terminate()
        print("✓ All services stopped")

def main():
    print("🎯 Launching FS - Websets Clone")
    print("="*40)
    
    if not check_requirements():
        print("Please install requirements: pip install -r requirements.txt")
        sys.exit(1)
    
    if not setup_environment():
        print("Environment setup failed")
        sys.exit(1)
    
    if not start_redis():
        print("Redis setup failed")
        sys.exit(1)
    
    start_services()

if __name__ == "__main__":
    main()