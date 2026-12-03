
import pandas as pd
import re

from pathlib import Path
from difflib import SequenceMatcher


# ==================================================
# 1. PROJECT PATHS
# ==================================================

BASE_DIR = Path(__file__).resolve().parent.parent
DATA_DIR = BASE_DIR / "data"
OUTPUT_DIR = BASE_DIR / "output"

AI_FILE = OUTPUT_DIR / "ai_extracted_invoices.csv"
VENDOR_FILE = DATA_DIR / "vendor_master.csv"

OUTPUT_FILE = OUTPUT_DIR / "ai_vendor_match_results.csv"


# ==================================================
# 2. LOAD INPUT FILES
# ==================================================

def load_data():

    ai_df = pd.read_csv(AI_FILE)
    vendor_df = pd.read_csv(VENDOR_FILE)

    required_vendor_columns = [
        "vendor_id",
        "vendor_name",
        "status",
        "approved_currency",
        "requires_dual_approval",
        "spend_threshold_eur"
    ]

    for column in required_vendor_columns:

        if column not in vendor_df.columns:
            raise ValueError(
                f"Missing vendor master column: {column}"
            )

    return ai_df, vendor_df


# ==================================================
# 3. NORMALIZE VENDOR NAMES
# ==================================================

def normalize_vendor_name(name):

    if pd.isna(name):
        return ""

    name = str(name).lower().strip()

    # Remove punctuation
    name = re.sub(r"[^a-z0-9\s]", " ", name)

    # Remove extra spaces
    tokens = name.split()

    # Remove common legal suffixes from the end
    suffixes = {
        "gmbh", "ag", "srl", "sa", "ltd",
        "limited", "llc", "inc", "bv",
        "nv", "aps", "as", "plc"
    }

    while tokens and tokens[-1] in suffixes:
        tokens.pop()

    return " ".join(tokens)


# ==================================================
# 4. FIND BEST VENDOR MATCH
# ==================================================

def find_vendor_match(ai_vendor_name, vendor_df):

    if pd.isna(ai_vendor_name) or not str(ai_vendor_name).strip():

        return {
            "vendor_id": None,
            "vendor_master_name": None,
            "vendor_status": None,
            "approved_currency": None,
            "requires_dual_approval": None,
            "spend_threshold_eur": None,
            "match_score": 0,
            "match_method": "NONE",
            "match_status": "VENDOR_NAME_MISSING",
            "suggested_vendor": None
        }

    ai_normalized = normalize_vendor_name(ai_vendor_name)

    candidates = []

    for _, vendor in vendor_df.iterrows():

        master_normalized = normalize_vendor_name(
            vendor["vendor_name"]
        )

        if not master_normalized:
            continue

        score = SequenceMatcher(
            None,
            ai_normalized,
            master_normalized
        ).ratio()

        candidates.append({
            "vendor": vendor,
            "score": score,
            "normalized_name": master_normalized
        })

    if not candidates:
        return {
            "vendor_id": None,
            "vendor_master_name": None,
            "vendor_status": None,
            "approved_currency": None,
            "requires_dual_approval": None,
            "spend_threshold_eur": None,
            "match_score": 0,
            "match_method": "NONE",
            "match_status": "REVIEW_REQUIRED",
            "suggested_vendor": None
        }

    # Sort candidates by highest similarity
    candidates.sort(
        key=lambda item: item["score"],
        reverse=True
    )

    best = candidates[0]

    second_score = (
        candidates[1]["score"]
        if len(candidates) > 1
        else 0
    )

    # Exact normalized name match
    if ai_normalized == best["normalized_name"]:

        match_status = "MATCHED_EXACT"
        match_method = "NORMALIZED_EXACT"

    # High-confidence unique fuzzy match
    elif (
        best["score"] >= 0.92
        and best["score"] - second_score >= 0.08
    ):

        match_status = "MATCHED_FUZZY"
        match_method = "FUZZY_MATCH"

    else:

        # Do not automatically assign uncertain matches
        return {
            "vendor_id": None,
            "vendor_master_name": None,
            "vendor_status": None,
            "approved_currency": None,
            "requires_dual_approval": None,
            "spend_threshold_eur": None,
            "match_score": round(best["score"], 3),
            "match_method": "FUZZY_CANDIDATE",
            "match_status": "REVIEW_REQUIRED",
            "suggested_vendor": best["vendor"]["vendor_name"]
        }

    vendor = best["vendor"]

    return {
        "vendor_id": vendor["vendor_id"],
        "vendor_master_name": vendor["vendor_name"],
        "vendor_status": vendor["status"],
        "approved_currency": vendor["approved_currency"],
        "requires_dual_approval": vendor["requires_dual_approval"],
        "spend_threshold_eur": vendor["spend_threshold_eur"],
        "match_score": round(best["score"], 3),
        "match_method": match_method,
        "match_status": match_status,
        "suggested_vendor": vendor["vendor_name"]
    }


# ==================================================
# 5. PROCESS ALL INVOICES
# ==================================================

def main():

    ai_df, vendor_df = load_data()

    print("\n========== AI VENDOR MATCHING ==========")

    print("AI invoice records:", len(ai_df))
    print("Vendor master records:", len(vendor_df))

    results = []

    for _, invoice in ai_df.iterrows():

        ai_vendor_name = invoice["vendor_name"]

        print(
            f"\nMatching vendor: {ai_vendor_name}"
        )

        match = find_vendor_match(
            ai_vendor_name,
            vendor_df
        )

        result = invoice.to_dict()
        result.update(match)

        results.append(result)

        print("Match status:", match["match_status"])
        print("Vendor ID:", match["vendor_id"])

        if match["match_status"] == "REVIEW_REQUIRED":

            print(
                "Suggested vendor:",
                match["suggested_vendor"]
            )

    # Create final output
    result_df = pd.DataFrame(results)

    result_df.to_csv(
        OUTPUT_FILE,
        index=False
    )

    # Summary
    print("\n========== VENDOR MATCH SUMMARY ==========")

    print("Total invoices:", len(result_df))

    print(
        "Exact matches:",
        (result_df["match_status"] == "MATCHED_EXACT").sum()
    )

    print(
        "Fuzzy matches:",
        (result_df["match_status"] == "MATCHED_FUZZY").sum()
    )

    print(
        "Records requiring review:",
        (result_df["match_status"] == "REVIEW_REQUIRED").sum()
    )

    print(
        "Missing vendor names:",
        (result_df["match_status"] == "VENDOR_NAME_MISSING").sum()
    )

    print("\nOutput saved to:")
    print(OUTPUT_FILE)


# ==================================================
# 6. RUN PROGRAM
# ==================================================

if __name__ == "__main__":
    main()

