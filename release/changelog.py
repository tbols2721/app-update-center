#!/usr/bin/env python3
"""Strictly bind the tracked changelog, bundled history, selected APK and release body."""
import argparse,json,pathlib,re,sys,zipfile
MAX_BYTES=32768
HEADING=re.compile(r"## ((?:0|[1-9][0-9]{0,8})\.(?:0|[1-9][0-9]{0,8})\.(?:0|[1-9][0-9]{0,8})) \(([1-9][0-9]{0,9})\)")
ENTRY=re.compile(r"- [A-Za-z0-9][A-Za-z0-9 .,;:!?()'-]{0,296}[A-Za-z0-9.!?)]")
LINK_TOKEN=re.compile(r"(?i)(?:https?:|www\.)")
ROOT=pathlib.Path(__file__).resolve().parents[1]
FOOTER="Offline APK. Verify SHA256SUMS and the signing certificate in release.json."
def bounded(path):
    with pathlib.Path(path).open("rb") as source:
        content=source.read(MAX_BYTES+1)
    if not 0<len(content)<=MAX_BYTES:raise ValueError("Release history size")
    return content
def parse(content):
    if not 0<len(content)<=MAX_BYTES:raise ValueError("Release history size")
    text=content.decode("ascii")
    if not text.startswith("# Changelog\n\n") or not text.endswith("\n"):raise ValueError("Release history header")
    sections=text[len("# Changelog\n\n"):-1].split("\n\n")
    if not 1<=len(sections)<=100:raise ValueError("Release history count")
    result=[];prev_code=2100000001;prev_version=None
    for section in sections:
        lines=section.split("\n")
        match=HEADING.fullmatch(lines[0])
        if match is None or len(lines)<2 or not all(ENTRY.fullmatch(x) and not LINK_TOKEN.search(x) for x in lines[1:]):raise ValueError("Release history format")
        version,raw=match.groups();code=int(raw);v=tuple(map(int,version.split(".")))
        if code>=prev_code or prev_version is not None and v>=prev_version:raise ValueError("Release history order")
        notes="\n".join(lines[1:])
        if len(notes)>4095:raise ValueError("Release history notes bound")
        result.append((version,code,notes));prev_version=v;prev_code=code
    return result
def current(root=ROOT):
    canonical=bounded(root/"CHANGELOG.md")
    if canonical!=bounded(root/"app/src/main/assets/CHANGELOG.md"):raise ValueError("App changelog differs from canonical file")
    entries=parse(canonical)
    gradle=bounded(root/"app/build.gradle").decode("ascii")
    names=re.findall(r"^\s*versionName '([^']+)'$",gradle,re.M)
    codes=re.findall(r"^\s*versionCode ([1-9][0-9]*)$",gradle,re.M)
    if len(names)!=1 or len(codes)!=1 or (names[0],int(codes[0]))!=entries[0][:2]:raise ValueError("Changelog does not match Gradle version")
    return canonical,entries[0]
def verify_apk(apk,canonical):
    with zipfile.ZipFile(apk) as z:
        members=z.infolist()
        if any(x.orig_filename!=x.filename or "\x00" in x.orig_filename for x in members):
            raise ValueError("APK archive has ambiguous member name")
        if len({x.filename for x in members})!=len(members):raise ValueError("APK archive has duplicate member name")
        items=[x for x in members if x.filename=="assets/CHANGELOG.md"]
        if len(items)!=1 or items[0].file_size!=len(canonical):raise ValueError("APK changelog missing or size differs")
        with z.open(items[0]) as payload:
            if payload.read(MAX_BYTES+1)!=canonical:raise ValueError("APK changelog differs")
def body(entry):
    version,code,notes=entry
    return f"## {version} ({code})\n{notes}\n\n{FOOTER}\n"
def verify_body(actual,expected):
    # The API/CLI may strip exactly the terminal newline. Nothing else may change.
    if actual not in (expected,expected[:-1]):raise ValueError("GitHub release body differs from reviewed current notes")
def unique_object(pairs):
    result={}
    for key,value in pairs:
        if key in result:raise ValueError("Duplicate release metadata key")
        result[key]=value
    return result
def main():
    cli=argparse.ArgumentParser()
    cli.add_argument("--apk",type=pathlib.Path)
    cli.add_argument("--notes",type=pathlib.Path)
    cli.add_argument("--version")
    cli.add_argument("--code",type=int)
    cli.add_argument("--verify-body",action="store_true")
    args=cli.parse_args()
    canonical,entry=current()
    if (args.version is None)!=(args.code is None) or args.version is not None and (args.version,args.code)!=entry[:2]:
        raise ValueError("Verified APK version does not match changelog")
    if args.apk:verify_apk(args.apk,canonical)
    if args.notes:args.notes.write_text(body(entry),encoding="ascii")
    if args.verify_body:
        raw=sys.stdin.buffer.read(MAX_BYTES+1)
        if len(raw)>MAX_BYTES:raise ValueError("GitHub release body size")
        obj=json.loads(raw,object_pairs_hook=unique_object)
        if not isinstance(obj,dict) or not isinstance(obj.get("body"),str):raise ValueError("GitHub release body format")
        verify_body(obj["body"],body(entry))
    print("Release history, version and requested checks verified")
if __name__=="__main__":main()
