#!/usr/bin/env python3
"""Independent synthetic adversarial fixtures: no network, keys or real user data."""
import copy
import hashlib
import importlib.util
import io
import json
import pathlib
import stat
import unittest
import zipfile

spec=importlib.util.spec_from_file_location('handoff',pathlib.Path(__file__).with_name('debug-artifact.py'))
m=importlib.util.module_from_spec(spec);spec.loader.exec_module(m)
SOURCE='a'*40;RUN=123;ATTEMPT=2;APK_DATA=b'synthetic debug APK bytes'
IDENTITY=dict(package=m.PKG,version='0.1.0',version_code=1,certificate='b'*64)


def archive(entries):
    with io.BytesIO() as buf:
        with zipfile.ZipFile(buf,'w',zipfile.ZIP_DEFLATED) as z:
            for entry,data in entries:
                z.writestr(entry,data)
        return buf.getvalue()


def fixture():
    meta=m.manifest_for(APK_DATA,SOURCE,RUN,ATTEMPT,IDENTITY)
    raw=archive([(m.APK,APK_DATA),(m.MANIFEST,json.dumps(meta))])
    a=dict(id=456,name=m.name(RUN,ATTEMPT),size_in_bytes=len(raw),
           digest='sha256:'+hashlib.sha256(raw).hexdigest(),expired=False,
           workflow_run=dict(id=RUN,repository_id=m.REPO_ID,head_repository_id=m.REPO_ID,
                             head_sha=SOURCE,head_branch='main'))
    return meta,raw,a


class Handoff(unittest.TestCase):
    def test_exact(self):
        meta,raw,a=fixture()
        self.assertEqual(m.select_artifact(dict(total_count=1,artifacts=[a]),RUN,ATTEMPT,SOURCE,456,True),a)
        self.assertEqual(m.archive_contents(raw,a,SOURCE,RUN,ATTEMPT),(APK_DATA,meta))

    def test_artifact_metadata_negatives(self):
        _,_,a=fixture()
        for key,value in [('id',True),('name',m.name(RUN,1)),('expired',True),('size_in_bytes',m.MAX_ARCHIVE+1),
                          ('digest',None),('digest','sha256:'+'z'*64)]:
            bad=copy.deepcopy(a);bad[key]=value
            with self.subTest(key=key), self.assertRaises((ValueError,KeyError)):
                m.select_artifact(dict(total_count=1,artifacts=[bad]),RUN,ATTEMPT,SOURCE,456,True)
        for key,value in [('id',RUN+1),('repository_id',2),('head_repository_id',3),('head_sha','c'*40),('head_branch','feature/x')]:
            bad=copy.deepcopy(a);bad['workflow_run'][key]=value
            with self.subTest(key=key), self.assertRaises(ValueError):
                m.select_artifact(dict(total_count=1,artifacts=[bad]),RUN,ATTEMPT,SOURCE,456,True)
        for count,entries in [(0,[]),(2,[a]),(2,[a,a])]:
            with self.assertRaises(ValueError):
                m.select_artifact(dict(total_count=count,artifacts=entries),RUN,ATTEMPT,SOURCE,456,True)

    def test_archive_negatives(self):
        meta,raw,a=fixture()
        with self.assertRaises(ValueError):
            m.archive_contents(raw+b'junk',a,SOURCE,RUN,ATTEMPT)
        symlink=zipfile.ZipInfo(m.APK);symlink.create_system=3
        symlink.external_attr=(stat.S_IFLNK|0o777)<<16
        for entries in [[('nested/'+m.APK,APK_DATA),(m.MANIFEST,json.dumps(meta))],
                        [('../'+m.APK,APK_DATA),(m.MANIFEST,json.dumps(meta))],
                        [(m.APK,APK_DATA),(m.APK,APK_DATA)],
                        [(symlink,b'/tmp/elsewhere'),(m.MANIFEST,json.dumps(meta))],
                        [(m.APK,b'x'*(m.MAX_APK+1)),(m.MANIFEST,json.dumps(meta))],
                        [(m.APK,APK_DATA),(m.MANIFEST,b' '* (m.MAX_MANIFEST+1))],
                        [(m.APK,APK_DATA),(m.MANIFEST,'{"schema":1,"schema":2}')],
                        [(m.APK,APK_DATA),(m.MANIFEST,json.dumps(meta)),('extra',b'extra')]]:
            bad=archive(entries);other=dict(a,size_in_bytes=len(bad),digest='sha256:'+hashlib.sha256(bad).hexdigest())
            with self.assertRaises(ValueError):
                m.archive_contents(bad,other,SOURCE,RUN,ATTEMPT)

    def test_agp_report_exact_debug_certificate(self):
        digest=':'.join(['AB']*32)
        block=f'Variant: debug\nConfig: debug\nStore: /disposable/nondefault/debug.keystore\nAlias: AndroidDebugKey\nSHA-256: {digest}\n'
        valid='> Task :app:signingReport\n'+block+'----------\nVariant: release\nConfig: null\n'
        self.assertEqual(m.debug_report_certificate(valid),'ab'*32)
        m.verify_debug_report(valid,'ab'*32)
        with self.assertRaises(ValueError):
            m.verify_debug_report(valid,'cd'*32)
        self.assertEqual(m.debug_report_certificate(valid.replace('\n','\r\n')),'ab'*32)
        for bad in [valid.replace('Config: debug','Config: release'),valid.replace('AndroidDebugKey','ReleaseKey'),
                    valid.replace(digest,'xyz'),valid+block,valid.replace('SHA-256:',f'SHA-256: {digest}\nSHA-256:'),
                    valid.replace('Variant: debug','Variant: other'),valid.replace('Config: debug','Config: debug\nError: broken')]:
            with self.assertRaises(ValueError):
                m.debug_report_certificate(bad)

    def test_manifest_negatives(self):
        meta,_,a=fixture()
        for key,value in [('schema',True),('source','d'*40),('run',124),('attempt',1),('stage','signed'),
                          ('sha256','e'*64),('size',0),('package','other.app'),('version','../x'),
                          ('version_code',True),('certificate','bad')]:
            bad=dict(meta,**{key:value});raw=archive([(m.APK,APK_DATA),(m.MANIFEST,json.dumps(bad))])
            other=dict(a,size_in_bytes=len(raw),digest='sha256:'+hashlib.sha256(raw).hexdigest())
            with self.subTest(key=key),self.assertRaises(ValueError):
                m.archive_contents(raw,other,SOURCE,RUN,ATTEMPT)

    def test_workflow_identity_and_status(self):
        record=dict(id=RUN,run_attempt=ATTEMPT,workflow_id=m.WORKFLOW_ID,path='.github/workflows/ci.yml',
                    repository=dict(id=m.REPO_ID),head_repository=dict(id=m.REPO_ID),head_sha=SOURCE,
                    event='push',head_branch='main',status='completed',conclusion='success')
        m.validate_run(record,RUN,ATTEMPT,SOURCE,'push',True)
        for key,value in [('id',1),('run_attempt',1),('workflow_id',1),('path','.github/workflows/evil.yml'),
                          ('repository',dict(id=1)),('head_repository',dict(id=1)),('head_sha','c'*40),
                          ('event','pull_request'),('head_branch','feature/x'),('status','in_progress'),('conclusion','failure')]:
            with self.subTest(key=key), self.assertRaises(ValueError):
                m.validate_run(dict(record,**{key:value}),RUN,ATTEMPT,SOURCE,'push',True)

    def test_job_identity_attempt_and_success(self):
        common=dict(run_id=RUN,run_attempt=ATTEMPT,head_sha=SOURCE,status='completed',conclusion='success')
        jobs=[dict(common,name=n) for n in ['Trust policy, Android build and lint','Android foreground smoke']]
        m.validate_jobs(dict(total_count=2,jobs=jobs),RUN,ATTEMPT,SOURCE,True)
        for key,value in [('run_id',1),('run_attempt',1),('head_sha','b'*40),('status','in_progress'),('conclusion','failure')]:
            bad=[dict(jobs[0],**{key:value}),jobs[1]]
            with self.assertRaises(ValueError):
                m.validate_jobs(dict(total_count=2,jobs=bad),RUN,ATTEMPT,SOURCE,True)
        for bad in [jobs[:1],[jobs[0],jobs[0],jobs[1]]]:
            with self.assertRaises(ValueError):
                m.validate_jobs(dict(total_count=len(bad),jobs=bad),RUN,ATTEMPT,SOURCE,True)
        m.validate_jobs(dict(total_count=1,jobs=jobs[:1]),RUN,ATTEMPT,SOURCE,False)


if __name__=='__main__':
    unittest.main(verbosity=2)
