"""Output helpers shared by both replay experiments."""
import csv
from pathlib import Path

OUT = Path(__file__).resolve().parents[1] / 'results'
OUT.mkdir(exist_ok=True)

def write(path, rows):
    with open(path, 'w', encoding='utf-8', newline='') as f:
        writer=csv.DictWriter(f, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)
