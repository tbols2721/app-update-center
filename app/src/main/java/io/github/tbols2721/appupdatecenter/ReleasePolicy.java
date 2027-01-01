package io.github.tbols2721.appupdatecenter;

import java.util.*;
import java.net.URI;
import java.nio.charset.StandardCharsets;
import java.security.MessageDigest;

/** Only locally compiled identities; no user-supplied or server-selected download targets. */
final class ReleasePolicy {
    static final long MAX_APK=64L*1024*1024, MAX_JSON=262144, MAX_SMALL=16384;
    static final long OWNER=283428678L;
    static final String ORIGIN="https://github.com/tbols2721/";
    record App(String name,String repo,long repoId,String packageId,String signer,String prefix,String asset,String checksum,String metadata,long floor) {
        String apk(String version){return asset.replace("{version}",version);}
        String checksum(String version){return checksum.replace("{version}",version);}
        String metadataUrl(){return "https://api.github.com/repositories/"+repoId;}
        String latestUrl(){return "https://api.github.com/repos/tbols2721/"+repo+"/releases/latest";}
    }
    static final List<App> APPS=List.of(
        new App("Mappa Verbi","mappaverbi",1513168547L,"io.github.tbols2721.mappaverbi","adc234bff2d1b09c65b428fc499f96f1010e4ac940717480c847d66a80b82537","android-v","MappaVerbi.apk","MappaVerbi.apk.sha256","release-metadata.json",1032),
        new App("Waylog","Waylog",1513073560L,"app.waylog.tracker","cb256f434c3a0d20e9a053472f551ef48c19efabd1e397935ba3a9f9ed772c0f","v","Waylog.apk","Waylog.apk.sha256",null,11),
        new App("Call Guard","call-guard-app",1519592624L,"dev.joseph.callguard","05f0e813946e43f041b0a84c193eefa75d7dbf1352af7c2a3af4acbd2d8b2a13","v","CallGuard.apk","CallGuard.apk.sha256","release-metadata.json",15),
        new App("Buds Local","librepods",1520294361L,"io.github.tbols2721.budslocal","52b33f77637edce8ab19793cafbc9e66cb150ed9fe3e6c4900729b8103f94110","android-v","BudsLocal.apk","BudsLocal.apk.sha256","release-metadata.json",1009),
        new App("Ambient Sounds","ambient-sounds",1520301821L,"io.github.tbols2721.ambientsounds","36a13172d298f819b7e87d942793300a1aed1dec6c4df277b66c0b54df0ac06d","v","ambient-sounds-{version}.apk","SHA256SUMS","release.json",1));
    record Asset(String name,String url,String hash,long size){}
    record Release(App app,String tag,String version,Asset apk,Asset checksum,Asset metadata){}
    record Archive(String packageId,String version,long versionCode,String signer){}
    static IllegalArgumentException invalid(){return new IllegalArgumentException("Release failed trust checks");}
    static void need(boolean b){if(!b)throw invalid();}
    @SuppressWarnings("unchecked") static Map<String,Object> obj(Object o){need(o instanceof Map);return (Map<String,Object>)o;}
    static String str(Map<String,Object> m,String k){Object o=m.get(k);need(o instanceof String);return (String)o;}
    static long integer(Map<String,Object> m,String k){Object o=m.get(k);need(o instanceof Long);return (Long)o;}
    static void verifyRepo(App a,byte[] b)throws Exception{
        Map<String,Object> m=obj(StrictJson.parse(b));need(integer(m,"id")==a.repoId&&str(m,"full_name").equals("tbols2721/"+a.repo)&&Boolean.FALSE.equals(m.get("private"))&&Boolean.FALSE.equals(m.get("archived"))&&integer(obj(m.get("owner")),"id")==OWNER);
    }
    static Release release(App a,byte[] bytes)throws Exception{
        Map<String,Object> m=obj(StrictJson.parse(bytes));need(Boolean.FALSE.equals(m.get("draft"))&&Boolean.FALSE.equals(m.get("prerelease")));
        String tag=str(m,"tag_name");need(tag.startsWith(a.prefix));String v=tag.substring(a.prefix.length());need(v.matches("(?:0|[1-9][0-9]{0,7})\\.(?:0|[1-9][0-9]{0,7})\\.(?:0|[1-9][0-9]{0,7})"));
        String base=ORIGIN+a.repo+"/releases/download/"+tag+"/";
        need(m.get("assets") instanceof List);List<?> assets=(List<?>)m.get("assets");need(assets.size()<=100);
        Asset apk=find(assets,a.apk(v),base,MAX_APK), checksum=find(assets,a.checksum(v),base,MAX_SMALL), metadata=a.metadata==null?null:find(assets,a.metadata,base,MAX_SMALL);
        return new Release(a,tag,v,apk,checksum,metadata);
    }
    private static Asset find(List<?> assets,String name,String base,long max){Asset found=null;for(Object o:assets){Map<String,Object> m=obj(o);if(!name.equals(str(m,"name")))continue;need(found==null);String url=str(m,"browser_download_url"),digest=str(m,"digest");long size=integer(m,"size");need(url.equals(base+name)&&digest.matches("sha256:[0-9a-f]{64}")&&size>0&&size<=max&&"uploaded".equals(str(m,"state")));found=new Asset(name,url,digest.substring(7),size);}need(found!=null);return found;}
    static void verifyChecksum(Release r,byte[] bytes)throws Exception{
        verifyBytes(r.checksum,bytes);String txt=new String(bytes,StandardCharsets.US_ASCII);
        need(txt.equals(r.apk.hash+"  "+r.apk.name+"\n")||txt.equals(r.apk.hash+"  "+r.apk.name+"\r\n"));
    }
    static Long verifyMetadata(Release r,byte[] bytes)throws Exception{
        if(r.metadata==null){need(bytes==null);return null;}
        verifyBytes(r.metadata,bytes);Map<String,Object> m=obj(StrictJson.parse(bytes));String pkg,version,hash,cert;long code;
        switch(r.app.repo){
            case "mappaverbi": need(integer(m,"schema")==1&&str(m,"tag").equals(r.tag)&&str(m,"apk").equals(r.apk.name));pkg=str(m,"appId");version=str(m,"versionName");hash=str(m,"sha256");cert=str(m,"signerSha256");code=integer(m,"versionCode");need(str(m,"source").matches("[0-9a-f]{40}"));break;
            case "librepods":pkg=str(m,"package");version=str(m,"versionName");hash=str(m,"apkSha256");cert=str(m,"certificateSha256");code=integer(m,"versionCode");need(str(m,"source").matches("[0-9a-f]{40}"));break;
            case "ambient-sounds":need(integer(m,"schema")==1); // same remaining fields as Call Guard
            case "call-guard-app":pkg=str(m,"package");version=str(m,"version");hash=str(m,"apk_sha256");cert=str(m,"certificate_sha256");code=integer(m,"version_code");need(str(m,"source_commit").matches("[0-9a-f]{40}"));break;
            default:throw invalid();
        }
        need(pkg.equals(r.app.packageId)&&version.equals(r.version)&&hash.equals(r.apk.hash)&&cert.equals(r.app.signer)&&code>=r.app.floor&&code<=2100000000L);return code;
    }
    static void verifyBytes(Asset a,byte[] b)throws Exception{need(b!=null&&b.length==a.size&&hex(MessageDigest.getInstance("SHA-256").digest(b)).equals(a.hash));}
    static String hex(byte[] b){StringBuilder s=new StringBuilder(b.length*2);for(byte x:b)s.append(String.format(Locale.ROOT,"%02x",x&255));return s.toString();}
    static void verifyArchive(Release r,Long expectedCode,Archive installed,Archive archive,boolean allowNew){
        App a=r.app;need(archive!=null&&a.packageId.equals(archive.packageId)&&a.signer.equals(archive.signer)&&r.version.equals(archive.version)&&archive.versionCode>=a.floor&&archive.versionCode<=2100000000L&&(expectedCode==null||expectedCode==archive.versionCode));
        if(installed==null){need(allowNew);}else{need(a.packageId.equals(installed.packageId)&&a.signer.equals(installed.signer)&&archive.versionCode>installed.versionCode);}
    }
    static boolean validRedirect(App a,String u){if(u==null||u.length()>=8192)return false;try{URI p=URI.create(u);return u.startsWith("https://release-assets.githubusercontent.com/")&&"https".equals(p.getScheme())&&"release-assets.githubusercontent.com".equals(p.getHost())&&p.getRawUserInfo()==null&&p.getPort()==-1&&p.getRawFragment()==null&&p.getRawPath().matches("/github-production-release-asset/"+a.repoId+"/[0-9a-fA-F-]{36}")&&u.length()<8192&&!u.contains("\\");}catch(Exception e){return false;}}
}
