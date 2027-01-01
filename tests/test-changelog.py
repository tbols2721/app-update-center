#!/usr/bin/env python3
import importlib.util,json,pathlib,re,subprocess,sys,tempfile,unittest,zipfile
ROOT=pathlib.Path(__file__).resolve().parents[1]
spec=importlib.util.spec_from_file_location("changelog",ROOT/"release/changelog.py")
m=importlib.util.module_from_spec(spec);spec.loader.exec_module(m)
class ChangelogTest(unittest.TestCase):
    def test_exact_current(self):
        data,entry=m.current()
        self.assertEqual(data,(ROOT/"app/src/main/assets/CHANGELOG.md").read_bytes())
        gradle=(ROOT/"app/build.gradle").read_text()
        version=re.search(r"^\s*versionName '([^']+)'$",gradle,re.M)[1]
        code=int(re.search(r"^\s*versionCode ([0-9]+)$",gradle,re.M)[1])
        self.assertEqual(entry[:2],(version,code))
        self.assertTrue(entry[2])
        oldest=m.parse(data)[-1]
        self.assertEqual(oldest[:2],("0.1.0",1))
        self.assertIn("Initial Android release for checking and updating five explicitly supported apps.",oldest[2])
        self.assertTrue(m.body(entry).startswith(f"## {version} ({code})\n"))
    def test_malformed(self):
        valid=m.current()[0]
        for bad in (b"",b"\x00",b"x"*32769,valid.replace(b"(2)",b"(1)",1),
                    valid.replace(b"0.1.1",b"0.1.0",1),valid.replace(b"- Added an",b"-  Added an",1),
                    valid.replace(b"Added an",b"Added\r an",1),valid.replace(b"Added an",b"Added\t an",1),
                    valid.replace(b"- Added an",b"# Added an",1),valid.rstrip(b"\n"),valid.replace(b"Added an",b"Added @person",1),
                    valid.replace(b"Added an",b"Added WWW.example.com",1),valid.replace(b"Added an",b"Added HTTPS:example.com",1),
                    valid.replace(b"Added an",b"Added <img>",1),valid.replace(b"Added an",b"Added **text**",1),
                    valid.replace(b"Added an","Added \u202etext".encode("utf-8"),1)):
            with self.subTest(bad=bad[:60]):
                with self.assertRaises((ValueError,UnicodeError)):m.parse(bad)
    def test_unsigned_and_signed_asset_contract(self):
        data,_=m.current()
        with tempfile.TemporaryDirectory() as t:
            path=pathlib.Path(t)/"fixture.apk"
            with zipfile.ZipFile(path,"w") as z:z.writestr("assets/CHANGELOG.md",data)
            m.verify_apk(path,data)
            for member,content in (("other.txt",data),("assets/CHANGELOG.md",b"x"*len(data))):
                with zipfile.ZipFile(path,"w") as z:z.writestr(member,content)
                with self.assertRaises(ValueError):m.verify_apk(path,data)
            with zipfile.ZipFile(path,"w") as z:
                z.writestr("assets/CHANGELOG.md",data)
                import warnings
                with warnings.catch_warnings():
                    warnings.simplefilter("ignore");z.writestr("assets/CHANGELOG.md",data)
            with self.assertRaises(ValueError):m.verify_apk(path,data)
    def test_raw_nul_member_alias(self):
        data,_=m.current()
        with tempfile.TemporaryDirectory() as t:
            path=pathlib.Path(t)/"fixture.apk"
            with zipfile.ZipFile(path,"w") as z:z.writestr("assets/CHANGELOG.mdZX",data)
            raw=path.read_bytes()
            self.assertEqual(raw.count(b"assets/CHANGELOG.mdZX"),2)
            path.write_bytes(raw.replace(b"assets/CHANGELOG.mdZX",b"assets/CHANGELOG.md\x00X"))
            with zipfile.ZipFile(path) as z:
                self.assertEqual(z.infolist()[0].filename,"assets/CHANGELOG.md")
                self.assertNotEqual(z.infolist()[0].orig_filename,z.infolist()[0].filename)
            with self.assertRaisesRegex(ValueError,"ambiguous"):m.verify_apk(path,data)
    def test_duplicate_body_keys_cli(self):
        expected=m.body(m.current()[1])
        args=[sys.executable,str(ROOT/"release/changelog.py"),"--verify-body"]
        def run(raw):return subprocess.run(args,input=raw,text=True,capture_output=True,timeout=15)
        self.assertEqual(run(json.dumps({"body":expected})).returncode,0)
        raw='{"body":"different","body":'+json.dumps(expected)+'}'
        bad=run(raw)
        self.assertNotEqual(bad.returncode,0)
        self.assertIn("Duplicate release metadata key",bad.stderr)
    def test_release_metadata(self):
        entry=m.current()[1];expected=m.body(entry)
        m.verify_body(expected,expected)
        m.verify_body(expected[:-1],expected)
        for bad in ("",expected.replace(f"## {entry[0]} ({entry[1]})","## 0.0.0 (1)"),expected.replace(entry[2],"Different notes.",1),expected+"\n",expected+"malicious"):
            with self.assertRaises(ValueError):m.verify_body(bad,expected)
    def test_asset_gradle_mismatch(self):
        data,entry=m.current()
        with tempfile.TemporaryDirectory() as t:
            d=pathlib.Path(t);(d/"app/src/main/assets").mkdir(parents=True)
            (d/"CHANGELOG.md").write_bytes(data)
            (d/"app/src/main/assets/CHANGELOG.md").write_bytes(data)
            (d/"app/build.gradle").write_text(" versionCode 1\n versionName '0.1.0'\n")
            with self.assertRaises(ValueError):m.current(d)
            (d/"app/build.gradle").write_text(f" versionCode {entry[1]}\n versionName '{entry[0]}'\n")
            m.current(d)
            (d/"app/src/main/assets/CHANGELOG.md").write_bytes(data+b"\n")
            with self.assertRaises(ValueError):m.current(d)
if __name__=="__main__":unittest.main()
