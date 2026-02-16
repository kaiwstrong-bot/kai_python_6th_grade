#!/bin/bash:w

# Create a virtual environment (in current directory)
python3 -m venv venv

# Activate the virtual environment
source venv/bin/activate

# Install pygame
pip install pygame
pip install sprites
pip install winsound
# Run your script
python learn.py