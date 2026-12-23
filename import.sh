#!/bin/sh
# Runs inside the n8n container: imports every workflow and turns it on.
set -e
n8n import:workflow --separate --input=/workflows
for id in LarkfieldAlerts1 LarkfieldTriage1 LarkfieldWeekly1 LarkfieldFailure; do
  n8n publish:workflow --id="$id"
done
