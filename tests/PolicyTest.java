package io.github.tbols2721.appupdatecenter;
import java.nio.charset.StandardCharsets;
import java.nio.file.*;
import java.security.MessageDigest;
import java.util.*;

public final class PolicyTest {
 static int n; interface Check{void run()throws Exception;}
 static void yes(boolean b){n++;if(!b)throw new AssertionError("case "+n);}
 static void reject(Check c)throws Exception{n++;try{c.run();}catch(IllegalArgumentException e){return;}throw new AssertionError("accepted bad case "+n);}
 static byte[] bytes(String s){return s.getBytes(StandardCharsets.UTF_8);}
 static String hash(byte[] b)throws Exception{return ReleasePolicy.hex(MessageDigest.getInstance("SHA-256").digest(b));}
 static String asset(String n,String u,String h,long size){return "{\"name\":\""+n+"\",\"browser_download_url\":\""+u+"\",\"digest\":\"sha256:"+h+"\",\"size\":"+size+",\"state\":\"uploaded\"}";}
 static String repo(ReleasePolicy.App a){return "{\"id\":"+a.repoId()+",\"full_name\":\"tbols2721/"+a.repo()+"\",\"private\":false,\"archived\":false,\"owner\":{\"id\":"+ReleasePolicy.OWNER+"}}";}
 static void testApp(ReleasePolicy.App a)throws Exception{
  String v="9.2.1",tag=a.prefix()+v,base=ReleasePolicy.ORIGIN+a.repo()+"/releases/download/"+tag+"/",apk=a.apk(v), h=hash(bytes("apk"));
  byte[] checksum=bytes(h+"  "+apk+"\n");String meta="";long code=a.floor()+5;
  switch(a.repo()){
   case "mappaverbi":meta="{\"schema\":1,\"tag\":\""+tag+"\",\"apk\":\""+apk+"\",\"appId\":\""+a.packageId()+"\",\"versionName\":\""+v+"\",\"sha256\":\""+h+"\",\"signerSha256\":\""+a.signer()+"\",\"versionCode\":"+code+",\"source\":\""+"a".repeat(40)+"\"}";break;
   case "librepods":meta="{\"package\":\""+a.packageId()+"\",\"versionName\":\""+v+"\",\"apkSha256\":\""+h+"\",\"certificateSha256\":\""+a.signer()+"\",\"versionCode\":"+code+",\"source\":\""+"a".repeat(40)+"\"}";break;
   case "ambient-sounds":case "call-guard-app":meta="{\"schema\":1,\"package\":\""+a.packageId()+"\",\"version\":\""+v+"\",\"apk_sha256\":\""+h+"\",\"certificate_sha256\":\""+a.signer()+"\",\"version_code\":"+code+",\"source_commit\":\""+"a".repeat(40)+"\"}";break;
  }
  byte[] m=bytes(meta);String apkAsset=asset(apk,base+apk,h,3), ck=asset(a.checksum(v),base+a.checksum(v),hash(checksum),checksum.length), third=a.metadata()==null?"":","+asset(a.metadata(),base+a.metadata(),hash(m),m.length);
  String doc="{\"tag_name\":\""+tag+"\",\"draft\":false,\"prerelease\":false,\"assets\":["+apkAsset+","+ck+third+"]}";
  ReleasePolicy.verifyRepo(a,bytes(repo(a)));yes(true);reject(()->ReleasePolicy.verifyRepo(a,bytes(repo(a).replace("\"private\":false","\"private\":true"))));reject(()->ReleasePolicy.verifyRepo(a,bytes(repo(a).replace("\"id\":"+a.repoId(),"\"id\":999"))));
  reject(()->ReleasePolicy.verifyRepo(a,bytes(repo(a).replace("\"archived\":false","\"archived\":true"))));reject(()->ReleasePolicy.verifyRepo(a,bytes(repo(a).replace("\"owner\":{\"id\":"+ReleasePolicy.OWNER,"\"owner\":{\"id\":999"))));
  ReleasePolicy.Release r=ReleasePolicy.release(a,bytes(doc));yes(r.apk().name().equals(apk));ReleasePolicy.verifyChecksum(r,checksum);yes(true);Long expected=ReleasePolicy.verifyMetadata(r,a.metadata()==null?null:m);yes(a.metadata()==null?expected==null:expected==code);
  for(String bad:List.of(doc.replace("\"draft\":false","\"draft\":true"),doc.replace("\"prerelease\":false","\"prerelease\":true"),doc.replace(tag,tag+"-rc1"),doc.replace(base+apk,"https://evil.example/"+apk),doc.replace("sha256:"+h,"sha256:bad"),doc.replace("\"size\":3","\"size\":999999999"),doc.replace(apkAsset,apkAsset+","+apkAsset),doc.replace("\"draft\":false","\"draft\":false,\"draft\":true")))reject(()->ReleasePolicy.release(a,bytes(bad)));
  reject(()->ReleasePolicy.verifyChecksum(r,bytes(h+"  other.apk\n")));if(a.metadata()!=null)reject(()->ReleasePolicy.verifyMetadata(r,bytes(metaBad(m))));
  ReleasePolicy.Archive before=new ReleasePolicy.Archive(a.packageId(),"1.0.0",code-1,a.signer()), after=new ReleasePolicy.Archive(a.packageId(),v,code,a.signer());
  ReleasePolicy.verifyArchive(r,expected,before,after,false);yes(true);ReleasePolicy.verifyArchive(r,expected,null,after,true);yes(true);
  reject(()->ReleasePolicy.verifyArchive(r,expected,null,after,false));reject(()->ReleasePolicy.verifyArchive(r,expected,after,after,false));reject(()->ReleasePolicy.verifyArchive(r,expected,new ReleasePolicy.Archive(a.packageId(),"1.0.0",code-1,"b".repeat(64)),after,false));
  reject(()->ReleasePolicy.verifyArchive(r,expected,before,new ReleasePolicy.Archive("other.app",v,code,a.signer()),false));reject(()->ReleasePolicy.verifyArchive(r,expected,before,new ReleasePolicy.Archive(a.packageId(),v,code,"c".repeat(64)),false));reject(()->ReleasePolicy.verifyArchive(r,expected,before,new ReleasePolicy.Archive(a.packageId(),"wrong",code,a.signer()),false));
  String p="/github-production-release-asset/"+a.repoId()+"/591682a9-225a-4fb6-9042-c84ff194321c";yes(ReleasePolicy.validRedirect(a,"https://release-assets.githubusercontent.com"+p+"?signed=opaque"));
  for(String x:List.of("http://release-assets.githubusercontent.com"+p,"https://release-assets.githubusercontent.com.evil"+p,"https://user@release-assets.githubusercontent.com"+p,"https://release-assets.githubusercontent.com:443"+p,"https://release-assets.githubusercontent.com/other/"+p,"https://release-assets.githubusercontent.com"+p+"#fragment","https://release-assets.githubusercontent.com"+p.replace("/"+a.repoId()+"/","/1/")))yes(!ReleasePolicy.validRedirect(a,x));
 }
 static String metaBad(byte[] m){return new String(m,StandardCharsets.UTF_8)+" ";}
 public static void main(String[] args)throws Exception{
  for(ReleasePolicy.App a:ReleasePolicy.APPS)testApp(a);
  for(String x:List.of("{\"a\":1,\"a\":2}","{\"a\":01}","{\"a\":1.0}","[1,]", "{\"a\":\\\"x\\\"}","\"\\uD800\"","[".repeat(18)+"]".repeat(18)))reject(()->StrictJson.parse(bytes(x)));
  yes(StrictJson.parse(bytes("{\"a\":\"unicode \\u03b1\",\"b\":null}")) instanceof Map);
  if(args.length==1){Path root=Path.of(args[0]);for(ReleasePolicy.App a:ReleasePolicy.APPS){Path dir=root.resolve(a.repo());ReleasePolicy.verifyRepo(a,Files.readAllBytes(dir.resolve("repo.json")));ReleasePolicy.Release r=ReleasePolicy.release(a,Files.readAllBytes(dir.resolve("latest.json")));ReleasePolicy.verifyChecksum(r,Files.readAllBytes(dir.resolve(r.checksum().name())));Long code=ReleasePolicy.verifyMetadata(r,r.metadata()==null?null:Files.readAllBytes(dir.resolve(r.metadata().name())));yes(Files.size(dir.resolve(r.apk().name()))==r.apk().size());yes(hash(Files.readAllBytes(dir.resolve(r.apk().name()))).equals(r.apk().hash()));System.out.println("Actual public release verified: "+a.name()+" "+r.version()+" \"code\"="+code);}}
  System.out.println(n+" trust-policy assertions passed");
 }
}
