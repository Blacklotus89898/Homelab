#!/usr/bin/env python3
"""Check that every image pinned in this repo still resolves, with a linux/amd64 build.

A rebuild pulls every image again. A tag or digest that was deleted upstream (it
happened to authentik's digest on ghcr) only shows up then, as ImagePullBackOff.
This finds it ahead of time. Standard library only; anonymous registry access,
plus GHCR_TOKEN (any token that can read the packages) for private ghcr images.

Usage (from the repo root):
    python3 tools/check-images.py            # check everything, exit 1 on a problem
    python3 tools/check-images.py --list     # only print what would be checked
    python3 tools/check-images.py --helm     # also render every Helm app (needs helm) and check
                                             # the images its chart picks, e.g. Istio's defaults

Scope: `image:` lines in services/, infrastructure/, platform/, apps/, bootstrap/.
Images that Helm charts choose from their own defaults are not covered.
"""
import base64
import json
import os
import pathlib
import re
import subprocess
import sys
import urllib.error
import urllib.request

DIRS = ["services", "infrastructure", "platform", "apps", "bootstrap"]
LINE = re.compile(r"^[ \t]*-?[ \t]*image:[ \t]*(?:&\S+[ \t]+)?[\"']?([^\s\"'#]+)", re.M)
ACCEPT = ", ".join([
    "application/vnd.oci.image.index.v1+json",
    "application/vnd.docker.distribution.manifest.list.v2+json",
    "application/vnd.oci.image.manifest.v1+json",
    "application/vnd.docker.distribution.manifest.v2+json",
])


def refs(root: pathlib.Path) -> dict[str, list[str]]:
    found: dict[str, list[str]] = {}
    for d in DIRS:
        for p in sorted((root / d).rglob("*.y*ml")):
            for ref in LINE.findall(p.read_text(encoding="utf-8", errors="replace")):
                if ref.startswith(("*", "$", "{")) or "/" not in ref and ":" not in ref and "@" not in ref:
                    continue  # YAML alias, template, or not an image
                found.setdefault(ref, []).append(str(p.relative_to(root)).replace("\\", "/"))
    return found


HELM_APP = re.compile(r"repoURL:\s*(\S+)\s+chart:\s*(\S+)\s+targetRevision:\s*\"?([^\s\"]+)\"?(.*?)(?=\n\s*-\s*repoURL:|\Z)", re.S)


def helm_refs(root: pathlib.Path, found: dict[str, list[str]]) -> list[str]:
    """Render each ArgoCD app that uses a Helm chart with our values and add its images.

    Returns the apps whose chart could not be rendered: a chart host that moved or broke
    (Istio's, 2026-12-25) fails the same way an image does, on the next sync.
    """
    failed = []
    for app in sorted((root / "apps").glob("*/application.yaml")):
        text = app.read_text(encoding="utf-8")
        ns = re.search(r"destination:.*?namespace:\s*(\S+)", text, re.S)
        for repo, chart, version, rest in HELM_APP.findall(text):
            if "github.com/" in repo:
                continue
            rel = re.search(r"releaseName:\s*(\S+)", rest)
            vals = re.findall(r"\$values/(\S+)", rest)
            cmd = ["helm", "template", rel.group(1) if rel else app.parent.name, chart,
                   "--repo", repo, "--version", version, "--kube-version", "1.34.5", "--skip-tests"]
            if ns:
                cmd += ["--namespace", ns.group(1)]
            for v in vals:
                cmd += ["-f", str(root / v)]
            r = subprocess.run(cmd, capture_output=True, text=True)
            if r.returncode:
                err = r.stderr.strip().splitlines()
                failed.append(f"{app.parent.name} ({chart} {version} from {repo}): {err[-1] if err else 'helm failed'}")
                continue
            for ref in LINE.findall(r.stdout):
                if "/" in ref or ":" in ref or "@" in ref:
                    found.setdefault(ref, []).append(f"helm:{app.parent.name}")
    return failed


def split(ref: str) -> tuple[str, str, str]:
    name, _, digest = ref.partition("@")
    head, _, tail = name.rpartition(":")
    if head and "/" not in tail:  # drop the tag; a digest, when there is one, wins
        name = head
    ref_part = digest or (tail if head and "/" not in tail else "latest")
    first, _, rest = name.partition("/")
    if rest and ("." in first or ":" in first or first == "localhost"):
        registry, repo = first, rest
    else:
        registry, repo = "registry-1.docker.io", name
    if registry in ("docker.io", "index.docker.io"):
        registry = "registry-1.docker.io"
    if registry == "registry-1.docker.io" and "/" not in repo:
        repo = "library/" + repo
    return registry, repo, ref_part


class Registry:
    def __init__(self):
        self.tokens: dict[tuple[str, str], str] = {}

    def _token(self, challenge: str, registry: str, repo: str) -> str:
        params = dict(re.findall(r'(\w+)="([^"]*)"', challenge))
        url = f"{params['realm']}?service={params.get('service', '')}&scope=repository:{repo}:pull"
        req = urllib.request.Request(url)
        ghcr = os.environ.get("GHCR_TOKEN")
        if ghcr and registry == "ghcr.io":
            req.add_header("Authorization", "Basic " + base64.b64encode(f"token:{ghcr}".encode()).decode())
        with urllib.request.urlopen(req, timeout=30) as r:
            body = json.load(r)
        return body.get("token") or body.get("access_token", "")

    def get(self, registry: str, repo: str, path: str, accept: str = ACCEPT):
        url = f"https://{registry}/v2/{repo}/{path}"
        for _ in range(2):
            req = urllib.request.Request(url, headers={"Accept": accept})
            tok = self.tokens.get((registry, repo))
            if tok:
                req.add_header("Authorization", "Bearer " + tok)
            try:
                with urllib.request.urlopen(req, timeout=30) as r:
                    return r.headers.get("Content-Type", ""), json.load(r)
            except urllib.error.HTTPError as e:
                challenge = e.headers.get("WWW-Authenticate", "")
                if e.code == 401 and challenge.lower().startswith("bearer") and (registry, repo) not in self.tokens:
                    self.tokens[(registry, repo)] = self._token(challenge, registry, repo)
                    continue
                raise
        raise RuntimeError("unauthorized")


OWN = "ghcr.io/blacklotus89898/"  # our private images: unreadable without a token we may not use


def check(reg: Registry, ref: str) -> str | None:
    """None when fine, "skip: ..." when it can't be checked, otherwise what is wrong."""
    registry, repo, tag = split(ref)
    try:
        ctype, m = reg.get(registry, repo, f"manifests/{tag}")
        media = m.get("mediaType") or ctype
        if "index" in media or "manifest.list" in media:
            plats = {(p["platform"].get("os"), p["platform"].get("architecture")) for p in m.get("manifests", []) if "platform" in p}
            return None if ("linux", "amd64") in plats else f"no linux/amd64 (has {sorted(plats)})"
        digest = m.get("config", {}).get("digest")
        if not digest:
            return "manifest without a config"
        _, cfg = reg.get(registry, repo, f"blobs/{digest}", accept="*/*")
        plat = (cfg.get("os"), cfg.get("architecture"))
        return None if plat == ("linux", "amd64") else f"single-platform image for {plat[0]}/{plat[1]}"
    except urllib.error.HTTPError as e:
        if e.code in (401, 403) and f"{registry}/{repo}".startswith(OWN.rstrip("/")) and not os.environ.get("GHCR_TOKEN"):
            return "skip: private, can't check without GHCR_TOKEN"
        return f"HTTP {e.code}" + (" (gone, or private: set GHCR_TOKEN)" if e.code in (401, 403, 404) else "")
    except Exception as e:  # network, bad JSON, unexpected challenge
        return f"error: {e}"


def main() -> int:
    root = pathlib.Path(__file__).resolve().parent.parent
    found = refs(root)
    charts = helm_refs(root, found) if "--helm" in sys.argv else []
    if "--list" in sys.argv:
        for ref, where in sorted(found.items()):
            print(ref, " ".join(sorted(set(where))))
        return 0
    reg, bad, skipped = Registry(), 0, 0
    for c in charts:
        print(f"FAIL chart {c}")
    for ref, where in sorted(found.items()):
        problem = check(reg, ref)
        if problem and problem.startswith("skip"):
            skipped += 1
            print(f"SKIP {ref}: {problem[6:]}")
        elif problem:
            bad += 1
            print(f"FAIL {ref}: {problem}  [{', '.join(sorted(set(where)))}]")
        else:
            print(f"ok   {ref}")
    print(f"{len(found) - bad - skipped}/{len(found)} images resolve with linux/amd64, {bad} failed, {skipped} skipped")
    if charts:
        print(f"{len(charts)} Helm chart(s) could not be rendered")
    return 1 if bad or charts else 0


if __name__ == "__main__":
    sys.exit(main())
