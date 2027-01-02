#!/usr/bin/env python3
"""Optional hosted emulator acceptance: actual public signed previous APK; no real user device."""
import os,re,pathlib,subprocess,tempfile,time,sys,xml.etree.ElementTree as ET
from emulator_network import network_state,wait_online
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
def wait_text(predicate,seconds=90,click=False,stage="UI stage"):
 end=time.monotonic()+seconds; last=[]
 print("Waiting:",stage,flush=True)
 while time.monotonic()<end:
  try:
   observed=nodes();last=[n.attrib.get("text","")[:160] for n in observed if n.attrib.get("text")]
   for n in observed:
    if predicate(n):
     if click:tap(n)
     return n.attrib.get('text','')
  except (ET.ParseError,subprocess.SubprocessError):pass
  time.sleep(1)
 print('Last visible disposable-emulator labels:',last[:40],flush=True)
 try:
  print('Installer permission state:',adb('shell','appops','get',UPDATER,'REQUEST_INSTALL_PACKAGES'),flush=True)
  try:print('Disposable default network state:',network_state(adb)[1],flush=True)
  except (ValueError,OSError,subprocess.SubprocessError):print('Disposable default network state unavailable',flush=True)
  dest=pathlib.Path(os.environ['RUNNER_TEMP'])/'update-center-failed-ui';dest.mkdir(exist_ok=True)
  png=subprocess.run(['adb','-s',SERIAL,'exec-out','screencap','-p'],capture_output=True,check=True,timeout=20).stdout
  (dest/'screen.png').write_bytes(png)
  adb('shell','uiautomator','dump','/sdcard/update-center-live-test.xml')
  (dest/'hierarchy.xml').write_text(adb('shell','cat','/sdcard/update-center-live-test.xml'))
 except (OSError,subprocess.SubprocessError,KeyError) as e:print('Diagnostic capture unavailable:',type(e).__name__,flush=True)
 raise AssertionError('Expected UI stage not observed: '+stage)
def text_is(s):return lambda n:n.attrib.get('text','').casefold()==s.casefold()
def app_exact(s):return lambda n:n.attrib.get('package')==UPDATER and n.attrib.get('text','')==s
def app_line(s):return lambda n:n.attrib.get('package')==UPDATER and s in n.attrib.get('text','').splitlines()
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
 adb('install','-r',str(old));adb('install','-r',sys.argv[1] if len(sys.argv)>1 else 'app/build/outputs/apk/debug/app-debug.apk');before=version();assert before[0]==1031
 open_app();wait_text(lambda n:'Installed 1.0.1031 (1031)' in n.attrib.get('text',''),stage='known prior app identity visible')
 def request():
  wait_online(adb)
  wait_text(text_is('Update all installed apps'),click=True,stage='start installed-app queue')
 def system_button(names):return lambda n:n.attrib.get('text','').casefold() in {x.casefold() for x in names} and ('packageinstaller' in n.attrib.get('package','').lower() or 'permissioncontroller' in n.attrib.get('package','').lower())
 request()
 # Some disposable emulator configurations already permit this installer. In either case,
 # explicit system confirmation is mandatory; never grant permissions through shell/appops.
 first=wait_text(lambda n:text_is('Open settings')(n) or system_button({'Cancel'})(n),seconds=240,click=True,stage='ordinary settings permission or first Android confirmation')
 if first.casefold()=='open settings':
  wait_text(text_is('Allow from this source'),click=True,stage='visible unknown-source permission')
  adb('shell','input','keyevent','4');wait_text(text_is('App Update Center'),stage='return from settings')
  request();wait_text(system_button({'Cancel'}),seconds=240,click=True,stage='decline Android package confirmation')
 wait_text(app_exact('Queue stopped · 0 updated · 0 no newer release · 0 remaining not started. Android declined or aborted installation'),seconds=60,stage='decline callback and stopped queue with zero updates')
 wait_text(app_line('Android declined or aborted installation'),stage='declined Mappa card')
 assert not any(app_line('Updated · Android confirmed')(n) for n in nodes()), 'Decline must not report update success'
 assert version()==before
 request();wait_text(system_button({'Update','Install'}),seconds=240,click=True,stage='approve Android package confirmation')
 wait_text(app_line('Updated · Android confirmed'),seconds=90,stage='installed signer/identity callback')
 wait_text(app_exact('Queue complete · 1 updated · 0 no newer release · 0 remaining not started.'),stage='queue complete with one verified update')
 after=version();assert after[0]>before[0] and after[1]==before[1]
 path=adb('shell','pm','path',TARGET).splitlines()[0].removeprefix('package:');assert path.endswith('/base.apk')
 installed=pathlib.Path(tmp)/'installed.apk';adb('pull',path,str(installed));check_cert(installed)
 print('Actual Android user confirmation, decline, newer signed update and first-install-time continuity verified on disposable emulator.')
