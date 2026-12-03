"""Protect the frozen corpus from the historical automatic promotion step.

The original workflow is retrievable from commit dd74ac9. For actual references use
freeze_reviews.py with independent reviews and explicit approved decisions.
"""


def main():
    raise SystemExit("Automatic draft-to-gold promotion is disabled. Use the documented blind freeze process.")


if __name__ == "__main__":
    main()
