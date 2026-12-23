import csv


def export_orders(src, dest):
    """Copy the orders in `src` to `dest`, keeping the header."""
    with open(src, newline="") as source, open(dest, "w", newline="") as target:
        reader = csv.DictReader(source)
        writer = csv.DictWriter(target, fieldnames=reader.fieldnames)
        writer.writeheader()
        for row in reader:
            writer.writerow(row)
