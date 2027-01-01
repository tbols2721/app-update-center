#!/usr/bin/env python3
"""Disposable emulator only; no account or actual release network fetch."""
import os,pathlib,re,subprocess,sys,time,xml.etree.ElementTree as ET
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
assert 'Mappa Verbi' in texts()
assert 'Not installed' in texts()
# Clean device: all managed apps absent. Bulk action is disabled; an absent-app
# action requires its own explicit confirmation. No installation or permission prompt.
def get(label):return next((n for n in tree().iter('node') if n.attrib.get('text')==label),None)
def tap(node):
 import re
 x1,y1,x2,y2=map(int,re.findall(r'\d+',node.attrib['bounds']));adb('shell','input','tap',str((x1+x2)//2),str((y1+y2)//2))
batch=get('Update all installed apps');assert batch is not None and batch.attrib.get('enabled')=='false'
assert any('5 not installed' in t and '0 installed apps selected' in t for t in texts())
tap(batch)
assert get('Android install permission') is None
individual=get('Install this app…')
if individual is None:
 # Deferred card may be outside the viewport after the new status summary.
 # Use a small swipe derived from the actual scroll container, not fixed pixels.
 scroll=next(n for n in tree().iter('node') if n.attrib.get('scrollable')=='true')
 import re
 x1,y1,x2,y2=map(int,re.findall(r'\d+',scroll.attrib['bounds']))
 adb('shell','input','swipe',str((x1+x2)//2),str(y1+int((y2-y1)*.78)),str((x1+x2)//2),str(y1+int((y2-y1)*.40)),'500')
 individual=get('Install this app…')
assert individual is not None and individual.attrib.get('enabled')=='true' and individual.attrib.get('content-desc')=='Install this app…: Mappa Verbi'
# Diagnose small-viewport interaction using the actual hierarchy immediately
# before the single tap. Do not retry/tap again or change the scroll behavior.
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
before_root=tree()
exact=[n for n in before_root.iter('node') if n.attrib.get('text')=='Install this app…'
       and n.attrib.get('content-desc')=='Install this app…: Mappa Verbi'
       and n.attrib.get('package')==pkg and n.attrib.get('enabled')=='true']
before=capture_disposable(before_root)
print('Before single tap: exact Mappa button(s)',[describe(n) for n in exact],flush=True)
print('Before single tap: scroll viewport(s)',[describe(n) for n in before_root.iter('node') if n.attrib.get('scrollable')=='true'][:4],flush=True)
if len(exact)!=1:
 foreground_dialog_failure(before,capture_disposable(before_root))
 raise AssertionError('Expected unique enabled app-owned Mappa install button')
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
print('Real Android emulator launch, no-app batch boundary and restart verified')
