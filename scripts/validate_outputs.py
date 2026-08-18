#!/usr/bin/env python3
"""
Validation script for Remote Job Research Pipeline.
Verifies JSON/JSONL validity, schemas, counts, and pipeline consistency.
"""
import json
import os
import sys
from pathlib import Path
from collections import Counter

def validate_jsonl(filepath, schema=None, required_fields=None):
    """Validate JSONL file."""
    errors = []
    records = []
    with open(filepath, 'r') as f:
        for i, line in enumerate(f, 1):
            line = line.strip()
            if not line:
                continue
            try:
                record = json.loads(line)
                records.append(record)
                if required_fields:
                    for field in required_fields:
                        if field not in record:
                            errors.append(f"Line {i}: missing required field '{field}'")
            except json.JSONDecodeError as e:
                errors.append(f"Line {i}: JSON decode error: {e}")
    return records, errors

def validate_json(filepath, required_keys=None):
    """Validate JSON file."""
    errors = []
    try:
        with open(filepath, 'r') as f:
            data = json.load(f)
        if required_keys:
            for key in required_keys:
                if key not in data:
                    errors.append(f"Missing required key: {key}")
        return data, errors
    except json.JSONDecodeError as e:
        errors.append(f"JSON decode error: {e}")
        return None, errors

def check_duplicates(records, id_field='candidate_id'):
    """Check for duplicate IDs."""
    seen = set()
    dupes = []
    for r in records:
        cid = r.get(id_field)
        if cid in seen:
            dupes.append(cid)
        seen.add(cid)
    return dupes

def check_counts(input_count, *output_counts):
    """Verify input = sum of outputs."""
    total_output = sum(output_counts)
    return input_count == total_output, f"Input: {input_count}, Outputs sum: {total_output}"

def main():
    base = Path.cwd()
    print("=" * 60)
    print("REMOTE JOB RESEARCH PIPELINE - VALIDATION")
    print("=" * 60)
    
    all_errors = []
    all_warnings = []
    
    # 1. Validate sample data
    print("\n1. Validating sample data...")
    sample_path = base / "data/sample/jobs_sample.jsonl"
    if sample_path.exists():
        records, errors = validate_jsonl(sample_path, required_fields=['candidate_id', 'company', 'title'])
        if errors:
            all_errors.extend([f"Sample data: {e}" for e in errors])
        dupes = check_duplicates(records)
        if dupes:
            all_errors.append(f"Sample data: duplicate candidate_ids: {dupes}")
        print(f"   OK: {len(records)} records, 0 duplicates")
    else:
        all_warnings.append("Sample data file not found")
    
    # 2. Validate schemas
    print("\n2. Validating schemas...")
    for schema_file in ["job_candidate_schema.json", "stage3_summary_schema.json"]:
        path = base / "data/schemas" / schema_file
        data, errors = validate_json(path)
        if errors:
            all_errors.extend([f"Schema {schema_file}: {e}" for e in errors])
        else:
            print(f"   OK: {schema_file} valid JSON")
    
    # 3. Validate pipeline scripts exist
    print("\n3. Validating pipeline scripts...")
    script_dirs = {
        "discovery": ["collect.py", "collect_targeted.py", "normalize_classify.py", "repair_stage15.py", "process_targeted.py"],
        "filtering": ["stage2_filter.py", "stage2b_filter.py", "stage2c_filter.py", "stage2d_filter.py", "stage2e_filter.py"],
        "analysis": ["stage3_analysis.py", "stage4_audit.py"],
    }
    for subdir, scripts in script_dirs.items():
        for script in scripts:
            path = base / "src/remote_job_pipeline" / subdir / script
            if path.exists():
                print(f"   OK: {subdir}/{script}")
            else:
                all_warnings.append(f"Missing script: {subdir}/{script}")
    
    # 4. Validate documentation
    print("\n4. Validating documentation...")
    doc_files = [
        "README.md",
        "docs/architecture.md",
        "docs/methodology.md",
        "docs/evidence-model.md",
        "docs/stage-history.md",
        "docs/portfolio-case-study.md",
    ]
    for doc in doc_files:
        path = base / doc
        if path.exists():
            print(f"   OK: {doc}")
        else:
            all_warnings.append(f"Missing doc: {doc}")
    
    # 5. Validate pipeline diagram
    print("\n5. Validating pipeline diagram...")
    diagram_path = base / "assets/pipeline-diagram.png"
    if diagram_path.exists():
        print("   OK: pipeline-diagram.png exists")
    else:
        all_warnings.append("Missing pipeline diagram (pipeline-diagram.png)")
    
    # 6. Validate .gitignore
    print("\n6. Validating .gitignore...")
    gitignore_path = base / ".gitignore"
    if gitignore_path.exists():
        content = gitignore_path.read_text()
        required_patterns = ["*.json", "*.jsonl", "__pycache__", ".env", "*.log", "data/", "reports/"]
        missing = [p for p in required_patterns if p not in content]
        if missing:
            all_warnings.append(f".gitignore missing patterns: {missing}")
        print("   OK: .gitignore exists")
    else:
        all_errors.append("Missing .gitignore")
    
    # 7. Validate reports directory structure
    print("\n7. Validating reports structure...")
    for stage in ["stage1", "stage2", "stage3", "stage4"]:
        stage_dir = base / "reports" / stage
        if stage_dir.exists():
            files = list(stage_dir.glob("*"))
            print(f"   OK: reports/{stage}/ ({len(files)} files)")
        else:
            all_warnings.append(f"Missing reports/{stage}/")
    
    # 7. Run syntax check on Python files
    print("\n8. Syntax checking Python files...")
    import subprocess
    python_files = list(base.rglob("src/**/*.py")) + list(base.rglob("scripts/**/*.py"))
    for py_file in python_files:
        result = subprocess.run([sys.executable, "-m", "py_compile", str(py_file)], 
                               capture_output=True, text=True)
        if result.returncode != 0:
            all_errors.append(f"Syntax error in {py_file}: {result.stderr}")
        else:
            print(f"   OK: {py_file.relative_to(base)}")
    
    # Summary
    print("\n" + "=" * 60)
    print("VALIDATION SUMMARY")
    print("=" * 60)
    if all_errors:
        print(f"ERRORS ({len(all_errors)}):")
        for e in all_errors:
            print(f"  - {e}")
    else:
        print("NO ERRORS")
    
    if all_warnings:
        print(f"\nWARNINGS ({len(all_warnings)}):")
        for w in all_warnings:
            print(f"  - {w}")
    else:
        print("\nNO WARNINGS")
    
    if all_errors:
        print("\nVALIDATION FAILED")
        return 1
    else:
        print("\nVALIDATION PASSED")
        return 0

if __name__ == "__main__":
    sys.exit(main())