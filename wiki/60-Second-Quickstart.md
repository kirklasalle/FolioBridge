# 60-Second Quickstart

![Meridian Control Center — Noir](assets/control_center_noir.png)

FolioBridge requires **Python 3.11+** and **zero third-party pip packages**.

## Step 1 — Run the 5-Project Demo Portfolio (`< 2 seconds`)

```bash
git clone https://github.com/kirklasalle/FolioBridge.git
cd FolioBridge
PYTHONPATH=src python -m foliobridge demo
```

Inspect the seeded demo portfolio immediately:

```bash
PYTHONPATH=src python -m foliobridge status
PYTHONPATH=src python -m foliobridge tasks
PYTHONPATH=src python -m foliobridge memory --search "VRAM"
```

## Step 2 — Initialize on Your Real Projects Folder

```bash
PYTHONPATH=src python -m foliobridge init /path/to/your/projects \
  --name "My Engineering Portfolio" \
  --operator "Your Name" \
  --wip-limit 3
```

FolioBridge auto-discovers your repositories, counts code and test files, detects `github/spec-kit` `.specify/` directories, creates starter briefs inside a private `.foliobridge/` directory, and leaves your source repos completely untouched.

## Step 3 — Profile Your Host Silicon

```bash
PYTHONPATH=src python -m foliobridge probe --markdown
```

Next: read **[Architecture & Design](Architecture-and-Design)** or **[UKS & Compounding Memory](UKS-and-Compounding-Memory)**.
