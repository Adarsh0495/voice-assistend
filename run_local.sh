#!/bin/bash

# Nova Local Execution script
# This script starts the FastAPI backend and the Vite React frontend concurrently.

echo "===================================================="
echo "Starting Nova Local AI Assistant Services..."
echo "===================================================="

# Ensure virtual env exists
if [ ! -d "venv" ]; then
    echo "Error: virtual environment 'venv' not found. Please install it first."
    exit 1
fi

# Release port 8000 from conflicting docker containers if running
if docker ps --format '{{.Names}}' | grep -q 'nova_api_server'; then
    echo "-> Stopping conflicting Docker container 'nova_api_server' to release port 8000..."
    docker stop nova_api_server
fi


# Function to clean up background processes on exit
cleanup() {
    echo ""
    echo "Stopping all Nova services..."
    kill $BACKEND_PID 2>/dev/null
    kill $FRONTEND_PID 2>/dev/null
    exit 0
}

# Trap Ctrl+C (SIGINT) and exit
trap cleanup SIGINT

# Start Backend
echo "-> Starting FastAPI Backend on http://localhost:8000..."
source venv/bin/activate
PYTHONPATH=. ./venv/bin/uvicorn nova.api.main:app --host 0.0.0.0 --port 8000 > backend.log 2>&1 &
BACKEND_PID=$!

# Wait 2 seconds for backend to initialize
sleep 2

# Check if backend started successfully
if ps -p $BACKEND_PID > /dev/null; then
    echo "✔ Backend successfully launched (PID: $BACKEND_PID, logs at backend.log)."
else
    echo "❌ Failed to start Backend. Check backend.log for details."
    cleanup
fi

# Start Frontend
echo "-> Starting Vite React Frontend..."
cd nova/frontend
if [ ! -d "node_modules" ]; then
    echo "node_modules not found. Running npm install..."
    npm install
fi
npm run dev &
FRONTEND_PID=$!

cd ../..

echo "===================================================="
echo "Nova is running!"
echo "- Backend: http://localhost:8000"
echo "- Frontend: http://localhost:5173"
echo "Press Ctrl+C to stop all services."
echo "===================================================="

# Keep script running to maintain logs and wait for cleanup
wait
