"""
Download the IBM Telco Customer Churn dataset into /data/Telco-Customer-Churn.csv.
Falls back to alternative mirrors if the primary URL is unavailable.
"""
from pathlib import Path
import sys
import urllib.request
import urllib.error

DATA_DIR = Path(__file__).resolve().parent
OUTPUT_FILE = DATA_DIR / "Telco-Customer-Churn.csv"

URLS = [
    "https://raw.githubusercontent.com/IBM/telco-customer-churn-on-icp4d/master/data/Telco-Customer-Churn.csv",
    "https://raw.githubusercontent.com/blastchar/telco-customer-churn/master/WA_Fn-UseC_-Telco-Customer-Churn.csv",
    "https://raw.githubusercontent.com/plotly/datasets/master/telco-customer-churn-by-IBM.csv",
]


def download_dataset(force: bool = False) -> Path:
    if OUTPUT_FILE.exists() and not force:
        print(f"Dataset already exists at {OUTPUT_FILE}")
        return OUTPUT_FILE

    DATA_DIR.mkdir(parents=True, exist_ok=True)
    for url in URLS:
        try:
            print(f"Attempting download from {url} ...")
            req = urllib.request.Request(
                url, headers={"User-Agent": "Mozilla/5.0"}
            )
            with urllib.request.urlopen(req, timeout=30) as resp:
                content = resp.read()
            if len(content) > 100_000 and b"customerID" in content[:500]:
                OUTPUT_FILE.write_bytes(content)
                print(f"Successfully downloaded dataset to {OUTPUT_FILE} ({len(content):,} bytes)")
                return OUTPUT_FILE
        except Exception as exc:
            print(f"Failed from {url}: {exc}")

    raise RuntimeError(
        "Could not download the IBM Telco Customer Churn dataset from any mirror. "
        "Please download WA_Fn-UseC_-Telco-Customer-Churn.csv manually and place it at "
        f"{OUTPUT_FILE}."
    )


if __name__ == "__main__":
    force_flag = "--force" in sys.argv
    download_dataset(force=force_flag)
