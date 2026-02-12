#!/bin/bash
# Serve website locally for testing
cd "$(dirname "$0")"
echo "Opening http://localhost:8080"
python3 -m http.server 8080
