#!/usr/bin/env python3
"""Disposable emulator only; no account or actual release network fetch."""
import subprocess,sys,time,xml.etree.ElementTree as ET
serial='emulator-5554'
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
# No batch install should be started for a clean device. Permission guidance may appear.
for node in tree().iter('node'):
 if node.attrib.get('text')=='Update all installed apps':
  import re
  x1,y1,x2,y2=map(int,re.findall(r'\d+',node.attrib['bounds']));adb('shell','input','tap',str((x1+x2)//2),str((y1+y2)//2));break
else:raise AssertionError('batch button not found')
assert ('Android install permission' in texts()) or any('No selected installed apps' in t for t in texts())
adb('shell','input','keyevent','4')
adb('shell','am','force-stop',pkg)
adb('shell','am','start','-W','-n',pkg+'/.MainActivity')
assert 'App Update Center' in texts()
print('Real Android emulator launch, no-app batch boundary and restart verified')
