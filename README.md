# SecMon — Automated Misconfiguration Detection & Security Assessment System

Design and Implementation of an Automated System for Detecting Misconfigurations
and Assessing Security in Cloud and Network Environments.

This is a full working rebuild of the system described in the project brief:
Flask web app with authentication + RBAC, a 10-entity relational database, an
asset registry, pluggable detection modules (including a real Lynis
integration), a risk-scoring engine, a scheduler for recurring scans, PDF/HTML
reporting, and an immutable audit log.

## 1. Architecture

```
Browser
  |
Flask app (auth + RBAC) ---- APScheduler (recurring ScanJobs)
  |
Scan Orchestrator (app/scanning/orchestrator.py)
  |
  +-- Connector (SSH via paramiko, or local subprocess for 127.0.0.1)
  |
  +-- Detection modules (app/scanners/*)
  |     port_scan | firewall | user_audit | password_policy | lynis | cloud
  |
Risk Engine (severity x asset criticality -> 0-100 score)
  |
SQLite database (10 entities, see below)
  |
Reporting (PDF via reportlab, HTML export) + Audit Log
```

### The 10 database entities (`app/models.py`)

1. **User** – login accounts
2. **Role** – RBAC role (Administrator / Security Analyst / Viewer, seeded by `seed.py`)
3. **Permission** – fine-grained permission codes (e.g. `asset.create`, `scan.execute`)
4. **Asset** – the asset registry (target systems / cloud accounts)
5. **Credential** – SSH connection details for an asset, stored separately from Asset
6. **ScanJob** – a saved, optionally scheduled scan configuration
7. **Scan** – one execution/run instance of a ScanJob (or a manual quick scan)
8. **Finding** – a single detected misconfiguration, including its recommendation
9. **Report** – a generated PDF/HTML export tied to a Scan
10. **AuditLog** – immutable trail of every state-changing action

`user_roles` and `role_permissions` are many-to-many association tables that
implement RBAC on top of #1–#3.

## 2. Detection modules

| Module | Category | Example checks |
|---|---|---|
| `port_scan` | Network | Open Telnet (23), FTP (21), SMB, RDP, Redis, MongoDB |
| `firewall` | Network | Host firewall (ufw/firewalld) disabled |
| `user_audit` | User Security | Excessive sudo/wheel members, never-logged-in accounts |
| `password_policy` | Password Policy | `PASS_MIN_LEN`, `PASS_MAX_DAYS` from `/etc/login.defs` |
| `lynis` | Cloud/System hardening | Runs a real `lynis audit system` on the target and parses `lynis-report.dat` warnings/suggestions |
| `cloud` | Cloud (AWS) | Public S3 buckets, open security groups, public SSH (0.0.0.0/0) via boto3 |

Each module returns a list of `RawFinding` objects; a failure in one module
never aborts the whole scan (it's caught and logged as an Info finding
instead).

## 3. Setup

```bash
cd secmon
python3 -m venv venv
source venv/bin/activate
pip install -r requirements.txt

# Creates roles/permissions and an initial admin user
python seed.py
# -> Created admin user -> username: admin  password: ChangeMe123!

python run.py
# App runs at http://localhost:5000 — sign in and change the admin password
# immediately (Users -> admin -> Edit).
```

The database file and generated reports are written under `instance/`
(created automatically). To reset everything, stop the app and delete
`instance/secmon.db`.

## 4. Building the lab to scan against

This mirrors the original lab plan: a Kali/assessment box running SecMon,
and a deliberately misconfigured Ubuntu VM as the target.

1. **VirtualBox**, two VMs on the same host-only/internal network:
   - VM1 — Ubuntu Server (target), 2 CPU / 4GB RAM / 40GB disk
   - VM2 — Kali Linux or any Linux host (runs SecMon), 2 CPU / 4GB RAM
2. On the target VM, install Lynis so the `lynis` module has something to run:
   ```bash
   sudo apt update && sudo apt install lynis nmap -y
   ```
3. Intentionally introduce the misconfigurations you want to detect, e.g.:
   ```bash
   sudo apt install telnetd -y          # Telnet on 23
   sudo ufw disable                     # firewall check
   sudo useradd adminuser && sudo usermod -aG sudo adminuser   # sudo audit
   sudo sed -i 's/PASS_MIN_LEN.*/PASS_MIN_LEN\t4/' /etc/login.defs  # weak password policy
   ```
4. In SecMon, go to **Asset Registry → Register asset**, enter the target's
   IP and an SSH username with sudo rights (key-based auth recommended —
   point `secret_reference` at the private key file's path on the machine
   running SecMon).
5. Click **Run quick scan** from the asset page, or create a **Scan Job**
   under Scanning → Scan Jobs to run the same modules on a cron schedule
   (e.g. `0 2 * * *` for daily at 02:00).

## 5. RBAC

Three roles are seeded by `seed.py`:

- **Administrator** — full access, including user/role management and the audit log
- **Security Analyst** — manage assets, create/run scans, triage findings, generate reports
- **Viewer** — read-only: view assets, scans, and download reports

Permissions are enforced with the `@permission_required(code)` decorator
(`app/auth/decorators.py`) on every route.

## 6. Reports & audit log

- **Report generation**: from a completed scan's detail page, generate a PDF
  (via `reportlab`) or a self-contained HTML export. Both are written to
  `instance/reports/` and downloadable from the UI.
- **Audit log**: every login, asset change, scan trigger, finding triage
  action, and report generation is written to `AuditLog` and viewable under
  Administration → Audit Log (Administrator/Analyst with `audit.view`).

## 7. Notes on the AWS `cloud` module

`app/scanners/cloud_checker.py` uses `boto3` with credentials resolved the
standard AWS way (environment variables, `~/.aws/credentials`, or an
instance role) — never stored in the SecMon database. If `boto3` isn't
installed or no credentials are configured, the module degrades gracefully
to a single informational finding rather than failing the scan.

## 8. What this system intentionally does NOT do

Per the original project scope: no penetration testing, no exploitation of
discovered vulnerabilities, no AI-based threat hunting, and it does not aim
to replace commercial tools like Nessus or Prisma Cloud. It detects
misconfigurations, scores their risk, and recommends remediation.
