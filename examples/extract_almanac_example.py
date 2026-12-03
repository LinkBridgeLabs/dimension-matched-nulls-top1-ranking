"""Write the six-cell NCI-ALMANAC example from the study's supplementary ZIP."""

import argparse
import csv
import gzip
from collections import defaultdict
from pathlib import Path
from zipfile import ZipFile


PREDICTIONS = "partner_level_reproducibility/outputs/partner_oof_predictions.csv.gz"
COLUMNS = {
    "query_id": "query_id",
    "cell_id": "depmap_id",
    "panel": "source",
    "candidate_id": "partner_entity_id",
    "observed": "target_z",
    "baseline_score": "pred_rank_partner_anchor",
    "context_score": "pred_rank_full",
}


def extract(archive_path, output_path):
    if output_path.exists() and output_path.samefile(archive_path):
        raise ValueError("Choose a CSV output path separate from the supplementary ZIP.")
    tasks = defaultdict(list)
    with ZipFile(archive_path) as archive, archive.open(PREDICTIONS) as compressed:
        with gzip.open(compressed, "rt", encoding="utf-8-sig", newline="") as stream:
            for row in csv.DictReader(stream):
                if row["scenario"] == "leave_cell_out" and row["source"] == "ALMANAC":
                    values = {field: row[source] for field, source in COLUMNS.items()}
                    tasks[row["depmap_id"], row["query_id"]].append(values)

    eligible = {key: rows for key, rows in tasks.items() if len(rows) >= 5}
    cells = sorted({cell for cell, query in eligible})[:6]
    if len(cells) < 6:
        raise ValueError("Expected at least six eligible NCI-ALMANAC cell lines.")
    with output_path.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=COLUMNS, lineterminator="\n")
        writer.writeheader()
        for key, rows in sorted(eligible.items()):
            if key[0] in cells:
                writer.writerows(sorted(rows, key=lambda row: row["candidate_id"]))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("supplement", type=Path, help="path to Supplementary_Data.zip")
    parser.add_argument("output", type=Path, help="destination CSV file")
    args = parser.parse_args()
    extract(args.supplement, args.output)
