#!/usr/bin/env python3
"""Merge the six BOS fork .mpp bundles into one all-in-one bundle.

Priority order matters: the first bundle wins entry conflicts and its
classes.dex becomes classes.dex, the next classes2.dex, and so on
(Android multidex; duplicate shared-library classes resolve to the
first dex). Morphe official first (shared util/gson), hxreborn second
(its AppCompatibilities is a superset of HushFacebook's).
META-INF/morphe/patch-classes is dropped so the loader scans all
classes instead of only the three indexed bundles' classes.
"""
import json, os, re, sys, urllib.request, zipfile
import xml.etree.ElementTree as ET

OWNER = "blazeaaa398-coder"
SOURCES = ["morphe-patches", "hxreborn-morphe-patches", "BOS-Hushfacebook",
           "BOS-piko", "bearinmindcat-morphe-patches", "PixelBoard"]
VERSION = os.environ.get("VERSION", "1.0.0")
TOKEN = os.environ.get("GH_TOKEN", "")

def get(url):
    req = urllib.request.Request(url, headers={"Accept": "application/vnd.github+json",
        "User-Agent": "BOS-patches-all", **({"Authorization": f"Bearer {TOKEN}"} if TOKEN else {})})
    with urllib.request.urlopen(req) as r:
        return r.read()

def latest(repo):
    rel = json.loads(get(f"https://api.github.com/repos/{OWNER}/{repo}/releases/latest"))
    assets = {a["name"]: a["browser_download_url"] for a in rel["assets"]}
    mpp = next(u for n, u in assets.items() if n.endswith(".mpp"))
    lst = assets.get("patches-list.json")
    return rel["tag_name"], mpp, lst

def merge_strings(blobs):
    root = ET.Element("resources"); seen = set()
    for b in blobs:
        for el in ET.fromstring(b):
            name = el.get("name")
            if name and name not in seen:
                seen.add(name); root.append(el)
    return ET.tostring(root, encoding="utf-8", xml_declaration=True)

def main():
    out_entries = {}   # name -> bytes
    shared_strings = []
    patches, versions = [], {}
    dex_index = 0
    for repo in SOURCES:
        tag, mpp_url, list_url = latest(repo)
        versions[repo] = tag
        path = f"/tmp/{repo}.mpp"
        with open(path, "wb") as f: f.write(get(mpp_url))
        if list_url:
            patches += json.loads(get(list_url)).get("patches", [])
        with zipfile.ZipFile(path) as z:
            for name in z.namelist():
                if name.endswith("/"): continue
                if name == "META-INF/morphe/patch-classes": continue
                if re.match(r"META-INF/.*\.(SF|RSA|EC|DSA)$", name): continue
                data = z.read(name)
                if name == "classes.dex":
                    dex_index += 1
                    out_entries["classes.dex" if dex_index == 1 else f"classes{dex_index}.dex"] = data
                elif name == "addresources/values/shared/strings.xml":
                    shared_strings.append(data)
                elif name == "META-INF/MANIFEST.MF":
                    continue
                elif name not in out_entries:
                    out_entries[name] = data
        print(repo, tag, "ok")
    if shared_strings:
        out_entries["addresources/values/shared/strings.xml"] = merge_strings(shared_strings)
    manifest = (
        "Manifest-Version: 1.0\r\n"
        "Name: BOS All Patches\r\n"
        "Description: BOS all-in-one bundle: Morphe, hxreborn, HushFacebook, Piko, bearinmind, PixelBoard\r\n"
        f"Version: {VERSION}\r\n"
        f"Source: https://github.com/{OWNER}/BOS-patches-all\r\n"
        "Author: BOS\r\n"
        "License: GNU General Public License v3.0\r\n"
        "Patcher-Version: 2.9.0\r\n\r\n").encode()
    mpp_name = f"patches-{VERSION}.mpp"
    with zipfile.ZipFile(mpp_name, "w", zipfile.ZIP_DEFLATED) as z:
        z.writestr("META-INF/MANIFEST.MF", manifest)
        for name in sorted(out_entries):
            z.writestr(name, out_entries[name])
    # Dedupe patches by name+packages, keep first
    seen, uniq = set(), []
    for p in patches:
        key = (p.get("name"), json.dumps(p.get("compatiblePackages"), sort_keys=True))
        if key not in seen: seen.add(key); uniq.append(p)
    with open("patches-list.json", "w") as f:
        json.dump({"version": VERSION, "patches": uniq}, f, indent=2)
    with open("versions.json", "w") as f: json.dump(versions, f, indent=2)
    print(mpp_name, os.path.getsize(mpp_name), "entries", len(out_entries)+1,
          "dex", dex_index, "patches", len(uniq), versions)

if __name__ == "__main__":
    main()
