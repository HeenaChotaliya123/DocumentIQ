"""
Evaluation Script for DocumentIQ: Regex-Only vs Hybrid (Regex + Gemini) Pipeline.
Runs both pipelines over a folder of sample invoices and ground_truth.json,
computes field-level accuracy, and prints a resume-ready comparison table.
"""

import argparse
import json
import os
import re
import sys
import time
from typing import Any, Dict, List

import pandas as pd
from dotenv import load_dotenv

EVAL_DIR = os.path.dirname(os.path.abspath(__file__))
BACKEND_DIR = os.path.abspath(os.path.join(EVAL_DIR, "..", "backend"))
if BACKEND_DIR not in sys.path:
    sys.path.insert(0, BACKEND_DIR)

load_dotenv(os.path.join(BACKEND_DIR, ".env"))

from generate_samples import generate_samples  # noqa: E402
from parser import extract_invoice_data  # noqa: E402

EVAL_FIELDS = ["vendor_name", "invoice_number", "date", "tax_amount", "total_amount"]


def _norm_text(val: Any) -> str:
    if val is None:
        return ""
    cleaned = re.sub(r"[^a-z0-9\s]", "", str(val).lower())
    return " ".join(cleaned.split())


def _norm_code(val: Any) -> str:
    if val is None:
        return ""
    return str(val).strip().upper()


def _norm_date(val: Any) -> str:
    if not val or str(val).strip().lower() == "unknown":
        return ""
    raw = str(val).strip()
    parsed = pd.to_datetime(raw, format="mixed", dayfirst=False, errors="coerce")
    if pd.isna(parsed):
        parsed = pd.to_datetime(raw, format="mixed", dayfirst=True, errors="coerce")
    if pd.isna(parsed):
        return raw.lower()
    return parsed.strftime("%Y-%m-%d")


def _compare_field(field: str, predicted: Any, expected: Any) -> bool:
    if field in ("tax_amount", "total_amount"):
        if expected is None:
            return predicted is None
        try:
            if predicted is None:
                return False
            return abs(float(predicted) - float(expected)) <= 0.02
        except (TypeError, ValueError):
            return False

    if field == "date":
        return _norm_date(predicted) == _norm_date(expected)

    if field == "invoice_number":
        return _norm_code(predicted) == _norm_code(expected)

    if field == "vendor_name":
        p_norm = _norm_text(predicted)
        e_norm = _norm_text(expected)
        return bool(p_norm and (p_norm == e_norm or e_norm in p_norm or p_norm in e_norm))

    return str(predicted or "").strip().lower() == str(expected or "").strip().lower()


def _run_mode(samples_dir: str, gt_records: List[dict], force_regex: bool) -> Dict[str, Any]:
    field_hits = {f: 0 for f in EVAL_FIELDS}
    total_docs = len(gt_records)
    method_counts = {"regex": 0, "ai": 0, "failed": 0}
    latencies_ms = []
    per_doc_details = []

    for gt in gt_records:
        filename = gt["filename"]
        file_path = os.path.join(samples_dir, filename)
        start = time.monotonic()

        try:
            record = extract_invoice_data(file_path, filename, force_regex=force_regex)
            method = record.get("extraction_method", "regex")
            method_counts[method] = method_counts.get(method, 0) + 1
        except Exception as exc:
            record = {}
            method_counts["failed"] += 1
            if not force_regex:
                print(f"  [WARN] Hybrid failed on {filename}: {exc}")

        elapsed = (time.monotonic() - start) * 1000
        latencies_ms.append(elapsed)

        doc_matches = {}
        for field in EVAL_FIELDS:
            matched = _compare_field(field, record.get(field), gt.get(field))
            doc_matches[field] = matched
            if matched:
                field_hits[field] += 1

        per_doc_details.append({
            "filename": filename,
            "method": record.get("extraction_method", "failed"),
            "matches": doc_matches,
        })

    field_accuracy = {
        f: round((field_hits[f] / total_docs) * 100, 1) if total_docs else 0.0
        for f in EVAL_FIELDS
    }
    total_checks = total_docs * len(EVAL_FIELDS)
    overall_acc = round((sum(field_hits.values()) / total_checks) * 100, 1) if total_checks else 0.0
    avg_latency = round(sum(latencies_ms) / len(latencies_ms), 1) if latencies_ms else 0.0

    return {
        "field_hits": field_hits,
        "field_accuracy": field_accuracy,
        "overall_accuracy": overall_acc,
        "total_docs": total_docs,
        "method_counts": method_counts,
        "avg_latency_ms": avg_latency,
        "details": per_doc_details,
    }


def format_markdown_report(regex_res: dict, hybrid_res: dict) -> str:
    n = hybrid_res["total_docs"]
    lines = [
        "# DocumentIQ Extraction Benchmark",
        "",
        f"Evaluated on **{n} invoices** (standard digital PDFs, non-standard PDFs, PNG image, and scanned PDF).",
        "",
        "| Field | Regex-Only Accuracy | Hybrid (Regex + Gemini) | Improvement |",
        "|---|---:|---:|---:|",
    ]
    for field in EVAL_FIELDS:
        r_acc = regex_res["field_accuracy"][field]
        h_acc = hybrid_res["field_accuracy"][field]
        delta = round(h_acc - r_acc, 1)
        sign = "+" if delta >= 0 else ""
        lines.append(f"| `{field}` | {r_acc:.1f}% | {h_acc:.1f}% | {sign}{delta:.1f}% |")

    o_r = regex_res["overall_accuracy"]
    o_h = hybrid_res["overall_accuracy"]
    o_delta = round(o_h - o_r, 1)
    o_sign = "+" if o_delta >= 0 else ""
    lines.append(f"| **Overall Field Accuracy** | **{o_r:.1f}%** | **{o_h:.1f}%** | **{o_sign}{o_delta:.1f}%** |")
    lines.extend([
        "",
        "## Routing & Cost Efficiency",
        f"- Regex-first handled **{hybrid_res['method_counts'].get('regex', 0)}/{n}** invoices locally (0 AI API calls).",
        f"- Gemini fallback handled **{hybrid_res['method_counts'].get('ai', 0)}/{n}** non-standard/scanned/image invoices.",
        f"- Average processing latency: Regex-only `{regex_res['avg_latency_ms']} ms` vs Hybrid `{hybrid_res['avg_latency_ms']} ms`.",
        "",
        "## Resume Bullet Idea",
        f"- *Built a hybrid PDF/image invoice extraction pipeline (pdfplumber + regex + Gemini structured JSON) improving field-level accuracy from {o_r:.1f}% to {o_h:.1f}% across {n} multi-format invoices while avoiding AI calls on standard layouts.*",
    ])
    return "\n".join(lines)


def main():
    parser = argparse.ArgumentParser(description="Evaluate DocumentIQ regex-only vs hybrid pipeline.")
    parser.add_argument(
        "--invoices-dir",
        default=os.path.join(EVAL_DIR, "sample_invoices"),
        help="Folder containing sample invoice PDFs/PNGs/JPGs.",
    )
    parser.add_argument(
        "--ground-truth",
        default=os.path.join(EVAL_DIR, "ground_truth.json"),
        help="Path to ground_truth.json.",
    )
    parser.add_argument(
        "--output",
        default=os.path.join(EVAL_DIR, "results_summary.md"),
        help="Path to save the Markdown report.",
    )
    args = parser.parse_args()

    if not os.path.isdir(args.invoices_dir) or not os.listdir(args.invoices_dir):
        print("Sample invoices folder missing or empty — generating default samples...")
        generate_samples(args.invoices_dir)

    with open(args.ground_truth, "r", encoding="utf-8") as f:
        gt_records = json.load(f)

    print(f"\nRunning Regex-Only evaluation on {len(gt_records)} invoices...")
    regex_res = _run_mode(args.invoices_dir, gt_records, force_regex=True)

    print(f"Running Hybrid (Regex + Gemini) evaluation on {len(gt_records)} invoices...")
    hybrid_res = _run_mode(args.invoices_dir, gt_records, force_regex=False)

    report = format_markdown_report(regex_res, hybrid_res)
    with open(args.output, "w", encoding="utf-8") as f:
        f.write(report + "\n")

    print("\n" + report + "\n")
    print(f"Saved report to: {args.output}")


if __name__ == "__main__":
    main()
