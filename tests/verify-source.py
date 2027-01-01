#!/usr/bin/env python3
import pathlib,xml.etree.ElementTree as ET
root=pathlib.Path(__file__).resolve().parents[1]
a='{http://schemas.android.com/apk/res/android}'
manifest=ET.parse(root/'app/src/main/AndroidManifest.xml').getroot()
assert {e.attrib[a+'name'] for e in manifest.findall('uses-permission')}=={'android.permission.INTERNET','android.permission.REQUEST_INSTALL_PACKAGES'}
assert {e.attrib[a+'name'] for e in manifest.findall('queries/package')}=={'io.github.tbols2721.mappaverbi','app.waylog.tracker','dev.joseph.callguard','io.github.tbols2721.budslocal','io.github.tbols2721.ambientsounds'}
app=manifest.find('application');assert app.attrib[a+'allowBackup']=='false' and app.attrib[a+'usesCleartextTraffic']=='false'
assert not app.findall('service') and not app.findall('provider')
assert len(app.findall('receiver'))==1 and app.find('receiver').attrib[a+'exported']=='false'
assert len(app.findall('activity'))==1 and app.find('activity').attrib[a+'exported']=='true'
src='\n'.join(p.read_text() for p in (root/'app/src/main/java').rglob('*.java'))
for forbidden in ['USER_ACTION_NOT_REQUIRED','QUERY_ALL_PACKAGES','UPDATE_PACKAGES_WITHOUT_USER_ACTION','ACTION_DELETE','REQUEST_DELETE_PACKAGES','DexClassLoader','Authorization','setRequestUpdateOwnership','setInstallerPackageName','setPermissionState']:
 assert forbidden not in src,forbidden
assert 'USER_ACTION_REQUIRED' in src and 'setInstanceFollowRedirects(false)' in src
print('Source permission, visibility and installer safety boundary verified')
