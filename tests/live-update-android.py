#!/usr/bin/env python3
"""Optional hosted emulator acceptance: actual public signed previous APK; no real user device."""
import os,re,pathlib,subprocess,tempfile,time,xml.etree.ElementTree as ET
SERIAL='emulator-5554'; UPDATER='io.github.tbols2721.appupdatecenter'; TARGET='io.github.tbols2721.mappaverbi'
OLD_URL='https://github.com/tbols2721/mappaverbi/releases/download/android-v1.0.1031/MappaVerbi.apk'
OLD_HASH='95681385eada3785c3a33ec555126114d9310bb65f524824a3eaa3ae75c91905'
CERT='adc234bff2d1b09c65b428fc499f96f1010e4ac940717480c847d66a80b82537'
def run(*args,timeout=40):return subprocess.run(args,check=True,text=True,capture_output=True,timeout=timeout).stdout
def adb(*args,timeout=40):return run('adb','-s',SERIAL,*args,timeout=timeout)
assert os.environ.get('GITHUB_ACTIONS')=='true' and adb('shell','getprop','ro.kernel.qemu').strip()=='1','Hosted disposable emulator only'
def tree():
 adb('shell','uiautomator','dump','/sdcard/update-center-live-test.xml');return ET.fromstring(adb('shell','cat','/sdcard/update-center-live-test.xml'))
def nodes():return list(tree().iter('node'))
def tap(node):
 x1,y1,x2,y2=map(int,re.findall(r'\d+',node.attrib['bounds']));adb('shell','input','tap',str((x1+x2)//2),str((y1+y2)//2))
def wait_text(predicate,seconds=90,click=False):
 end=time.monotonic()+seconds
 while time.monotonic()<end:
  try:
   for n in nodes():
    if predicate(n):
     if click:tap(n)
     return n.attrib.get('text','')
  except (ET.ParseError,subprocess.SubprocessError):pass
  time.sleep(1)
 raise AssertionError('Expected UI stage not observed')
def text_is(s):return lambda n:n.attrib.get('text')==s
def version():
 details=adb('shell','dumpsys','package',TARGET);m=re.search(r'versionCode=(\d+)',details);assert m;first=re.search(r'firstInstallTime=([^\n]+)',details);assert first;return int(m.group(1)),first.group(1).strip()
def open_app():adb('shell','am','start','-W','-n',UPDATER+'/.MainActivity');wait_text(text_is('App Update Center'))
def check_cert(file):
 apksigner=pathlib.Path(os.environ['ANDROID_HOME'])/'build-tools/35.0.0/apksigner'
 out=run(str(apksigner),'verify','--print-certs',str(file));assert re.findall(r'certificate SHA-256 digest: ([0-9a-f]{64})',out)==[CERT]
with tempfile.TemporaryDirectory() as tmp:
 old=pathlib.Path(tmp)/'old.apk'
 # The only external fixture is a fixed public, pre-audited APK; do not install before digest/cert match.
 run('curl','--proto','=https','--proto-redir','=https','--tlsv1.2','--fail','--silent','--show-error','--location','--max-time','120','--max-filesize','25000000',OLD_URL,'-o',str(old),timeout=130)
 import hashlib
 assert hashlib.sha256(old.read_bytes()).hexdigest()==OLD_HASH;check_cert(old)
 adb('install','-r',str(old));adb('install','-r','app/build/outputs/apk/debug/app-debug.apk');before=version();assert before[0]==1031
 open_app();wait_text(text_is('Update all installed apps'),click=True)
 # Grant the ordinary unknown-source permission via its visible Settings UI; never appops/pm grant.
 wait_text(text_is('Open settings'),click=True)
 wait_text(lambda n:'Allow from this source'==n.attrib.get('text'),click=True)
 adb('shell','input','keyevent','4');wait_text(text_is('App Update Center'))
 def request():wait_text(text_is('Update all installed apps'),click=True)
 def system_button(names):return lambda n:n.attrib.get('text') in names and ('packageinstaller' in n.attrib.get('package','').lower() or 'permissioncontroller' in n.attrib.get('package','').lower())
 request();wait_text(system_button({'Cancel'}),seconds=240,click=True)
 wait_text(lambda n:'Install declined' in n.attrib.get('text',''),seconds=60);assert version()==before
 request();wait_text(system_button({'Update','Install'}),seconds=240,click=True)
 wait_text(lambda n:'Android confirmed' in n.attrib.get('text',''),seconds=90)
 after=version();assert after[0]>before[0] and after[1]==before[1]
 path=adb('shell','pm','path',TARGET).splitlines()[0].removeprefix('package:');assert path.endswith('/base.apk')
 installed=pathlib.Path(tmp)/'installed.apk';adb('pull',path,str(installed));check_cert(installed)
 print('Actual Android user confirmation, decline, newer signed update and first-install-time continuity verified on disposable emulator.')
