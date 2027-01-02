#!/usr/bin/env python3
"""Disposable emulator only; no account or actual release network fetch."""
import os,pathlib,re,subprocess,sys,time,xml.etree.ElementTree as ET
from emulator_network import network_state,wait_online
serial='emulator-5554'
devices=subprocess.check_output(['adb','devices'],text=True,timeout=15).splitlines()[1:]
assert [row.split() for row in devices if row.strip()]==[[serial,'device']], 'requires exactly one disposable emulator'
def adb(*args,timeout=25):return subprocess.run(['adb','-s',serial,*args],capture_output=True,text=True,check=True,timeout=timeout).stdout
pkg='io.github.tbols2721.appupdatecenter'
apk=sys.argv[1]
assert os.environ.get('GITHUB_ACTIONS')=='true' and adb('shell','getprop','ro.kernel.qemu').strip()=='1','Hosted disposable emulator only'
adb('install','-r',apk)
adb('shell','am','start','-W','-n',pkg+'/.MainActivity')
def tree():
 for _ in range(8):
  try:adb('shell','uiautomator','dump','/sdcard/update-center-test.xml');return ET.fromstring(adb('shell','cat','/sdcard/update-center-test.xml'))
  except (subprocess.SubprocessError,ET.ParseError):time.sleep(1)
 raise RuntimeError('UI tree unavailable')
def texts():return {n.attrib.get('text','') for n in tree().iter('node')}
def readiness_diagnostics(stage,last):
 print('Readiness failed:',stage,flush=True)
 print('Last disposable emulator labels:',[
  (n.attrib.get('text','')[:160],n.attrib.get('package','')[:160])
  for n in last if n.attrib.get('text')][:40],flush=True)
 try:
  dest=pathlib.Path(os.environ['RUNNER_TEMP'])/'update-center-smoke-diagnostics'
  dest.mkdir(exist_ok=True)
  png=subprocess.run(['adb','-s',serial,'exec-out','screencap','-p'],capture_output=True,check=True,timeout=10).stdout
  if len(png)<=5*1024*1024:(dest/'screen.png').write_bytes(png)
  adb('shell','uiautomator','dump','/sdcard/update-center-test.xml',timeout=10)
  xml=adb('shell','cat','/sdcard/update-center-test.xml',timeout=5)
  if len(xml.encode('utf-8'))<=256*1024:(dest/'hierarchy.xml').write_text(xml)
 except (OSError,subprocess.SubprocessError,KeyError) as e:
  print('Diagnostic capture unavailable:',type(e).__name__,flush=True)
def wait_ready(stage):
 deadline=time.monotonic()+60;last=[]
 print('Waiting for exact app foreground:',stage,flush=True)
 while time.monotonic()<deadline:
  try:
   remaining=max(0.1,deadline-time.monotonic())
   adb('shell','uiautomator','dump','/sdcard/update-center-test.xml',timeout=min(10,remaining))
   remaining=max(0.1,deadline-time.monotonic())
   xml=adb('shell','cat','/sdcard/update-center-test.xml',timeout=min(5,remaining))
   last=list(ET.fromstring(xml).iter('node'))
   labels=[n.attrib.get('text','').casefold() for n in last]
   bad_label=any("isn't responding" in t or "isn’t responding" in t or 'is not responding' in t or
       'keeps stopping' in t or 'has stopped' in t or t=='android install permission' for t in labels)
   bad_pkg=any(n.attrib.get('package','').endswith(('permissioncontroller','packageinstaller'))
               for n in last if n.attrib.get('text'))
   # Android's framework dialogs expose alert/parent/button panels (or a
   # dialog class). Ordinary SystemUI status/navigation chrome has none.
   modal_ids={'alertTitle','parentPanel','contentPanel','buttonPanel','button1','button2','button3'}
   foreign_modal=any(n.attrib.get('package') in ('android','com.android.systemui')
      and (n.attrib.get('resource-id','').rsplit('/',1)[-1] in modal_ids
           or n.attrib.get('class','').endswith(('Dialog','AlertDialog')))
      for n in last)
   if bad_label or bad_pkg or foreign_modal:
    readiness_diagnostics(stage,last)
    raise AssertionError('Unexpected crash/ANR/permission dialog before app ready')
   remaining=max(0.1,deadline-time.monotonic())
   activity=adb('shell','dumpsys','activity','activities',timeout=min(5,remaining))
   resumed=[line for line in activity.splitlines()
            if re.search(r'\b(?:topResumedActivity|mResumedActivity)\s*[:=]',line)]
   top=[line for line in resumed if re.search(r'\btopResumedActivity\s*[:=]',line)]
   relevant=top or resumed
   component=re.escape(pkg)+r'/(?:\.MainActivity|'+re.escape(pkg)+r'\.MainActivity)'
   foreground=len(relevant)==1 and bool(re.search(r'(?:^|\s)'+component+r'(?=\s|})',relevant[0]))
   title=any(n.attrib.get('text')=='App Update Center' and n.attrib.get('package')==pkg for n in last)
   remaining=max(0.1,deadline-time.monotonic())
   windows=adb('shell','dumpsys','window','displays',timeout=min(5,remaining))
   focus=re.findall(r'^\s*mCurrentFocus=Window\{[^}]*?\bu[0-9]+\s+([^}]+)}\s*$',windows,re.M)
   app_focus=len(focus)==1 and bool(re.fullmatch(component,focus[0]))
   # A foreign focused framework/SystemUI window above the already-resumed
   # app is not a ready app. Fail closed on a modal, but do not confuse
   # ordinary status/navigation chrome with a dialog.
   if foreground and title and len(focus)==1 and not app_focus:
    focused=focus[0]
    chrome=bool(re.fullmatch(r'(?:StatusBar|NavigationBar[0-9]*)',focused))
    system=bool(re.match(r'(?:android|com\.android\.systemui)(?:/|:|\s|$)',focused))
    named_modal=bool(re.search(r'(?:dialog|security|permission|not responding|stopped)',focused,re.I))
    if not chrome and (system or named_modal):
     readiness_diagnostics(stage,last)
     raise AssertionError('Unexpected foreign focused system/security dialog')
   if foreground and title and app_focus:
    return
  except (subprocess.SubprocessError,ET.ParseError):
   pass
  time.sleep(min(1,max(0,deadline-time.monotonic())))
 readiness_diagnostics(stage,last)
 raise AssertionError('Exact app foreground/title not observed within 60 seconds: '+stage)
wait_ready('initial launch')
assert 'App Update Center' in texts()
assert 'Update all installed apps' in texts()
assert 'Check releases' in texts()
# Clean device: all managed apps absent. Bulk action is disabled; an absent-app
# action requires its own explicit confirmation. No installation or permission prompt.
def get(label):return next((n for n in tree().iter('node') if n.attrib.get('text')==label),None)
def tap(node):
 import re
 x1,y1,x2,y2=map(int,re.findall(r'\d+',node.attrib['bounds']));adb('shell','input','tap',str((x1+x2)//2),str((y1+y2)//2))
# Offline packaged history, exact current installed code/version and app-owned close.
def check_history():
 root=tree()
 buttons=[n for n in root.iter('node') if n.attrib.get('text')=="What's new"
          and n.attrib.get('package')==pkg and n.attrib.get('class')=='android.widget.Button'
          and n.attrib.get('enabled')=='true']
 assert len(buttons)==1, 'Expected exact enabled local history button'
 tap(buttons[0])
 deadline=time.monotonic()+15;last=None
 while time.monotonic()<deadline:
  try:
   remaining=max(.1,deadline-time.monotonic())
   adb('shell','uiautomator','dump','/sdcard/update-center-test.xml',timeout=min(10,remaining))
   remaining=max(.1,deadline-time.monotonic())
   last=list(ET.fromstring(adb('shell','cat','/sdcard/update-center-test.xml',timeout=min(5,remaining))).iter('node'))
  except (subprocess.SubprocessError,ET.ParseError):continue
  if any(n.attrib.get('text')=="What's new in App Update Center" and n.attrib.get('package')==pkg for n in last):break
  time.sleep(.5)
 else:raise AssertionError('Offline changelog dialog not observed')
 installed=adb('shell','dumpsys','package',pkg)
 version=re.search(r'(?m)^\s*versionName=([^\r\n]+)$',installed);code=re.search(r'\bversionCode=(\d+)',installed)
 assert version and code
 history=[n.attrib.get('text','') for n in last if n.attrib.get('package')==pkg and n.attrib.get('text','').startswith('Installed version ')]
 assert len(history)==1 and history[0].startswith('Installed version '+version[1]+' ('+code[1]+')')
 canonical=pathlib.Path('CHANGELOG.md').read_text()
 for note in canonical.splitlines():
  if note.startswith('- '):assert note in history[0], 'Bundled history lost a reviewed release note'
 assert 'Version 0.1.0 (1)' in history[0]
 close=[n for n in last if n.attrib.get('text','').casefold()=='close' and n.attrib.get('package')==pkg
        and n.attrib.get('resource-id')=='android:id/button1' and n.attrib.get('class')=='android.widget.Button'
        and n.attrib.get('enabled')=='true']
 assert len(close)==1
 tap(close[0])
 wait_ready('offline changelog closed')
# Explicitly exercise disconnected rendering on this disposable emulator.
# Verify transport state and default-network removal; restore the previous
# radio settings even if the UI assertion fails, before live acceptance runs.
def default_network():
 result=adb('shell','dumpsys','connectivity')
 matches=re.findall(r'^\s*Active default network:\s*(none|[0-9]+)\s*$',result,re.M|re.I)
 assert len(matches)==1,'Unable to establish actual emulator network state'
 return matches[0].casefold()
def wait_network(offline):
 deadline=time.monotonic()+20
 while time.monotonic()<deadline:
  if (default_network()=='none')==offline:return
  time.sleep(.5)
 raise AssertionError('Disposable emulator network state did not settle')
def check_history_disconnected():
 wifi=adb('shell','settings','get','global','wifi_on').strip()
 data=adb('shell','settings','get','global','mobile_data').strip()
 assert wifi in ('0','1') and data in ('0','1'),'Unknown disposable radio state'
 initially_offline=default_network()=='none'
 try:
  adb('shell','svc','wifi','disable')
  adb('shell','svc','data','disable')
  wait_network(True)
  check_history()
 finally:
  adb('shell','svc','wifi','enable' if wifi=='1' else 'disable')
  adb('shell','svc','data','enable' if data=='1' else 'disable')
  wait_network(initially_offline)
  if not initially_offline:wait_online(adb)
check_history_disconnected()
batch=get('Update all installed apps');assert batch is not None and batch.attrib.get('enabled')=='false'
assert any('5 not installed' in t and '0 installed apps selected' in t for t in texts())
tap(batch)
assert get('Android install permission') is None
# The actual 320x640 diagnostic showed the button behind the Android bottom
# navigation scrim. Reveal the exact app-owned target with ordinary scrolling
# before one tap, never tap inside the system navigation/status-bar margins.
def capture_disposable(root):
 xml=ET.tostring(root,encoding='utf-8') if root is not None else b''
 png=b''
 try:
  png=subprocess.run(['adb','-s',serial,'exec-out','screencap','-p'],capture_output=True,check=True,timeout=10).stdout
 except (OSError,subprocess.SubprocessError):
  pass
 return (xml if len(xml)<=256*1024 else b'',png if len(png)<=5*1024*1024 else b'')
def describe(node):
 return {k:node.attrib.get(k,'')[:160] for k in ('text','package','content-desc','class','resource-id','bounds','enabled','scrollable')}
def foreground_dialog_failure(before,after):
 dest=pathlib.Path(os.environ['RUNNER_TEMP'])/'update-center-smoke-diagnostics'
 dest.mkdir(exist_ok=True)
 for stage,(xml,png) in [('before-tap',before),('after-tap',after)]:
  if xml:(dest/(stage+'.xml')).write_bytes(xml)
  if png:(dest/(stage+'.png')).write_bytes(png)
def rect(node):
 match=re.fullmatch(r'\[([0-9]+),([0-9]+)\]\[([0-9]+),([0-9]+)\]',node.attrib.get('bounds',''))
 if not match:raise AssertionError('Invalid UI bounds')
 x1,y1,x2,y2=map(int,match.groups())
 if not (x2>x1 and y2>y1):raise AssertionError('Empty UI bounds')
 return x1,y1,x2,y2
def safe_target(button,viewport,density):
 bx1,by1,bx2,by2=button
 x1,y1,x2,y2=viewport
 min_px=(48*density+159)//160
 # Require the entire reported button to be inside the middle 70% of
 # the scroll viewport vertically and 90% horizontally. A clipped or
 # nav-covered button cannot pass regardless of the displayed title.
 return (bx2-bx1>=min_px and by2-by1>=min_px
     and x1+(x2-x1)*.05<=bx1<bx2<=x1+(x2-x1)*.95
     and y1+(y2-y1)*.15<=by1<by2<=y1+(y2-y1)*.85)
density_info=adb('shell','wm','density')
densities=re.findall(r'^(?:Physical|Override) density: ([0-9]+)$',density_info,re.M)
assert 1<=len(densities)<=2 and 80<=int(densities[-1])<=1000,'Unexpected disposable emulator density'
density=int(densities[-1])
first_root=tree();initial=capture_disposable(first_root);before_root=first_root;exact=[];revealed=False
for gesture_count in range(5): # at most four ordinary upward swipes
 if gesture_count:before_root=tree()
 exact=[n for n in before_root.iter('node') if n.attrib.get('text')=='Install this app…'
        and n.attrib.get('content-desc')=='Install this app…: Mappa Verbi'
        and n.attrib.get('package')==pkg and n.attrib.get('enabled')=='true']
 scrolls=[n for n in before_root.iter('node') if n.attrib.get('scrollable')=='true'
          and n.attrib.get('package')==pkg and n.attrib.get('class')=='android.widget.ScrollView'
          and n.attrib.get('enabled')=='true']
 print('Reveal attempt',gesture_count,'exact Mappa button(s)',[describe(n) for n in exact],
       'scroll viewport(s)',[describe(n) for n in scrolls][:4],flush=True)
 if len(exact)>1 or len(scrolls)!=1:break
 try:
  viewport=rect(scrolls[0])
  if len(exact)==1 and safe_target(rect(exact[0]),viewport,density):
   revealed=True;break
 except AssertionError as exc:
  print('Cannot safely interpret reveal target: '+str(exc),flush=True);break
 if gesture_count==4:break
 x1,y1,x2,y2=viewport;center=(x1+x2)//2
 adb('shell','input','swipe',str(center),str(y1+int((y2-y1)*.75)),
     str(center),str(y1+int((y2-y1)*.35)),'500')
 time.sleep(.25)
before=capture_disposable(before_root)
if not revealed:
 foreground_dialog_failure(initial,before)
 raise AssertionError('Exact enabled Mappa button could not be safely revealed after at most four scroll gestures')
assert any(n.attrib.get('text')=='Mappa Verbi' and n.attrib.get('package')==pkg for n in before_root.iter('node')) or any(n.attrib.get('content-desc')=='Install this app…: Mappa Verbi' and n.attrib.get('package')==pkg for n in before_root.iter('node'))
assert any('Not installed' in n.attrib.get('text','') and n.attrib.get('package')==pkg for n in before_root.iter('node'))
print('Before single tap: exact safely revealed Mappa button',describe(exact[0]),flush=True)
print('Before single tap: scroll viewport',describe(scrolls[0]),'density',density,flush=True)
tap(exact[0])
# Wait only for the exact app-owned confirmation. No repeat tap or dismissal.
deadline=time.monotonic()+15;after_root=None;found=False
while time.monotonic()<deadline:
 try:
  adb('shell','uiautomator','dump','/sdcard/update-center-test.xml',timeout=min(7,max(.1,deadline-time.monotonic())))
  xml=adb('shell','cat','/sdcard/update-center-test.xml',timeout=min(3,max(.1,deadline-time.monotonic())))
  after_root=ET.fromstring(xml)
  if any(n.attrib.get('text')=='Install Mappa Verbi?' and n.attrib.get('package')==pkg for n in after_root.iter('node')):
   found=True;break
 except (ET.ParseError,subprocess.SubprocessError):
  pass
 time.sleep(min(.5,max(0,deadline-time.monotonic())))
if after_root is not None:
 print('After single tap: visible nodes',[
  describe(n) for n in after_root.iter('node') if n.attrib.get('text') or n.attrib.get('scrollable')=='true'][:30],flush=True)
if not found:
 foreground_dialog_failure(before,capture_disposable(after_root))
 raise AssertionError('Exact app-owned Mappa install confirmation not observed within 15 seconds after single tap')
assert get('Android install permission') is None
# Android may capitalize AlertDialog button text. Require its actual negative
# button in this app's same dialog hierarchy, never a generic system prompt.
dialog=list(tree().iter('node'))
assert any(n.attrib.get('text')=='Install Mappa Verbi?' and n.attrib.get('package')==pkg for n in dialog)
declines=[n for n in dialog if n.attrib.get('text','').casefold()=='cancel'
          and n.attrib.get('package')==pkg and n.attrib.get('resource-id')=='android:id/button2'
          and n.attrib.get('class')=='android.widget.Button' and n.attrib.get('enabled')=='true']
assert len(declines)==1, ('Expected exact app dialog negative button',
    [(n.attrib.get('text'),n.attrib.get('resource-id'),n.attrib.get('class'),n.attrib.get('package'))
     for n in dialog if n.attrib.get('text')][:40])
tap(declines[0])
assert get('Install Mappa Verbi?') is None
assert get('Android install permission') is None
assert 'package:io.github.tbols2721.mappaverbi' not in adb('shell','pm','list','packages','io.github.tbols2721.mappaverbi').splitlines()
batch=get('Update all installed apps')
if batch is None:
 scroll=next(n for n in tree().iter('node') if n.attrib.get('scrollable')=='true')
 import re
 x1,y1,x2,y2=map(int,re.findall(r'\d+',scroll.attrib['bounds']))
 adb('shell','input','swipe',str((x1+x2)//2),str(y1+int((y2-y1)*.30)),str((x1+x2)//2),str(y1+int((y2-y1)*.90)),'500')
 batch=get('Update all installed apps')
assert batch is not None and batch.attrib.get('enabled')=='false'
adb('shell','am','force-stop',pkg)
adb('shell','am','start','-W','-n',pkg+'/.MainActivity')
wait_ready('restart')
assert 'App Update Center' in texts()
check_history()
print('Real Android emulator launch, no-app batch boundary and restart verified')
