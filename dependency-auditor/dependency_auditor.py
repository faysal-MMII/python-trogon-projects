import click
import json
import subprocess
import requests
from pathlib import Path
from datetime import datetime
from packaging.version import Version
from trogon import tui

def parse_requirements(file_path):
    """Parse a requirements.txt file into a list of packages"""
    packages = []
    with open(file_path) as f:
        for line in f:
            line = line.strip()
            if not line or line.startswith("#"):
                continue
            if ">=" in line:
                name, version = line.split(">=", 1)
                packages.append({"name": name.strip(), "version": version.strip(), "pin": ">="})
            elif "==" in line:
                name, version = line.split("==", 1)
                packages.append({"name": name.strip(), "version": version.strip(), "pin": "=="})
            elif "<=" in line:
                name, version = line.split("<=", 1)
                packages.append({"name": name.strip(), "version": version.strip(), "pin": "<="})
            else:
                packages.append({"name": line.strip(), "version": None, "pin": None})
    return packages

def get_pypi_info(package_name):
    """Fetch package info from PyPI"""
    try:
        response = requests.get(f"https://pypi.org/pypi/{package_name}/json", timeout=5)
        if response.status_code == 200:
            return response.json()
    except requests.exceptions.RequestException:
        pass
    return None

def get_installed_packages():
    """Get all installed packages via pip"""
    result = subprocess.run(
        ["pip", "list", "--format=json"],
        capture_output=True, text=True
    )
    if result.returncode == 0:
        return {p["name"].lower(): p["version"] for p in json.loads(result.stdout)}
    return {}

@tui()
@click.group()
def cli():
    """📦 Dependency Auditor - Scan and analyze your Python dependencies"""
    pass

@cli.command()
@click.option("--file", "-f", default="requirements.txt", help="Requirements file to scan")
@click.option("--output", "-o", default=None, help="Save report to file")
def outdated(file, output):
    """Check for outdated packages"""
    req_file = Path(file)
    if not req_file.exists():
        click.echo(f"❌ File not found: {file}", err=True)
        return

    packages = parse_requirements(req_file)
    click.echo(f"🔍 Checking {len(packages)} packages for updates...\n")

    results = []
    for pkg in packages:
        name = pkg["name"]
        current = pkg["version"]

        info = get_pypi_info(name)
        if not info:
            click.echo(f"⚠️  Could not fetch info for: {name}")
            continue

        latest = info["info"]["version"]

        if current and current != latest:
            try:
                is_outdated = Version(current) < Version(latest)
            except Exception:
                is_outdated = current != latest

            if is_outdated:
                click.echo(f"⬆️  {name}: {current} → {latest}")
                results.append({"package": name, "current": current, "latest": latest})
            else:
                click.echo(f"✅ {name}: {current} (up to date)")
        else:
            click.echo(f"✅ {name}: {current or 'unpinned'}")

    click.echo(f"\n📊 Summary: {len(results)} outdated package(s) found")

    if output and results:
        with open(output, "w") as f:
            json.dump(results, f, indent=2)
        click.echo(f"💾 Report saved to {output}")

@cli.command()
@click.option("--file", "-f", default="requirements.txt", help="Requirements file to scan")
def licenses(file):
    """Check licenses of all dependencies"""
    req_file = Path(file)
    if not req_file.exists():
        click.echo(f"❌ File not found: {file}", err=True)
        return

    packages = parse_requirements(req_file)
    click.echo(f"📜 Checking licenses for {len(packages)} packages...\n")

    license_summary = {}

    for pkg in packages:
        name = pkg["name"]
        info = get_pypi_info(name)

        if not info:
            click.echo(f"⚠️  Could not fetch info for: {name}")
            continue

        license_type = info["info"].get("license") or "Unknown"
        if len(license_type) > 40:
            license_type = license_type[:40] + "..."

        license_summary[name] = license_type
        click.echo(f"  {name}: {license_type}")

    click.echo(f"\n📊 License breakdown:")
    click.echo("=" * 40)
    unique_licenses = {}
    for name, lic in license_summary.items():
        unique_licenses[lic] = unique_licenses.get(lic, 0) + 1

    for lic, count in sorted(unique_licenses.items(), key=lambda x: -x[1]):
        click.echo(f"  {lic}: {count} package(s)")

@cli.command()
@click.option("--file", "-f", default="requirements.txt", help="Requirements file to scan")
def vulnerabilities(file):
    """Scan for known vulnerabilities using pip-audit"""
    req_file = Path(file)
    if not req_file.exists():
        click.echo(f"❌ File not found: {file}", err=True)
        return

    click.echo("🔐 Running vulnerability scan...\n")

    try:
        result = subprocess.run(
            ["pip-audit", "-r", file, "--format=json"],
            capture_output=True, text=True
        )
        if result.returncode == 0:
            data = json.loads(result.stdout)
            vulns = [d for d in data.get("dependencies", []) if d.get("vulns")]

            if not vulns:
                click.echo("✅ No known vulnerabilities found!")
            else:
                click.echo(f"⚠️  Found vulnerabilities in {len(vulns)} package(s):\n")
                for dep in vulns:
                    for vuln in dep["vulns"]:
                        click.echo(f"💀 {dep['name']} {dep['version']}")
                        click.echo(f"   ID: {vuln['id']}")
                        click.echo(f"   Fix: {vuln.get('fix_versions', 'No fix available')}\n")
        else:
            click.echo("⚠️  pip-audit not installed. Run: pip install pip-audit")
    except FileNotFoundError:
        click.echo("⚠️  pip-audit not installed. Run: pip install pip-audit")

@cli.command()
@click.option("--file", "-f", default="requirements.txt", help="Requirements file to scan")
def summary(file):
    """Full dependency summary report"""
    req_file = Path(file)
    if not req_file.exists():
        click.echo(f"❌ File not found: {file}", err=True)
        return

    packages = parse_requirements(req_file)
    installed = get_installed_packages()

    pinned = [p for p in packages if p["version"]]
    unpinned = [p for p in packages if not p["version"]]
    missing = [p for p in packages if p["name"].lower() not in installed]

    click.echo("\n📦 Dependency Summary")
    click.echo("=" * 50)
    click.echo(f"  Total packages:   {len(packages)}")
    click.echo(f"  Pinned versions:  {len(pinned)}")
    click.echo(f"  Unpinned:         {len(unpinned)}")
    click.echo(f"  Not installed:    {len(missing)}")

    if unpinned:
        click.echo(f"\n⚠️  Unpinned packages:")
        for p in unpinned:
            click.echo(f"   - {p['name']}")

    if missing:
        click.echo(f"\n❌ Not installed:")
        for p in missing:
            click.echo(f"   - {p['name']}")

    click.echo(f"\n✅ Audit complete: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")

@cli.command()
@click.option("--file", "-f", default="requirements.txt", help="Requirements file")
@click.option("--output", "-o", default="pinned_requirements.txt", help="Output file")
def pin(file, output):
    """Pin all unpinned packages to their currently installed versions"""
    req_file = Path(file)
    if not req_file.exists():
        click.echo(f"❌ File not found: {file}", err=True)
        return

    installed = get_installed_packages()
    packages = parse_requirements(req_file)

    lines = []
    pinned_count = 0

    for pkg in packages:
        name = pkg["name"]
        if not pkg["version"]:
            version = installed.get(name.lower())
            if version:
                lines.append(f"{name}=={version}")
                pinned_count += 1
                click.echo(f"📌 Pinned {name}=={version}")
            else:
                lines.append(name)
                click.echo(f"⚠️  Could not pin {name} (not installed)")
        else:
            lines.append(f"{name}{pkg['pin']}{pkg['version']}")

    with open(output, "w") as f:
        f.write("\n".join(lines))

    click.echo(f"\n✅ Pinned {pinned_count} packages → {output}")

if __name__ == "__main__":
    cli()