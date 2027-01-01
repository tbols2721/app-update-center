#!/usr/bin/env python3
import importlib.util,pathlib,tempfile,unittest,zipfile
ROOT=pathlib.Path(__file__).resolve().parents[1]
spec=importlib.util.spec_from_file_location("changelog",ROOT/"release/changelog.py")
m=importlib.util.module_from_spec(spec);spec.loader.exec_module(m)
class ChangelogTest(unittest.TestCase):
    def test_exact_current(self):
        data,entry=m.current()
        self.assertEqual(data,(ROOT/"app/src/main/assets/CHANGELOG.md").read_bytes())
        self.assertEqual(entry[:2],("0.1.1",2))
        self.assertIn("What's new",entry[2])
        self.assertEqual(m.parse(data)[-1][:2],("0.1.0",1))
        self.assertTrue(m.body(entry).startswith("## 0.1.1 (2)\n"))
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
    def test_release_metadata(self):
        expected=m.body(m.current()[1])
        m.verify_body(expected,expected)
        m.verify_body(expected[:-1],expected)
        for bad in ("",expected.replace("0.1.1","0.1.0"),expected.replace("Added","Removed",1),expected+"\n",expected+"malicious"):
            with self.assertRaises(ValueError):m.verify_body(bad,expected)
    def test_asset_gradle_mismatch(self):
        data,_=m.current()
        with tempfile.TemporaryDirectory() as t:
            d=pathlib.Path(t);(d/"app/src/main/assets").mkdir(parents=True)
            (d/"CHANGELOG.md").write_bytes(data)
            (d/"app/src/main/assets/CHANGELOG.md").write_bytes(data)
            (d/"app/build.gradle").write_text(" versionCode 1\n versionName '0.1.0'\n")
            with self.assertRaises(ValueError):m.current(d)
            (d/"app/build.gradle").write_text(" versionCode 2\n versionName '0.1.1'\n")
            m.current(d)
            (d/"app/src/main/assets/CHANGELOG.md").write_bytes(data+b"\n")
            with self.assertRaises(ValueError):m.current(d)
if __name__=="__main__":unittest.main()
