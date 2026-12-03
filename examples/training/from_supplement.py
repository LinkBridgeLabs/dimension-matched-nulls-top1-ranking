"""Export the paper's raw screening scores and matched molecular features for screen-audit train."""

import argparse
import csv
from contextlib import contextmanager
from io import TextIOWrapper
from pathlib import Path
from tempfile import TemporaryDirectory
from zipfile import ZipFile


ROOT = "partner_level_reproducibility/"


@contextmanager
def records(archive, member):
    with archive.open(ROOT + member) as stream:
        with TextIOWrapper(stream, encoding="utf-8-sig", newline="") as text:
            yield csv.DictReader(text, delimiter="\t" if member.endswith(".tsv") else ",")


def write_responses(archive, destination):
    with records(archive, "outputs/chembl_partner_evidence_snapshot.tsv") as reader:
        partners = {row["partner_raw"]: (row["partner_entity_id"], row["entity_type"])
                    for row in reader}
    with records(archive, "inputs/partner_response_raw_metrics.tsv") as reader:
        with destination.open("x", encoding="utf-8", newline="") as stream:
            writer = csv.writer(stream, lineterminator="\n")
            writer.writerow(["panel", "cell_id", "anchor_id", "candidate_id", "response", "is_composite"])
            for row in reader:
                candidate, kind = partners[row["partner"]]
                if kind not in {"SINGLE_PARTNER", "COMPOSITE"}:
                    raise ValueError(f"Unknown partner type in the identity snapshot: {kind}")
                writer.writerow([row["source"], row["depmap_id"], row["anchor"], candidate,
                                 row["synergy_raw"], int(kind == "COMPOSITE")])


def write_expression(archive, destination):
    with records(archive, "inputs/depmap24q4_model_metadata.csv") as reader:
        lineage = {row["ModelID"]: row["OncotreeLineage"] for row in reader}
    with records(archive, "inputs/depmap24q4_context_features.csv") as reader:
        features = [field for field in reader.fieldnames if field != "ModelID"]
        with destination.open("x", encoding="utf-8", newline="") as stream:
            writer = csv.writer(stream, lineterminator="\n")
            writer.writerow(["cell_id", "lineage", *features])
            for row in reader:
                cell = row["ModelID"]
                writer.writerow([cell, lineage[cell], *(row[c] for c in features)])


def extract(supplement, destination):
    destination = Path(destination)
    if destination.exists():
        raise FileExistsError(f"Choose a new output directory: {destination}")
    destination.parent.mkdir(parents=True, exist_ok=True)
    with ZipFile(supplement) as archive, TemporaryDirectory(dir=destination.parent) as work:
        staged = Path(work)
        write_responses(archive, staged / "responses.csv")
        write_expression(archive, staged / "expression.csv")
        destination.mkdir()
        try:
            for filename in ("responses.csv", "expression.csv"):
                (staged / filename).replace(destination / filename)
        except OSError:
            # Roll back only the files published by this extraction.
            for filename in ("responses.csv", "expression.csv"):
                if not (staged / filename).exists():
                    (destination / filename).unlink(missing_ok=True)
            destination.rmdir()
            raise


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("supplement", type=Path, help="path to the manuscript's Supplementary_Data.zip")
    parser.add_argument("output", type=Path, help="new output directory for responses.csv and expression.csv")
    args = parser.parse_args()
    extract(args.supplement, args.output)
    print(f"Training inputs written to {args.output}")
