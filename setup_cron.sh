#!/bin/bash

# Get the absolute path to the current directory
REPO_ROOT=$(pwd)
SCRIPT_PATH="$REPO_ROOT/daily_health_check.py"
VENV_PYTHON="$REPO_ROOT/venv/bin/python"

# Make sure the script is executable
chmod +x "$SCRIPT_PATH"

# Create the cron job string
# Run at 10:00 AM every day
# We don't redirect stderr to dev null or the log file so the system will email the user on failure
# if cron is configured to do so. The script itself prints to stderr on failure.
# But just in case, we will tee the output so it's logged AND output to stderr/stdout
CRON_JOB="0 10 * * * cd $REPO_ROOT && $VENV_PYTHON $SCRIPT_PATH 2>&1 | tee -a $REPO_ROOT/health_check.log"

# Check if the cron job already exists
(crontab -l 2>/dev/null | grep -F "$SCRIPT_PATH") > /dev/null
if [ $? -eq 0 ]; then
    echo "Cron job already exists."
else
    # Add the cron job
    (crontab -l 2>/dev/null; echo "$CRON_JOB") | crontab -
    echo "Cron job added successfully:"
    echo "$CRON_JOB"
fi
