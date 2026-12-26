#!/usr/bin/env python3
"""Check that every image pinned in this repo still resolves, with a linux/amd64 build.

A rebuild pulls every image again. A tag or digest that was deleted upstream (it
happened to authentik's digest on ghcr) only shows up then, as ImagePullBackOff.
This finds it ahead of time. Standard library only; anonymous registry access,
plus GHCR_TOKEN (any token that can read the packages) for private ghcr images.

Usage (from the repo root):
    python3 tools/check-images.py            # check everything, exit 1 on a problem
    python3 tools/check-images.py --list     # only print what would be checked

Scope: `image:` lines in services/, infrastructure/, platform/, apps/, bootstrap/.
Images that Helm charts choose from their own defaults are not covered.
"""
import base64
import json
import os
import pathlib
import re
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
    if "--list" in sys.argv:
        for ref, where in sorted(found.items()):
            print(ref, " ".join(sorted(set(where))))
        return 0
    reg, bad, skipped = Registry(), 0, 0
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
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
