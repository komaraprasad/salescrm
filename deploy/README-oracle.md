# Deploy SalesCRM on Oracle Cloud "Always Free"

You end up with SalesCRM running at `https://<your-domain>` on a free Oracle Cloud server, with PostgreSQL, HTTPS,
nightly database backups and DEBUG off. About 45–60 minutes the first time.

What runs on the server: **nginx** (the web front door and HTTPS) → **gunicorn** (runs Django) → **PostgreSQL** (data).
Everything is in this `deploy/` folder; the script `setup_server.sh` does the server work for you.

> Oracle's free limits and screens change from time to time. If a screen looks different, look for the same words.

---

## 1. Create the free Oracle account (10 min)
1. Go to https://www.oracle.com/cloud/free/ and sign up. A card is needed to verify you; Always Free resources are not charged.
2. Choose a **home region** close to your users (for India: Mumbai or Hyderabad). It can't be changed later.

## 2. Create the free server (10 min)
1. In the Oracle console: **Compute → Instances → Create instance**.
2. **Image:** Canonical **Ubuntu 24.04**.
3. **Shape:** *Ampere* → **VM.Standard.A1.Flex**, **2 OCPUs and 12 GB memory** (inside the Always Free limit).
   If it says "out of capacity", try another availability domain or try again later.
4. **SSH keys:** choose **Generate a key pair** and **download the private key** (a `.key` file). Keep it safe:
   it is the only way into the server. Save it as `C:\Users\<you>\.ssh\salescrm.key`.
5. Click **Create**. When it is *Running*, copy its **Public IP address**.

## 3. Open the web ports in Oracle's network (5 min)
1. On the instance page, click the **Subnet** link → its **Security List** (Default Security List).
2. **Add Ingress Rules**, twice:
   - Source CIDR `0.0.0.0/0`, IP protocol TCP, destination port **80**
   - Source CIDR `0.0.0.0/0`, IP protocol TCP, destination port **443**

(The setup script opens the same ports inside the server; both are needed.)

## 4. Get a free domain name (5 min)
HTTPS needs a name, not just an IP. If you have no domain:
1. Go to https://www.duckdns.org, sign in, and create a subdomain, e.g. `mycrm` → `mycrm.duckdns.org`.
2. Put the server's **Public IP** in its *current ip* box and click **update ip**.

If you own a domain, add an **A record** pointing to the Public IP instead.

## 5. Pack the code on your Windows PC (2 min)
In the VS Code terminal, inside the project folder:
```powershell
powershell -ExecutionPolicy Bypass -File deploy\make_bundle.ps1
```
This creates `salescrm.tar.gz` next to the project folder (without your local database or `.venv`).

## 6. Copy it to the server and run the setup (15 min)
In PowerShell on your PC (replace the IP):
```powershell
icacls $HOME\.ssh\salescrm.key /inheritance:r /grant:r "$($env:USERNAME):R"   # ssh refuses keys others can read
scp -i $HOME\.ssh\salescrm.key ..\salescrm.tar.gz ubuntu@<PUBLIC-IP>:~/
ssh -i $HOME\.ssh\salescrm.key ubuntu@<PUBLIC-IP>
```
Now you are on the server. Run (replace the domain and email):
```bash
mkdir -p ~/salescrm && tar -xzf ~/salescrm.tar.gz -C ~/salescrm
sudo bash ~/salescrm/deploy/setup_server.sh mycrm.duckdns.org you@example.com ~/salescrm.tar.gz
```
It prints `==> 1/9` … `==> 9/9` and ends with **"Done. SalesCRM is running at https://…"**.

## 7. Create the first Admin login
Still on the server, run the command the script printed at the end:
```bash
sudo -u salescrm bash -c 'set -a; . /etc/salescrm.env; set +a; cd /srv/salescrm/app/backend; /srv/salescrm/venv/bin/python manage.py createsuperuser'
```
Open `https://<your-domain>`, log in, and add your team in **Users & settings** (Role + Manager).

**Optional – bring your existing users from your PC** (passwords included, stored as secure hashes):
on your PC, in the `backend` folder, run `python manage.py dumpdata accounts.User --indent 2 -o users.json`, copy `users.json` to the server with
`scp`, then on the server:
```bash
sudo cp ~/users.json /srv/salescrm/app/backend/ && sudo chown salescrm /srv/salescrm/app/backend/users.json
sudo -u salescrm bash -c 'set -a; . /etc/salescrm.env; set +a; cd /srv/salescrm/app/backend; /srv/salescrm/venv/bin/python manage.py loaddata users.json'
sudo rm /srv/salescrm/app/backend/users.json
```

---

## Everyday tasks
| Task | Command (on the server) |
|---|---|
| Is it running? | `sudo systemctl status salescrm` |
| See errors | `sudo journalctl -u salescrm -n 100 --no-pager` |
| Restart | `sudo systemctl restart salescrm` |
| Back up now | `sudo /usr/local/bin/salescrm-backup` (nightly backups at 02:30 are automatic, last 14 kept in `/srv/salescrm/backups`) |
| Install a new version | on the PC run `make_bundle.ps1`, `scp` the new `salescrm.tar.gz`, then `sudo bash ~/salescrm/deploy/update_app.sh ~/salescrm.tar.gz` (it backs up the database first) |
| Restore a backup | `gunzip -c /srv/salescrm/backups/<file>.sql.gz \| sudo -u postgres psql salescrm` |

When installing a new version, unpack the new bundle over `~/salescrm` first (`tar -xzf ~/salescrm.tar.gz -C ~/salescrm`)
so you run the newest `update_app.sh`.

## If something goes wrong
- **Site doesn't open:** check both port rules (step 3), and `sudo systemctl status nginx salescrm`.
- **"Bad Request (400)":** the address you typed is not in `DJANGO_ALLOWED_HOSTS` in `/etc/salescrm.env`.
  Edit it (`sudo nano /etc/salescrm.env`), then `sudo systemctl restart salescrm`.
- **"CSRF verification failed" when logging in:** `DJANGO_CSRF_TRUSTED_ORIGINS` must be `https://<your-domain>`.
- **HTTPS step failed:** the domain must already point to the server's IP (step 4). The script prints the one command
  to retry.
- **"502 Bad Gateway":** the app isn't running; see the errors with `journalctl` above.

## What this setup does for security
DEBUG off, a random secret key and database password (in `/etc/salescrm.env`, readable only by root and the app),
HTTPS with automatic certificate renewal, secure cookies, HSTS, and only ports 22, 80 and 443 open.
Not included: off-server backups (copy `/srv/salescrm/backups` somewhere else now and then), monitoring, and
login rate-limiting.
