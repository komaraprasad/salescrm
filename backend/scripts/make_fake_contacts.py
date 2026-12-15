"""Generate a deterministic fake contacts file for load testing.

    python scripts/make_fake_contacts.py --count 200000 --out fake_200k.csv

About 1% of rows are deliberately bad and about 1% are duplicates, so the importer's checks are exercised.
Sales Exec values cycle through the usernames given with --execs.
"""
import argparse
import csv
import random

HEADER = ["Account Name", "Company", "First Name", "Last Name", "Email", "Alt Email", "Phone", "Mobile",
          "Alternate Mobile", "Linkedin Url", "Designation", "Company Website", "Location",
          "Company Linekdin URL", "Currency", "Comment", "Sales Exec", "Sales Manager", "IST", "Campaign"]
CITIES = ["Mumbai", "Delhi", "Bengaluru", "Hyderabad", "Chennai", "Pune", "Kolkata", "Ahmedabad"]
CAMPAIGNS = ["Q1 Outbound", "Webinar Leads", "Trade Show", "Referral", "LinkedIn Push"]
TITLES = ["CEO", "CTO", "VP Sales", "Head of Growth", "Founder", "Marketing Manager"]
FIRST = ["Aarav", "Vivaan", "Aditi", "Diya", "Rohan", "Isha", "Kabir", "Meera", "Neel", "Priya"]
LAST = ["Sharma", "Verma", "Iyer", "Reddy", "Patel", "Singh", "Gupta", "Nair", "Das", "Khan"]


def generate(path, count, execs=("bde1", "bde2", "sde1"), seed=42):
    rnd = random.Random(seed)
    emails = []
    with open(path, "w", newline="", encoding="utf-8") as fh:
        w = csv.writer(fh)
        w.writerow(HEADER)
        for i in range(count):
            first, last = rnd.choice(FIRST), rnd.choice(LAST)
            co = f"Company{i % 8000}"
            email = f"{first}.{last}.{i}@{co.lower()}.com".lower()
            emails.append(email)
            mobile = str(rnd.choice("6789")) + "".join(rnd.choice("0123456789") for _ in range(9))
            row = [co, co + " Pvt Ltd", first, last, email, "", "", mobile, "", f"https://www.linkedin.com/in/{first}{last}{i}".lower(),
                   rnd.choice(TITLES), f"{co.lower()}.com", rnd.choice(CITIES), f"https://www.linkedin.com/company/{co.lower()}",
                   "INR", "", execs[i % len(execs)], "", "", rnd.choice(CAMPAIGNS)]
            roll = i % 100
            if roll == 7 and i > 100:
                row[4] = "not-an-email"          # bad row
            elif roll == 13:
                row[7] = "abc"                   # bad phone
            elif roll == 21 and i > 100:
                row[4] = emails[i - 21]          # exact duplicate of an earlier row
            w.writerow(row)


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--count", type=int, default=200_000)
    ap.add_argument("--out", default="fake_contacts.csv")
    ap.add_argument("--execs", default="bde1,bde2,sde1")
    a = ap.parse_args()
    generate(a.out, a.count, tuple(a.execs.split(",")))
    print(f"wrote {a.count} rows to {a.out}")
