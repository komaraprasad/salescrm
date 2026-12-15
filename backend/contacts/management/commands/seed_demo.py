"""Create demo users (one per role), campaigns, ~50 contacts, deals and notes.

    python manage.py seed_demo

Passwords are random and printed ONCE. Pass --password to choose your own (e.g. for a local demo).
"""
import random
import secrets

from django.core.management.base import BaseCommand

from accounts.models import User
from accounts.roles import Role
from activities.models import Activity
from contacts.models import Campaign, Contact, Location
from pipeline.models import Deal, Stage

FIRST = ["Aarav", "Vivaan", "Aditi", "Diya", "Rohan", "Isha", "Kabir", "Meera", "Neel", "Priya"]
LAST = ["Sharma", "Verma", "Iyer", "Reddy", "Patel", "Singh", "Gupta", "Nair", "Das", "Khan"]
COMPANIES = ["Acme Retail", "Zenith Foods", "Bluepeak Tech", "Orbit Logistics", "Nova Pharma", "Kiran Textiles"]


class Command(BaseCommand):
    help = "Create demo users and sample data"

    def add_arguments(self, parser):
        parser.add_argument("--password", help="Use this password for every demo user (local demos only)")

    def handle(self, *args, **opts):
        rnd = random.Random(7)
        if User.objects.filter(username="ceo").exists():
            self.stdout.write("Demo data already exists; nothing changed.")
            return
        pw_for = lambda: opts["password"] or secrets.token_urlsafe(9)
        creds = []
        make = lambda username, role, first, manager=None: self._user(username, role, first, manager, pw_for(), creds)
        ceo = make("ceo", Role.ADMIN, "Chief")
        head = make("saleshead", Role.SALES_HEAD, "Sana")
        sde = make("sde1", Role.SDE, "Sam", head)
        bde1 = make("bde1", Role.BDE, "Bela", head)
        bde2 = make("bde2", Role.BDE, "Bhanu", head)
        camps = [Campaign.objects.create(name=n) for n in ("Q1 Outbound", "Webinar Leads", "Trade Show")]
        locs = [Location.objects.create(name=n) for n in ("Mumbai", "Delhi", "Bengaluru", "Pune")]
        stages = list(Stage.objects.all())
        owners = [sde, bde1, bde2]
        for i in range(50):
            f, l, co = rnd.choice(FIRST), rnd.choice(LAST), rnd.choice(COMPANIES)
            c = Contact.objects.create(
                account_name=co, company=co + " Pvt Ltd", first_name=f, last_name=l, email=f"{f}.{l}.{i}@demo-{i % 6}.example".lower(),
                mobile="9" + "".join(rnd.choice("0123456789") for _ in range(9)), designation=rnd.choice(["CEO", "CTO", "Head of Sales"]),
                company_website=f"demo-{i % 6}.example", location=rnd.choice(locs), currency="INR", campaign=rnd.choice(camps),
                sales_exec=owners[i % 3], linkedin_url=f"linkedin.com/in/{f}{l}{i}".lower())
            if i % 2 == 0:
                d = Deal.objects.create(contact=c, title=f"{co} rollout", value=rnd.choice([25000, 60000, 120000, 450000]), stage=rnd.choice(stages), owner=c.sales_exec)
                if d.stage.is_won or d.stage.is_lost:
                    d.move_to(d.stage)
            if i % 4 == 0:
                Activity.objects.create(contact=c, kind="note", body="Intro call done; asked for pricing.", created_by=c.sales_exec)
        self.stdout.write(self.style.SUCCESS("Demo data created. Log-in details (shown once, save them):"))
        for username, role, pw in creds:
            self.stdout.write(f"  {username:10} {role:11} password: {pw}")

    def _user(self, username, role, first, manager, pw, creds):
        u = User.objects.create_user(username, password=pw, role=role, first_name=first, manager=manager)
        creds.append((username, role, pw))
        return u
