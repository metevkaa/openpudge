#!/usr/bin/env python3
"""Decodes the original base APK with apktool (if needed) and applies OpenPudge patches."""
import os, re, shutil, subprocess, sys, zipfile
ROOT=os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
WORK=os.path.join(ROOT,'work')
PROJ=os.path.join(WORK,'apktool_base')
BASE_APK=os.path.join(WORK,'base','com.Ikrut.PudgeWars.apk')
XAPK=os.path.join(ROOT,'xapk','com.ikrut.pudgewars.xapk')
APKTOOL=os.path.join(ROOT,'tools','apktool.jar')

if not os.path.exists(BASE_APK):
    os.makedirs(os.path.join(WORK,'base'),exist_ok=True)
    with zipfile.ZipFile(XAPK) as z:
        with open(BASE_APK,'wb') as f:
            f.write(z.read('com.Ikrut.PudgeWars.apk'))
if not os.path.exists(PROJ):
    subprocess.check_call(['java','-jar',APKTOOL,'d','-f','-o',PROJ,BASE_APK])

# 1. Manifest
mp=os.path.join(PROJ,'AndroidManifest.xml')
m=open(mp).read()
m=m.replace(' android:requiredSplitTypes="base__abi,base__density" android:splitTypes=""','')
if 'com.openpudge.hub.HubActivity' not in m:
    old_filter='''            <intent-filter>
                <action android:name="android.intent.action.MAIN"/>
                <category android:name="android.intent.category.LAUNCHER"/>
            </intent-filter>
'''
    if old_filter in m: m=m.replace(old_filter,'')
    app_tag_end=m.index('>', m.index('<application '))+1
    hub='''
        <activity android:name="com.openpudge.hub.HubActivity" android:exported="true" android:label="@string/app_name" android:configChanges="keyboard|keyboardHidden|orientation|screenLayout|uiMode|screenSize|smallestScreenSize" android:screenOrientation="portrait" android:theme="@android:style/Theme.Material.NoActionBar">
            <intent-filter>
                <action android:name="android.intent.action.MAIN"/>
                <category android:name="android.intent.category.LAUNCHER"/>
            </intent-filter>
        </activity>'''
    m=m[:app_tag_end]+hub+m[app_tag_end:]
for pat in [r'\s*<meta-data android:name="com\.android\.vending\.splits\.required"[^>]*/>',
            r'\s*<meta-data android:name="com\.android\.vending\.splits"[^>]*/>',
            r'\s*<meta-data android:name="com\.android\.vending\.derived\.apk\.id"[^>]*/>']:
    m=re.sub(pat,'',m)
m=re.sub(r'\s*<provider android:authorities="com\.Ikrut\.PudgeWars\.MobileAdsInitializeProvider"[^>]*/>','',m)
m=re.sub(r'\s*<provider android:authorities="com\.Ikrut\.PudgeWars\.appmetrica\.preloadinfo\.retail"[^>]*/>','',m)
m=m.replace('android:icon="@null"','android:icon="@drawable/openpudge_icon"')
open(mp,'w').write(m)

# 2. strings
sp=os.path.join(PROJ,'res','values','strings.xml')
s=open(sp).read()
s=s.replace('<string name="app_name">Pudge Wars</string>','<string name="app_name">OpenPudge</string>')
open(sp,'w').write(s)

# 3. GameActivity loadLibrary order
gp=os.path.join(PROJ,'smali','com','epicgames','unreal','GameActivity.smali')
g=open(gp).read()
old='''    const-string v0, "Unreal"

    invoke-static {v0}, Ljava/lang/System;->loadLibrary(Ljava/lang/String;)V'''
new='''    const-string v0, "openpudge"

    invoke-static {v0}, Ljava/lang/System;->loadLibrary(Ljava/lang/String;)V

    const-string v0, "Unreal"

    invoke-static {v0}, Ljava/lang/System;->loadLibrary(Ljava/lang/String;)V'''
if old in g: g=g.replace(old,new)
open(gp,'w').write(g)

# 4. assets
adir=os.path.join(PROJ,'assets')
if os.path.exists(os.path.join(adir,'openpudge')): shutil.rmtree(os.path.join(adir,'openpudge'))
shutil.copytree(os.path.join(ROOT,'openpudge','assets'), os.path.join(adir,'openpudge'))
shutil.copyfile(os.path.join(WORK,'newobb','main.obb.png'), os.path.join(adir,'main.obb.png'))

# 5. libs
ldir=os.path.join(PROJ,'lib','arm64-v8a')
os.makedirs(ldir,exist_ok=True)
for src,dst in [(os.path.join(WORK,'arm64','lib','arm64-v8a','libUnreal.so'),'libUnreal.so'),
                (os.path.join(WORK,'arm64','lib','arm64-v8a','libpsoservice.so'),'libpsoservice.so'),
                (os.path.join(ROOT,'openpudge','build','lib','arm64-v8a','libopenpudge.so'),'libopenpudge.so')]:
    shutil.copyfile(src, os.path.join(ldir,dst))
print('apktool project prepared:',PROJ)
