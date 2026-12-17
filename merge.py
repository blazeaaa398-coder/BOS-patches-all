#!/usr/bin/env python3
"""Merge the six BOS fork .mpp bundles into one all-in-one bundle.

Priority order matters: the first bundle wins entry conflicts and its
classes.dex becomes classes.dex, the next classes2.dex, and so on
(Android multidex; duplicate shared-library classes resolve to the
first dex). Morphe official first (shared util/gson), hxreborn second
(its AppCompatibilities is a superset of HushFacebook's).
META-INF/morphe/patch-classes MUST be present: patcher 2.9 loads only
the classes the index names, and a bundle without an index shows
0 patches in Morphe Manager (v1.0.0 bug). The merged index is the
union of the indexed bundles' indexes plus, for bundles built with an
older patcher that wrote no index (Piko, bearinmind, PixelBoard),
every class declaring a Patch-typed field, derived by parsing the
.class field table. That derivation reproduces the upstream index
almost exactly on the indexed bundles (463/466, 1071/1073, 181/181).
"""
import json, os, re, struct, sys, time, urllib.request, zipfile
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


def patch_holder_classes(z):
    """Classes declaring a field of a Patch type, from .class field tables."""
    holders = set()
    for name in z.namelist():
        if not name.endswith(".class"):
            continue
        data = z.read(name)
        if data[:4] != b"\xca\xfe\xba\xbe":
            continue
        try:
            pos = 8
            cp_count = struct.unpack_from(">H", data, pos)[0]; pos += 2
            cp = [None] * cp_count
            i = 1
            while i < cp_count:
                tag = data[pos]; pos += 1
                if tag == 1:
                    ln = struct.unpack_from(">H", data, pos)[0]; pos += 2
                    cp[i] = data[pos:pos + ln].decode("utf-8", "replace"); pos += ln
                elif tag in (7, 8, 16, 19, 20):
                    cp[i] = (tag, struct.unpack_from(">H", data, pos)[0]); pos += 2
                elif tag in (9, 10, 11, 12, 17, 18):
                    pos += 4
                elif tag in (3, 4):
                    pos += 4
                elif tag in (5, 6):
                    pos += 8; i += 1
                elif tag == 15:
                    pos += 3
                else:
                    raise ValueError(tag)
                i += 1
            pos += 6  # access, this, super
            ic = struct.unpack_from(">H", data, pos)[0]; pos += 2 + 2 * ic
            fc = struct.unpack_from(">H", data, pos)[0]; pos += 2
            for _ in range(fc):
                _fa, _fn, fd, ac = struct.unpack_from(">HHHH", data, pos); pos += 8
                desc = cp[fd] if isinstance(cp[fd], str) else ""
                if desc.startswith("Lapp/morphe/patcher/patch/") and "Patch;" in desc:
                    holders.add(name[:-6].replace("/", "."))
                for _ in range(ac):
                    pos += 2
                    ln = struct.unpack_from(">I", data, pos)[0]; pos += 4 + ln
        except Exception:
            continue
    return holders

def manifest_bytes(version):
    # JAR manifest lines are at most 72 bytes; longer values continue
    # on lines starting with a single space.
    attrs = [
        ("Manifest-Version", "1.0"),
        ("Name", "BOS All Patches"),
        ("Description", "BOS all-in-one bundle: Morphe, hxreborn, "
                        "HushFacebook, Piko, bearinmind, PixelBoard"),
        ("Version", version),
        ("Timestamp", str(int(time.time() * 1000))),
        ("Source", f"https://github.com/{OWNER}/BOS-patches-all"),
        ("Author", "BOS"),
        ("Contact", f"https://github.com/{OWNER}/BOS-patches-all/issues"),
        ("Website", f"https://github.com/{OWNER}/BOS-patches-all"),
        ("License", "GNU General Public License v3.0"),
        ("Patcher-Version", "2.9.0"),
    ]
    lines = []
    for key, value in attrs:
        line = f"{key}: {value}"
        while len(line.encode()) > 72:
            cut = 72
            while len(line[:cut].encode()) > 72:
                cut -= 1
            lines.append(line[:cut])
            line = " " + line[cut:]
        lines.append(line)
    return ("\r\n".join(lines) + "\r\n\r\n").encode()

def main():
    out_entries = {}   # name -> bytes
    shared_strings = []
    patches, versions = [], {}
    patch_classes, max_class_version = set(), 0
    dex_index = 0
    for repo in SOURCES:
        tag, mpp_url, list_url = latest(repo)
        versions[repo] = tag
        path = f"/tmp/{repo}.mpp"
        with open(path, "wb") as f: f.write(get(mpp_url))
        if list_url:
            patches += json.loads(get(list_url)).get("patches", [])
        with zipfile.ZipFile(path) as z:
            if "META-INF/morphe/patch-classes" in z.namelist():
                idx = z.read("META-INF/morphe/patch-classes").decode().splitlines()
                for line in idx:
                    if line.startswith("max-class-file-version="):
                        max_class_version = max(max_class_version, int(line.split("=")[1]))
                    elif line.strip() and not line.startswith("version="):
                        patch_classes.add(line.strip())
            else:
                patch_classes |= patch_holder_classes(z)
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
    manifest = manifest_bytes(VERSION)
    # Keep only index entries whose class survived the first-wins merge.
    patch_classes = {c for c in patch_classes
                     if c.replace(".", "/") + ".class" in out_entries}
    index = ("version=1\n"
             f"max-class-file-version={max_class_version or 61}\n"
             + "\n".join(sorted(patch_classes)) + "\n").encode()
    out_entries["META-INF/morphe/patch-classes"] = index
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
    print(mpp_name, os.path.getsize(mpp_name), "entries", len(out_entries)+1, "patch-classes", len(patch_classes),
          "dex", dex_index, "patches", len(uniq), versions)

if __name__ == "__main__":
    main()
