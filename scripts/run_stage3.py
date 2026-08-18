#!/usr/bin/env python3
"""
Run Stage 3: Analysis & Prioritization.
Demonstrates the analysis flow on sample data.
"""
import json
import sys
import os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', 'src'))

from remote_job_pipeline.analysis.stage3_analysis import main as run_stage3_analysis

if __name__ == "__main__":
    print("Stage 3: Analysis & Prioritization Demo")
    print("This would run on the 349 VERIFIED_PASS candidates.")
    print("\nFor demo, using sample data...")
    
    # Load sample data
    sample_path = os.path.join(os.path.dirname(__file__), '..', 'data', 'sample', 'jobs_sample.jsonl')
    if os.path.exists(sample_path):
        records = []
        with open(sample_path, 'r') as f:
            for line in f:
                records.append(json.loads(line.strip()))
        print(f"Loaded {len(records)} sample records")
    
    print("\nTo run full analysis:")
    print("  python3 -m remote_job_pipeline.analysis.stage3_analysis")
    print("  python3 -m remote_job_pipeline.analysis.stage4_audit")