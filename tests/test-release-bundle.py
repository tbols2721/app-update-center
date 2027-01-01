#!/usr/bin/env python3
"""Synthetic release artifact binding; no GitHub or credentials."""
import hashlib,os,pathlib,subprocess,sys,tempfile,unittest,json,shutil
SCRIPT=pathlib.Path(__file__).resolve().parents[1]/"release/bundle.py"
class BundleTest(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory();self.addCleanup(self.tmp.cleanup);self.d=pathlib.Path(self.tmp.name)
        self.env={**os.environ,"SOURCE":"a"*40,"GITHUB_RUN_ID":"1","GITHUB_RUN_ATTEMPT":"2"}
        (self.d/"unsigned.apk").write_bytes(b"synthetic APK")
        self.plan=dict(schema=1,source="a"*40,version="0.1.0",version_code=1,certificate="b"*64,previous_sha256=None,releases=[],refs=[],lineage=[])
        self.write_plan()
    def write_plan(self):
        (self.d/"plan.json").write_text(json.dumps(self.plan))
    def execute(self,mode,stage="unsigned",expected=True):
        r=subprocess.run([sys.executable,str(SCRIPT),mode,stage,str(self.d)],env=self.env,capture_output=True)
        self.assertEqual(r.returncode==0,expected,r.stderr.decode())
    def test_valid_with_previous(self):
        (self.d/"previous.apk").write_bytes(b"synthetic previous")
        self.plan["previous_sha256"]=hashlib.sha256(b"synthetic previous").hexdigest();self.write_plan()
        self.execute("create");self.execute("verify")
    def test_wrong_attempt_source_or_stage(self):
        self.execute("create");self.env["GITHUB_RUN_ATTEMPT"]="3";self.execute("verify",expected=False)
        self.env["GITHUB_RUN_ATTEMPT"]="2";self.env["SOURCE"]="b"*40;self.execute("verify",expected=False)
        self.env["SOURCE"]="a"*40;self.execute("verify","signed",False)
    def test_digest_and_extra_and_missing(self):
        self.execute("create");(self.d/"unsigned.apk").write_bytes(b"changed");self.execute("verify",expected=False)
        (self.d/"unsigned.apk").write_bytes(b"synthetic APK");(self.d/"extra").write_text("x");self.execute("verify",expected=False)
        (self.d/"extra").unlink();(self.d/"unsigned.apk").unlink();self.execute("verify",expected=False)
    def test_symlink_and_manifest_overwrite_rejected(self):
        p=self.d/"unsigned.apk";p.unlink();p.symlink_to("/dev/null");self.execute("create",expected=False)
        p.unlink();p.write_bytes(b"synthetic APK");self.execute("create");self.execute("create",expected=False)
    def test_previous_drift_and_duplicate_keys(self):
        (self.d/"previous.apk").write_bytes(b"synthetic previous")
        self.plan["previous_sha256"]=hashlib.sha256(b"synthetic previous").hexdigest();self.write_plan();self.execute("create")
        (self.d/"previous.apk").write_bytes(b"changed");self.execute("verify",expected=False)
        (self.d/"previous.apk").write_bytes(b"synthetic previous");f=self.d/"manifest.json";f.write_text(f.read_text().replace('"schema": 1','"schema": 1, "schema": 1'));self.execute("verify",expected=False)
    def test_pinned_id_download_layout(self):
        # ID mode in the pinned download-artifact action defaults to an
        # artifact-name child directory; merge-multiple=true places the sole
        # validated ID directly at the expected bundle root.
        self.execute("create")
        for stage in ("unsigned","signed"):
            if stage=="signed":
                (self.d/"manifest.json").unlink()
                (self.d/"unsigned.apk").rename(self.d/"signed.apk")
                self.execute("create","signed")
            child=self.d/(stage+"-1-2")
            child.mkdir()
            for item in list(self.d.iterdir()):
                if item!=child:shutil.move(str(item),child/item.name)
            self.execute("verify",stage,False)
            for item in list(child.iterdir()):shutil.move(str(item),self.d/item.name)
            child.rmdir()
            self.execute("verify",stage)
    def test_exact_single_artifact_selector(self):
        guard=SCRIPT.with_name("validate-artifact-id.sh")
        for value in ("1","18404215191","9007199254740991"):
            r=subprocess.run([str(guard)],env={**self.env,"ARTIFACT_ID":value},capture_output=True)
            self.assertEqual(r.returncode,0,value)
        for value in ("","0","01","1,2","1 2"," 1","1,","-1","1.5","1e2","1\n2","9007199254740992","99999999999999999"):
            r=subprocess.run([str(guard)],env={**self.env,"ARTIFACT_ID":value},capture_output=True)
            self.assertNotEqual(r.returncode,0,value)
    def test_workflow_download_contract(self):
        workflow=(SCRIPT.parents[1]/".github/workflows/release.yml").read_text()
        pin="      - uses: actions/download-artifact@d3f86a106a0bac45b974a628896c90dbdf5c8093"
        self.assertEqual(workflow.count(pin),3)
        for expression,dest,count in (
            ("needs.verified-unsigned.outputs.artifact","unsigned-artifact",1),
            ("needs.sign.outputs.artifact","signed-artifact",2),
        ):
            selector="${{ "+expression+" }}"
            guard="      - name: Require one exact artifact ID\n        env:\n          ARTIFACT_ID: "+selector+"\n        run: release/validate-artifact-id.sh\n"
            expected=guard+pin+"\n        with:\n          artifact-ids: "+selector+"\n          path: "+dest
            self.assertEqual(workflow.count(expected),count)
            for tail in workflow.split(expected)[1:]:
                block=tail.split("\n      - ",1)[0]
                self.assertIn("\n          merge-multiple: true",block)
if __name__=="__main__":unittest.main()
