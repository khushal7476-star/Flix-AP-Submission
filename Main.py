import subprocess
import sys
import urllib.request
from pathlib import Path


PROJECT_ROOT = Path(__file__).resolve().parent

PIPELINE_STEPS = [
    ("1. Python invoice extraction", "src/extract_all_invoices.py"),
    ("2. AI invoice extraction", "src/ai_extract_invoice.py"),
    ("3. AI vendor matching", "src/match_ai_vendors.py"),
    ("4. Invoice validation", "src/validate_invoices.py"),
    ("5. Duplicate detection", "src/detect_duplicates.py"),
    ("6. Exception processing and final reporting", "src/process_exceptions.py"),
]


def check_ollama():
    """Check whether the local Ollama service is running."""

    print("\nChecking local AI service...")

    try:
        url = "http://localhost:11434/api/tags"

        with urllib.request.urlopen(url, timeout=5) as response:
            if response.status == 200:
                print("Ollama is running successfully.")
                return True

    except Exception:
        pass

    print("\nERROR: Ollama is not running.")
    print("Please start Ollama and run this program again.")
    print("You can start it using: ollama serve")

    return False


def run_step(step_name, script_path):
    """Execute one Python script."""

    full_path = PROJECT_ROOT / script_path

    print("\n" + "=" * 65)
    print(step_name)
    print("=" * 65)

    if not full_path.exists():
        raise FileNotFoundError(
            f"Required script not found: {full_path}"
        )

    subprocess.run(
        [sys.executable, str(full_path)],
        cwd=PROJECT_ROOT,
        check=True
    )

    print(f"\nCompleted: {step_name}")


def main():

    print("\n" + "=" * 65)
    print("FLIX ACCOUNTS PAYABLE - INTELLIGENT PROCESSING PIPELINE")
    print("=" * 65)

    if not check_ollama():
        sys.exit(1)

    try:
        for step_name, script_path in PIPELINE_STEPS:
            run_step(step_name, script_path)

        print("\n" + "=" * 65)
        print("PIPELINE EXECUTION COMPLETED SUCCESSFULLY")
        print("=" * 65)

        print("\nFinal output files:")

        output_files = [
            "output/extracted_invoices.csv",
            "output/ai_extracted_invoices.csv",
            "output/ai_vendor_match_results.csv",
            "output/validated_invoices.csv",
            "output/duplicate_check_results.csv",
            "output/final_ap_register.csv",
            "output/management_summary.txt",
        ]

        for file in output_files:
            print(f"- {file}")

        print("\nAll invoices have been processed.")

    except subprocess.CalledProcessError as error:
        print("\nPIPELINE FAILED")
        print(f"Script exited with error code: {error.returncode}")
        sys.exit(error.returncode)

    except Exception as error:
        print("\nPIPELINE FAILED")
        print(f"Error: {error}")
        sys.exit(1)


if __name__ == "__main__":
    main()