#!/usr/bin/env python3
"""Exact read-only CI debug APK handoff; never a production release artifact."""
import hashlib
import io
import json
import os
import pathlib
import re
import resource
import stat
import subprocess
import sys
import tempfile
import zipfile

REPO = 'tbols2721/app-update-center'
REPO_ID = 1520619551
WORKFLOW_ID = 476777808
PKG = 'io.github.tbols2721.appupdatecenter'
APK = 'app-debug.apk'
MANIFEST = 'manifest.json'
MAX_APK = 5 * 1024 * 1024
MAX_MANIFEST = 4096
MAX_ARCHIVE = MAX_APK + 65536


def require(ok, message):
    if not ok:
        raise ValueError(message)


def integer(value):
    require(type(value) is int and 0 < value < 2**53, 'Invalid numeric identity')
    return value


def env_id(key):
    raw = os.environ[key]
    require(re.fullmatch(r'[1-9][0-9]{0,15}', raw), 'Invalid numeric input')
    return integer(int(raw))


def hexsha(value, length):
    require(type(value) is str and re.fullmatch('[0-9a-f]{'+str(length)+'}', value), 'Invalid hash')
    return value


def unique(pairs):
    out = {}
    for k, v in pairs:
        require(k not in out, 'Duplicate JSON field')
        out[k] = v
    return out


def decode(raw, limit):
    require(0 < len(raw) <= limit, 'JSON size outside bound')
    return json.loads(raw, object_pairs_hook=unique)


def api(path, limit=1024 * 1024):
    # Fixed API resource or validated decimal IDs only; gh handles the official
    # artifact-download redirect. Bound bytes on disk before reading.
    require(path.startswith('repos/'+REPO+'/'), 'Unexpected API resource')
    def limit_file():
        resource.setrlimit(resource.RLIMIT_FSIZE, (limit, limit))
    with tempfile.TemporaryFile() as out:
        result = subprocess.run(['gh','api','--method','GET',path],stdout=out,
                                stderr=subprocess.PIPE,timeout=90,preexec_fn=limit_file)
        require(result.returncode == 0, 'GitHub read/download failed')
        out.seek(0)
        raw = out.read(limit+1)
    require(0 < len(raw)<=limit, 'GitHub response size outside bound')
    return raw


def query(path):
    return decode(api('repos/'+REPO+'/'+path),1024*1024)


def name(run, attempt):
    return f'update-center-debug-{integer(run)}-{integer(attempt)}'


def validate_run(record, run, attempt, sha, event, completed, head_repo=REPO_ID):
    require(integer(record['id']) == run and integer(record['run_attempt']) == attempt,
            'Stale or wrong CI run/attempt')
    require(record['workflow_id']==WORKFLOW_ID and record['path']=='.github/workflows/ci.yml',
            'Wrong CI workflow')
    require(record['repository']['id']==REPO_ID and record['head_repository']['id']==head_repo,
            'Wrong repository identity')
    require(record['head_sha']==sha and record['event']==event, 'Wrong CI source/event')
    if event=='push':
        require(record['head_branch']=='main' if completed else
                record['head_branch']==os.environ.get('GITHUB_REF_NAME'), 'Wrong CI branch')
    if completed:
        require(record['status']=='completed' and record['conclusion']=='success', 'CI not successful')


def validate_jobs(response, run, attempt, sha, completed):
    jobs=response['jobs']
    require(response['total_count']==len(jobs) and len(jobs)<=100, 'Incomplete job inventory')
    required=['Trust policy, Android build and lint']
    if completed:
        required.append('Android foreground smoke')
    for jobname in required:
        matching=[job for job in jobs if job['name']==jobname]
        require(len(matching)==1, 'Missing/duplicate required CI job')
        job=matching[0]
        require(job['run_id']==run and job['run_attempt']==attempt and job['head_sha']==sha
                and job['status']=='completed' and job['conclusion']=='success', 'Wrong/failed CI job')


def select_artifact(response, run, attempt, sha, artifact_id=None, main=False, head_repo=REPO_ID):
    artifacts=response['artifacts']
    require(response['total_count']==len(artifacts) and len(artifacts)<=100, 'Incomplete artifact inventory')
    one=[a for a in artifacts if a['name']==name(run,attempt)]
    require(len(one)==1, 'Missing/duplicate exact debug artifact')
    a=one[0]
    identity=integer(a['id'])
    require(artifact_id is None or identity==artifact_id, 'Wrong artifact ID')
    require(a['expired'] is False and 0<integer(a['size_in_bytes'])<=MAX_ARCHIVE,'Expired/oversized artifact')
    w=a['workflow_run']
    require(w['id']==run and w['repository_id']==REPO_ID and w['head_repository_id']==head_repo
            and w['head_sha']==sha,'Wrong artifact source')
    if main:
        require(w['head_branch']=='main','Wrong artifact branch')
    require(type(a['digest']) is str and a['digest'].startswith('sha256:'),'Missing artifact archive digest')
    hexsha(a['digest'][7:],64)
    return a


def apk_identity(path):
    tools=pathlib.Path(os.environ['ANDROID_HOME'])/'build-tools/35.0.0'
    subprocess.run(['bash','tests/verify-apk.sh',str(path)],check=True,timeout=30)
    badging=subprocess.run([str(tools/'aapt'),'dump','badging',str(path)],check=True,capture_output=True,text=True,timeout=30).stdout
    require('application-debuggable' in badging.splitlines(),'Expected debuggable APK')
    fields=re.findall(r"^package: name='([^']+)' versionCode='([^']+)' versionName='([^']+)'",badging,re.M)
    require(len(fields)==1,'Invalid APK identity')
    package,code,version=fields[0]
    gradle=pathlib.Path('app/build.gradle').read_text()
    require(package==PKG and re.fullmatch(r'[1-9][0-9]{0,9}',code) and int(code)<=2100000000
            and re.fullmatch(r'(0|[1-9][0-9]*)\.(0|[1-9][0-9]*)\.(0|[1-9][0-9]*)',version)
            and re.findall(r'^\s*versionName \'([^\']+)\'$' ,gradle,re.M)==[version]
            and re.findall(r'^\s*versionCode ([0-9]+)$',gradle,re.M)==[code],'Mismatched APK package/version')
    report=subprocess.run([str(tools/'apksigner'),'verify','--verbose','--print-certs',str(path)],
                          check=True,capture_output=True,text=True,timeout=30).stdout
    cert=re.findall(r'^Signer #[0-9]+ certificate SHA-256 digest: ([0-9a-f]{64})$',report,re.M)
    dn=re.findall(r'^Signer #[0-9]+ certificate DN: (.*)$',report,re.M)
    require(re.findall(r'^Number of signers: ([0-9]+)$',report,re.M)==['1']
            and len(cert)==1 and len(dn)==1 and
            {part.strip() for part in dn[0].split(',')}=={'CN=Android Debug','O=Android','C=US'},
            'Expected one verified Android debug certificate')
    return dict(package=package,version=version,version_code=int(code),certificate=cert[0])


def debug_report_certificate(report):
    """Strictly parse the public AGP signing report from the same build invocation."""
    variants=list(re.finditer(r'^Variant: ([^\r\n]+)\r?$',report,re.M))
    matches=[i for i,v in enumerate(variants) if v.group(1)=='debug']
    require(len(matches)==1,'Expected one AGP debug variant')
    i=matches[0]
    block=report[variants[i].end():variants[i+1].start() if i+1<len(variants) else len(report)]
    require(not re.search(r'^Error:',block,re.M) and
            re.findall(r'^Config: ([^\r\n]+)\r?$',block,re.M)==['debug'],
            'Expected AGP debug configuration')
    aliases=re.findall(r'^Alias: ([^\r\n]+)\r?$',block,re.M)
    require(len(aliases)==1 and aliases[0].casefold()=='androiddebugkey',
            'Unexpected AGP debug alias')
    digest=re.findall(r'^SHA-256: ([^\r\n]+)\r?$',block,re.M)
    require(len(digest)==1 and re.fullmatch(r'[0-9A-Fa-f]{2}(?::[0-9A-Fa-f]{2}){31}',digest[0]),
            'Invalid AGP debug certificate digest')
    return hexsha(digest[0].replace(':','').lower(),64)


def verify_debug_report(report, expected):
    require(debug_report_certificate(report)==hexsha(expected,64),
            'APK does not match this CI build debug certificate')


def manifest_for(data, source, run, attempt, identity):
    require(0<len(data)<=MAX_APK,'Debug APK size outside bound')
    hexsha(source,40)
    integer(run);integer(attempt)
    return dict(schema=1,source=source,run=run,attempt=attempt,stage='debug',
                sha256=hashlib.sha256(data).hexdigest(),size=len(data),**identity)


def archive_contents(raw, artifact, source, run, attempt):
    require(len(raw)==artifact['size_in_bytes'] and len(raw)<=MAX_ARCHIVE
            and 'sha256:'+hashlib.sha256(raw).hexdigest()==artifact['digest'],
            'Artifact ZIP digest/size mismatch')
    with zipfile.ZipFile(io.BytesIO(raw)) as z:
        infos=z.infolist()
        require(len(infos)==2 and {i.filename for i in infos}=={APK,MANIFEST},
                'Artifact ZIP root schema mismatch')
        for i in infos:
            mode=i.external_attr>>16
            require(not i.is_dir() and stat.S_IFMT(mode) in (0,stat.S_IFREG)
                    and i.compress_type in (zipfile.ZIP_STORED,zipfile.ZIP_DEFLATED)
                    and not (i.flag_bits&1)
                    and 0<i.file_size<=(MAX_APK if i.filename==APK else MAX_MANIFEST),
                    'Unsafe archive entry')
        data=z.read(APK);meta=decode(z.read(MANIFEST),MAX_MANIFEST)
    require(type(meta) is dict and set(meta)=={'schema','source','run','attempt','stage','sha256',
            'size','package','version','version_code','certificate'},'Manifest fields mismatch')
    require(type(meta['schema']) is int and meta['schema']==1 and
            type(meta['run']) is int and meta['run']==run and
            type(meta['attempt']) is int and meta['attempt']==attempt and
            meta['source']==source and meta['stage']=='debug' and meta['package']==PKG
            and type(meta['size']) is int and meta['size']==len(data)
            and meta['sha256']==hashlib.sha256(data).hexdigest()
            and type(meta['version_code']) is int and 0<meta['version_code']<=2100000000
            and type(meta['version']) is str and re.fullmatch(r'(0|[1-9][0-9]*)\.(0|[1-9][0-9]*)\.(0|[1-9][0-9]*)',meta['version']),
            'Manifest source/content/identity mismatch')
    hexsha(meta['certificate'],64)
    return data,meta


def main():
    mode=sys.argv[1]
    require(mode in ('create','same-run','live'),'Invalid mode')
    source=hexsha(os.environ['GITHUB_SHA'],40)
    require(subprocess.run(['git','rev-parse','HEAD'],check=True,capture_output=True,text=True).stdout.strip()==source,
            'Wrong checked-out source')
    if mode=='create':
        path=pathlib.Path(sys.argv[2]);dest=pathlib.Path(sys.argv[3])
        require(0<path.stat().st_size<=MAX_APK,'Debug APK size outside bound')
        data=path.read_bytes()
        identity=apk_identity(path)
        # AGP's signingReport is the public certificate identity of the actual
        # debug variant. Hosted runners can use nondefault keystore paths.
        report=pathlib.Path(sys.argv[4])
        require(0<report.stat().st_size<=1024*1024,'Signing report size outside bound')
        verify_debug_report(report.read_text(),identity['certificate'])
        meta=manifest_for(data,source,env_id('GITHUB_RUN_ID'),env_id('GITHUB_RUN_ATTEMPT'),identity)
        dest.mkdir(mode=0o700)
        (dest/APK).write_bytes(data)
        (dest/MANIFEST).write_text(json.dumps(meta,sort_keys=True)+'\n')
        return
    require(os.environ['GITHUB_REPOSITORY']==REPO,'Unexpected repository')
    event=os.environ['GITHUB_EVENT_NAME']
    event_path=pathlib.Path(os.environ['GITHUB_EVENT_PATH'])
    require(0<event_path.stat().st_size<=1024*1024,'Event size outside bound')
    payload=decode(event_path.read_bytes(),1024*1024)
    completed=mode=='live'
    expected_artifact=None
    head_repo=REPO_ID
    if completed:
        require(os.environ['GITHUB_REF']=='refs/heads/main','Live check is main-only')
        require(query('git/ref/heads/main')['object']['sha']==source,'Not current protected main')
        if event=='workflow_run':
            wr=payload['workflow_run']
            run=integer(wr['id']);attempt=integer(wr['run_attempt'])
            require(wr['head_sha']==source and wr['conclusion']=='success','Wrong triggering source')
        elif event=='workflow_dispatch':
            runs=query(f'actions/workflows/ci.yml/runs?head_sha={source}&branch=main&event=push&status=success&per_page=1')['workflow_runs']
            require(len(runs)==1,'Missing successful exact CI run')
            run=integer(runs[0]['id']);attempt=integer(runs[0]['run_attempt'])
        else:
            raise ValueError('Unexpected live trigger')
        ci_sha=source;ci_event='push'
    else:
        run=env_id('GITHUB_RUN_ID');attempt=env_id('GITHUB_RUN_ATTEMPT')
        expected_artifact=env_id('ARTIFACT_ID')
        require(event in ('pull_request','push'),'Unexpected current CI event')
        ci_event=event
        ci_sha=hexsha(payload['pull_request']['head']['sha'],40) if event=='pull_request' else source
        if event=='pull_request':
            head_repo=integer(payload['pull_request']['head']['repo']['id'])
    validate_run(query(f'actions/runs/{run}'),run,attempt,ci_sha,ci_event,completed,head_repo)
    validate_jobs(query(f'actions/runs/{run}/attempts/{attempt}/jobs?per_page=100'),run,attempt,ci_sha,completed)
    artifact=select_artifact(query(f'actions/runs/{run}/artifacts?per_page=100'),run,attempt,ci_sha,expected_artifact,completed,head_repo)
    raw=api(f"repos/{REPO}/actions/artifacts/{integer(artifact['id'])}/zip",MAX_ARCHIVE)
    data,meta=archive_contents(raw,artifact,source,run,attempt)
    # Never extract arbitrary ZIP paths. Verify actual APK in an isolated temp directory
    # before creating the single bounded output.
    with tempfile.TemporaryDirectory() as t:
        f=pathlib.Path(t)/APK
        f.write_bytes(data)
        identity=apk_identity(f)
        require(meta==manifest_for(data,source,run,attempt,identity),'APK identity does not match manifest')
    dest=pathlib.Path(sys.argv[2])
    with dest.open('xb') as out:
        out.write(data)
    print(f'Verified exact debug APK from CI run {run}, attempt {attempt}, artifact {artifact["id"]}')


if __name__=='__main__':
    main()
