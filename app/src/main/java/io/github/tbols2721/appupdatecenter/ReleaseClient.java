package io.github.tbols2721.appupdatecenter;

import java.io.*;
import java.net.*;
import java.security.MessageDigest;
import java.util.concurrent.atomic.AtomicBoolean;
import javax.net.ssl.HttpsURLConnection;

/** No credentials, no cookies, no arbitrary URL fetch, and one bounded request at a time. */
final class ReleaseClient {
    final AtomicBoolean cancelled=new AtomicBoolean();
    private volatile HttpsURLConnection active;
    void cancel(){cancelled.set(true);HttpsURLConnection c=active;if(c!=null)c.disconnect();}
    void check(){if(cancelled.get()||Thread.currentThread().isInterrupted())throw new IllegalStateException("Cancelled");}
    private void stream(ReleasePolicy.App app,String initial,boolean api,long ceiling,Long exact,OutputStream out)throws Exception{
        check();String url=initial;long deadline=System.nanoTime()+120_000_000_000L;
        for(int hop=0;hop<=1;hop++){
            check();if(System.nanoTime()>deadline)throw new IOException("Download timed out");
            if(api){ReleasePolicy.need(hop==0&&(url.equals(app.metadataUrl())||url.equals(app.latestUrl())));}
            else if(hop==0){ReleasePolicy.need(url.startsWith(ReleasePolicy.ORIGIN+app.repo()+"/releases/download/"));}
            else ReleasePolicy.need(ReleasePolicy.validRedirect(app,url));
            HttpsURLConnection c=(HttpsURLConnection)new URL(url).openConnection(Proxy.NO_PROXY);active=c;
            try{
                c.setInstanceFollowRedirects(false);c.setRequestMethod("GET");c.setConnectTimeout(10000);c.setReadTimeout(10000);c.setUseCaches(false);
                c.setRequestProperty("User-Agent","AppUpdateCenter/0.1");c.setRequestProperty("Accept-Encoding","identity");
                if(api){c.setRequestProperty("Accept","application/vnd.github+json");c.setRequestProperty("X-GitHub-Api-Version","2022-11-28");}
                int status=c.getResponseCode();
                if(!api&&hop==0&&(status==301||status==302||status==303||status==307||status==308)){
                    url=c.getHeaderField("Location");ReleasePolicy.need(ReleasePolicy.validRedirect(app,url));continue;
                }
                if(status!=200)throw new IOException(status==403||status==429?"GitHub rate limit or unavailable":"Release unavailable (HTTP "+status+")");
                long length=c.getContentLengthLong();if(length>ceiling||(exact!=null&&length>=0&&length!=exact))throw new IOException("Content length mismatch");
                String encoding=c.getContentEncoding();if(encoding!=null&&!encoding.equalsIgnoreCase("identity"))throw new IOException("Unexpected transfer encoding");
                try(InputStream in=c.getInputStream()){
                    byte[] buf=new byte[32768];long count=0;int n;
                    while((n=in.read(buf))!=-1){check();if(System.nanoTime()>deadline)throw new IOException("Download timed out");count+=n;if(count>ceiling||(exact!=null&&count>exact))throw new IOException("Asset too large");out.write(buf,0,n);}
                    if(count==0||(exact!=null&&count!=exact))throw new IOException("Truncated asset");
                }return;
            }finally{c.disconnect();active=null;}
        }throw new IOException("Unexpected redirect");
    }
    private byte[] api(ReleasePolicy.App app,String url)throws Exception{ByteArrayOutputStream b=new ByteArrayOutputStream();stream(app,url,true,ReleasePolicy.MAX_JSON,null,b);return b.toByteArray();}
    ReleasePolicy.Release latest(ReleasePolicy.App app)throws Exception{
        ReleasePolicy.verifyRepo(app,api(app,app.metadataUrl()));return ReleasePolicy.release(app,api(app,app.latestUrl()));
    }
    private byte[] small(ReleasePolicy.App app,ReleasePolicy.Asset a)throws Exception{ByteArrayOutputStream b=new ByteArrayOutputStream();stream(app,a.url(),false,ReleasePolicy.MAX_SMALL,a.size(),b);return b.toByteArray();}
    Long verifyManifest(ReleasePolicy.Release r)throws Exception{
        ReleasePolicy.verifyChecksum(r,small(r.app(),r.checksum()));return ReleasePolicy.verifyMetadata(r,r.metadata()==null?null:small(r.app(),r.metadata()));
    }
    void download(ReleasePolicy.Release r,File f)throws Exception{
        MessageDigest digest=MessageDigest.getInstance("SHA-256");
        try(FileOutputStream out=new FileOutputStream(f); java.security.DigestOutputStream h=new java.security.DigestOutputStream(out,digest)){
            stream(r.app(),r.apk().url(),false,ReleasePolicy.MAX_APK,r.apk().size(),h);h.flush();out.getFD().sync();
        }
        ReleasePolicy.need(ReleasePolicy.hex(digest.digest()).equals(r.apk().hash()));
    }
}
