"""Updates from GitHub Releases: the framework itself (repo in config "update_repo") and the plugins
(a plugin's "repo" in plugin.json; installable plugins = repos of "plugin_org" with the "plugin_topic" topic).

Version: YY.MM.DDBBB, e.g. 26.11.30001 = 2026-11-30, build 001 of the day; it is also the release tag.
A release has one .zip asset made by release.ps1 (git archive of the tagged commit, files at the zip root); the
framework's release also has the installer (ParaFactor-Board-Setup-<version>.exe). An installed copy (Program Files)
is updated by running that installer, a portable copy by extracting the zip over its folder.
A folder with a .git directory is a developer copy and is never overwritten.
"""

import json
import os
import re
import shutil
import ssl
import tempfile
import urllib.error
import urllib.request
import zipfile
from dataclasses import dataclass
from pathlib import Path, PurePosixPath

API = "https://api.github.com"
VERSION_RE = re.compile(r"v?(\d{2})\.(\d{2})\.(\d{2})(\d{3})")
FRAMEWORK_KEEP = ("plugins/", ".venv/", ".godot-bin/", "core/config.json")   # never overwritten by an update
SETUP_ARGS = "/SILENT /SUPPRESSMSGBOXES /NORESTART"   # the installer starts the program again (board.iss [Run])
TIMEOUT = 15


@dataclass
class Release:
    repo: str
    version: str
    zip_url: str
    notes: str = ""
    page: str = ""
    setup_url: str = ""       # the installer exe, only in the framework's releases


def parse_version(text):
    """(year, month, day, build) or None."""
    m = VERSION_RE.fullmatch((text or "").strip())
    return tuple(int(g) for g in m.groups()) if m else None


def is_newer(candidate, current):
    """True if candidate is a valid version above current; an unknown current version is always older."""
    new = parse_version(candidate)
    return new is not None and new > (parse_version(current) or (0, 0, 0, 0))


def next_version(day, existing):
    """The next version for date `day` given the existing tags, e.g. 26.11.30001, 26.11.30002, ..."""
    prefix = day.strftime("%y.%m.%d")
    builds = [v[3] for v in map(parse_version, existing) if v and "%02d.%02d.%02d" % v[:3] == prefix]
    return f"{prefix}{max(builds, default=0) + 1:03d}"


def is_dev_copy(folder):
    return (Path(folder) / ".git").exists()


def read_version_file(root):
    try:
        return (Path(root) / "VERSION").read_text(encoding="utf-8").strip()
    except OSError:
        return ""


def ssl_context():
    """HTTPS checked through Windows (truststore): a fresh Windows downloads a missing root certificate only when
    Windows itself checks, Python's own check fails there with CERTIFICATE_VERIFY_FAILED. Not injected globally,
    that breaks pip's own truststore in the same process."""
    try:
        import truststore
    except ImportError:
        return ssl.create_default_context()
    return truststore.SSLContext(ssl.PROTOCOL_TLS_CLIENT)


def _get_json(url):
    req = urllib.request.Request(url, headers={"Accept": "application/vnd.github+json", "User-Agent": "ParaFactor-Board"})
    with urllib.request.urlopen(req, timeout=TIMEOUT, context=ssl_context()) as r:
        return json.loads(r.read().decode("utf-8"))


def release_from_json(repo, data):
    tag = data.get("tag_name") or ""
    assets = data.get("assets") or []
    asset = next((a for a in assets if a.get("name", "").lower().endswith(".zip")), None)
    setup = next((a for a in assets if a.get("name", "").lower().endswith(".exe") and "setup" in a["name"].lower()), None)
    if not parse_version(tag) or asset is None:
        return None
    return Release(repo=repo, version=tag.lstrip("v"), zip_url=asset["browser_download_url"],
                   notes=data.get("body") or "", page=data.get("html_url") or "",
                   setup_url=setup["browser_download_url"] if setup else "")


def latest_release(repo):
    """The latest release of owner/name, or None if it has none (or no zip asset)."""
    try:
        return release_from_json(repo, _get_json(f"{API}/repos/{repo}/releases/latest"))
    except urllib.error.HTTPError as e:
        if e.code == 404:
            return None
        raise


def catalog_from_json(repos, topic):
    """[(full_name, description)] of the plugin repos in a /orgs/<org>/repos answer."""
    return sorted((r["full_name"], r.get("description") or "") for r in repos
                  if topic in (r.get("topics") or []) and not r.get("archived"))


def catalog(org, topic):
    return catalog_from_json(_get_json(f"{API}/orgs/{org}/repos?per_page=100"), topic)


def download(url, dest):
    req = urllib.request.Request(url, headers={"User-Agent": "ParaFactor-Board"})
    with urllib.request.urlopen(req, timeout=TIMEOUT, context=ssl_context()) as r, open(dest, "wb") as f:
        shutil.copyfileobj(r, f)
    return Path(dest)


def _kept(name, keep):
    return any(name == k or (k.endswith("/") and name.startswith(k)) for k in keep)


def apply_zip(zip_path, target, keep=()):
    """Extract over target, skipping paths in keep ("dir/" or "file"); returns the written relative paths."""
    target = Path(target).resolve()
    written = []
    with zipfile.ZipFile(zip_path) as z:
        for info in z.infolist():
            name = PurePosixPath(info.filename).as_posix()
            if info.is_dir() or _kept(name, keep):
                continue
            dest = (target / name).resolve()
            if not dest.is_relative_to(target):
                raise ValueError(f"unsafe path in the zip: {info.filename}")
            dest.parent.mkdir(parents=True, exist_ok=True)
            with z.open(info) as src, open(dest, "wb") as out:
                shutil.copyfileobj(src, out)
            written.append(name)
    return written


def merge_config(zip_path, config_file):
    """Adds the keys of the release's core/config.json that are missing locally; the user's values stay."""
    with zipfile.ZipFile(zip_path) as z:
        try:
            new = json.loads(z.read("core/config.json").decode("utf-8"))
        except KeyError:
            return
    config_file = Path(config_file)
    try:
        cur = json.loads(config_file.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        cur = {}
    missing = {k: v for k, v in new.items() if k not in cur}
    if missing or not config_file.is_file():
        config_file.parent.mkdir(parents=True, exist_ok=True)
        config_file.write_text(json.dumps({**cur, **missing}, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def _with_download(release, action):
    with tempfile.TemporaryDirectory() as tmp:
        zip_path = download(release.zip_url, Path(tmp) / f"{release.version}.zip")
        return action(zip_path)


def update_framework(root, release, installed=False):
    """Portable copy: the zip goes over root. Installed copy: the installer is downloaded and started (it asks for
    admin rights and starts the program again); the caller must quit right after, so it can replace the files."""
    root = Path(root)
    if is_dev_copy(root):
        raise RuntimeError("developer copy (git): update it with git")
    if installed:
        run_installer(release)
        return

    def apply(zip_path):
        apply_zip(zip_path, root, keep=FRAMEWORK_KEEP)
        merge_config(zip_path, root / "core" / "config.json")
    _with_download(release, apply)


def run_installer(release):
    if not release.setup_url:
        raise RuntimeError(f"the release {release.version} has no installer")
    setup = download(release.setup_url, Path(tempfile.gettempdir()) / f"ParaFactor-Board-Setup-{release.version}.exe")
    os.startfile(str(setup), arguments=SETUP_ARGS)   # ShellExecute: shows the UAC prompt; cancelling it raises OSError


def plugin_folder(plugins_dir, repo):
    return Path(plugins_dir) / repo.split("/")[-1]


def install_plugin(plugins_dir, release):
    """Install or update a plugin from its release into plugins/<repo name>; returns the folder."""
    folder = plugin_folder(plugins_dir, release.repo)
    if is_dev_copy(folder):
        raise RuntimeError("developer copy (git): update it with git")
    folder.mkdir(parents=True, exist_ok=True)
    _with_download(release, lambda zip_path: apply_zip(zip_path, folder))
    return folder
