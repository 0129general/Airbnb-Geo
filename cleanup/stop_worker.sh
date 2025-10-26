#!/bin/bash
# Stop the background worker for processing Airbnb verification jobs

echo "Stopping Airbnb verification background worker..."

# Try to read PID from file
if [ -f worker.pid ]; then
    WORKER_PID=$(cat worker.pid)
    if kill -0 $WORKER_PID 2>/dev/null; then
        echo "Sending SIGTERM to worker (PID: $WORKER_PID)..."
        kill $WORKER_PID
        sleep 2
        if kill -0 $WORKER_PID 2>/dev/null; then
            echo "Worker still running, sending SIGKILL..."
            kill -9 $WORKER_PID
        fi
        echo "Worker stopped."
    else
        echo "Worker process (PID: $WORKER_PID) not found."
    fi
    rm -f worker.pid
else
    # Try to find and kill by process name
    if pgrep -f background_worker.py > /dev/null; then
        echo "Stopping all background_worker.py processes..."
        pkill -f background_worker.py
        sleep 2
        if pgrep -f background_worker.py > /dev/null; then
            echo "Force stopping..."
            pkill -9 -f background_worker.py
        fi
        echo "Workers stopped."
    else
        echo "No running worker found."
    fi
fi

# Clean up status files
rm -f /tmp/worker_*.status
echo "Cleaned up status files."