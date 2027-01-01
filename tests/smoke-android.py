#!/usr/bin/env python3
"""Disposable emulator only; no account or actual release network fetch."""
import subprocess,sys,time,xml.etree.ElementTree as ET
serial='emulator-5554'
devices=subprocess.check_output(['adb','devices'],text=True,timeout=15).splitlines()[1:]
assert [row.split() for row in devices if row.strip()]==[[serial,'device']], 'requires exactly one disposable emulator'
def adb(*args):return subprocess.run(['adb','-s',serial,*args],capture_output=True,text=True,check=True,timeout=25).stdout
pkg='io.github.tbols2721.appupdatecenter'
apk=sys.argv[1]
adb('install','-r',apk)
adb('shell','am','start','-W','-n',pkg+'/.MainActivity')
def tree():
 for _ in range(8):
  try:adb('shell','uiautomator','dump','/sdcard/update-center-test.xml');return ET.fromstring(adb('shell','cat','/sdcard/update-center-test.xml'))
  except (subprocess.SubprocessError,ET.ParseError):time.sleep(1)
 raise RuntimeError('UI tree unavailable')
def texts():return {n.attrib.get('text','') for n in tree().iter('node')}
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
tap(individual)
assert get('Install Mappa Verbi?') is not None
assert get('Android install permission') is None
decline=get('Cancel');assert decline is not None;tap(decline)
assert get('Install Mappa Verbi?') is None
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
assert 'App Update Center' in texts()
print('Real Android emulator launch, no-app batch boundary and restart verified')
