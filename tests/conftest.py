import os, sys
os.environ["SCHEDULER_ENABLED"] = "0"  # no background thread while testing
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))
