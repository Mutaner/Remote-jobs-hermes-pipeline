#!/usr/bin/env python3
"""
Run Stage 2: Filtering Pipeline.
Demonstrates the filtering flow on sample data.
"""
import json
import sys
import os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', 'src'))

from remote_job_pipeline.filtering.stage2c_filter import main as run_practical_filter

if __name__ == "__main__":
    print("Stage 2: Practical Filter Demo")
    print("This would run on the full 3,870 candidate universe.")
    print("\nFor demo, using sample data...")
    
    # Load sample data
    sample_path = os.path.join(os.path.dirname(__file__), '..', 'data', 'sample', 'jobs_sample.jsonl')
    if os.path.exists(sample_path):
        records = []
        with open(sample_path, 'r') as f:
            for line in f:
                records.append(json.loads(line.strip()))
        print(f"Loaded {len(records)} sample records")
        print("Sample record keys:", list(records[0].keys()) if records else "none")
    
    print("\nTo run full filter:")
    print("  python3 -m remote_job_pipeline.filtering.stage2c_filter")
    print("  python3 -m remote_job_pipeline.filtering.stage2d_filter")
    print("  python3 -m remote_job_pipeline.filtering.stage2e_filter")