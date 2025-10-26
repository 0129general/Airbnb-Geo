#!/bin/bash
# Start the background worker for processing Airbnb verification jobs

echo "Starting Airbnb verification background worker..."

# Check if worker is already running
if pgrep -f background_worker.py > /dev/null; then
    echo "Worker is already running. To restart, run: ./stop_worker.sh && ./start_worker.sh"
    exit 1
fi

# Start the worker in the background
nohup python3 background_worker.py > worker.log 2>&1 &
WORKER_PID=$!

echo "Worker started with PID: $WORKER_PID"
echo $WORKER_PID > worker.pid

echo "Worker is running in the background."
echo "To check worker status: curl http://localhost:5000/worker_status"
echo "To view logs: tail -f worker.log"
echo "To stop worker: ./stop_worker.sh"