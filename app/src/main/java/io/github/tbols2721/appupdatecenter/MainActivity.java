package io.github.tbols2721.appupdatecenter;

import android.app.*;
import android.content.*;
import android.content.pm.*;
import android.graphics.Color;
import android.graphics.Typeface;
import android.graphics.drawable.GradientDrawable;
import android.net.Uri;
import android.os.*;
import android.provider.Settings;
import android.view.*;
import android.widget.*;
import java.io.*;
import java.security.MessageDigest;
import java.util.*;
import java.util.concurrent.*;

public final class MainActivity extends Activity {
    private static final int BG=0xff101820, PANEL=0xff1b2933, TEXT=0xfff2f6f7, MUTED=0xffa9bec4, ACCENT=0xff78d6ca;
    private final ExecutorService worker=Executors.newSingleThreadExecutor();
    private final ArrayDeque<ReleasePolicy.App> queue=new ArrayDeque<>();
    private final Map<ReleasePolicy.App,TextView> status=new LinkedHashMap<>();
    private final Map<ReleasePolicy.App,Button> actions=new LinkedHashMap<>();
    private final Map<ReleasePolicy.App,CheckBox> include=new LinkedHashMap<>();
    private final Map<ReleasePolicy.App,ReleasePolicy.Release> latest=new LinkedHashMap<>();
    private TextView headline; private Button all,check,cancel; private ProgressBar progress;
    private volatile ReleaseClient client; private boolean resumed, destroyed, busy, checking, cancelled, advance;
    private boolean allowNew; private ReleasePolicy.App current; private int session=-1; private String nonce;
    private PendingIntent callback; private Intent confirmation; private ReleasePolicy.Archive expected; private boolean confirmationLaunched;
    private File scratch;
    @Override public void onCreate(Bundle state){
        super.onCreate(state);InstallResultReceiver.controller=new java.lang.ref.WeakReference<>(this);
        scratch=new File(getCacheDir(),"updates");if(!scratch.isDirectory())scratch.mkdir();
        // Only our own orphaned installer sessions, never somebody else's apps or sessions.
        try{for(PackageInstaller.SessionInfo info:getPackageManager().getPackageInstaller().getMySessions())getPackageManager().getPackageInstaller().abandonSession(info.getSessionId());}catch(RuntimeException ignored){}
        cleanFiles();render();refresh();
    }
    private int dp(float n){return Math.round(n*getResources().getDisplayMetrics().density);}
    private TextView text(String s,int size,int color){TextView t=new TextView(this);t.setText(s);t.setTextColor(color);t.setTextSize(size);t.setLineSpacing(dp(3),1);return t;}
    private GradientDrawable rounded(int color,int radius){GradientDrawable d=new GradientDrawable();d.setColor(color);d.setCornerRadius(dp(radius));return d;}
    private LinearLayout vertical(){LinearLayout l=new LinearLayout(this);l.setOrientation(LinearLayout.VERTICAL);return l;}
    private void add(LinearLayout l,View v,int top){LinearLayout.LayoutParams lp=new LinearLayout.LayoutParams(-1,-2);lp.topMargin=dp(top);l.addView(v,lp);}
    private Button button(String label,boolean primary){Button b=new Button(this);b.setAllCaps(false);b.setText(label);b.setTextSize(15);b.setMinHeight(dp(48));b.setMinimumHeight(dp(48));b.setTextColor(primary?BG:TEXT);b.setBackground(rounded(primary?ACCENT:0xff30454e,12));b.setPadding(dp(12),dp(10),dp(12),dp(10));return b;}
    private void render(){
        ScrollView scroll=new ScrollView(this);scroll.setFillViewport(true);scroll.setBackgroundColor(BG);LinearLayout content=vertical();content.setPadding(dp(20),dp(18),dp(20),dp(24));scroll.addView(content);scroll.setOnApplyWindowInsetsListener((v,insets)->{android.graphics.Insets safe=insets.getInsets(WindowInsets.Type.systemBars()|WindowInsets.Type.displayCutout());content.setPadding(dp(20)+safe.left,dp(18)+safe.top,dp(20)+safe.right,dp(24)+safe.bottom);return insets;});
        TextView eyebrow=text("LOCAL  •  VERIFIED RELEASES",12,ACCENT);eyebrow.setLetterSpacing(.09f);add(content,eyebrow,4);
        TextView title=text("App Update Center",28,TEXT);title.setTypeface(null,Typeface.BOLD);add(content,title,10);
        add(content,text("Five apps. One queue. Android approves each update.",16,MUTED),8);
        headline=text("Ready to check installed apps.",14,TEXT);add(content,headline,16);
        progress=new ProgressBar(this);progress.setVisibility(View.GONE);add(content,progress,8);
        all=button("Update all installed apps",true);all.setOnClickListener(v->beginAll());add(content,all,12);
        check=button("Check releases",false);check.setOnClickListener(v->beginCheck());add(content,check,8);
        cancel=button("Cancel queue",false);cancel.setEnabled(false);cancel.setOnClickListener(v->cancelQueue());add(content,cancel,8);
        for(ReleasePolicy.App app:ReleasePolicy.APPS){
            LinearLayout card=vertical();card.setBackground(rounded(PANEL,16));card.setPadding(dp(16),dp(14),dp(16),dp(14));
            TextView name=text(app.name(),20,TEXT);name.setTypeface(null,Typeface.BOLD);add(card,name,0);
            TextView badge=text("Checking installed version…",14,MUTED);status.put(app,badge);add(card,badge,6);
            CheckBox opt=new CheckBox(this);opt.setText("Include in installed-app queue");opt.setTextColor(MUTED);opt.setMinHeight(dp(48));opt.setChecked(true);include.put(app,opt);add(card,opt,4);
            Button action=button("Update",false);actions.put(app,action);action.setOnClickListener(v->beginOne(app));add(card,action,12);add(content,card,12);
        }
        add(content,text("Checks and downloads contact only GitHub’s public release services. No account, analytics, background service or silent install. Existing data stays with the installed app if Android accepts its update.",13,MUTED),18);
        setContentView(scroll);
    }
    private static String safeVersion(String v){return v.matches("[A-Za-z0-9._+-]{1,40}")?v:"unknown";}
    private void controls(){boolean idle=!busy&&!checking&&!destroyed;all.setEnabled(idle);check.setEnabled(idle);cancel.setEnabled(!idle&&!destroyed);progress.setVisibility(idle?View.GONE:View.VISIBLE);for(Button b:actions.values())b.setEnabled(idle);for(CheckBox b:include.values())b.setEnabled(idle);}
    private void refresh(){for(ReleasePolicy.App a:ReleasePolicy.APPS){try{ReleasePolicy.Archive i=installed(a);ReleasePolicy.Release r=latest.get(a);String s=i==null?"Not installed":("Installed "+safeVersion(i.version())+" ("+i.versionCode()+")");if(i!=null&&!a.signer().equals(i.signer()))s="Installed signer differs · blocked";if(r!=null)s+="\nPublished "+r.version();status.get(a).setText(s);actions.get(a).setText(i==null?"Install this app…":"Update this app");}catch(Exception e){status.get(a).setText("Installed identity cannot be verified");}}controls();}
    private ReleasePolicy.Archive identity(PackageInfo p){
        if(p==null||p.signingInfo==null||p.versionName==null)throw ReleasePolicy.invalid();
        Signature[] s=p.signingInfo.getApkContentsSigners();if(s==null||s.length!=1||p.signingInfo.hasMultipleSigners())throw ReleasePolicy.invalid();
        try{return new ReleasePolicy.Archive(p.packageName,p.versionName,p.getLongVersionCode(),ReleasePolicy.hex(MessageDigest.getInstance("SHA-256").digest(s[0].toByteArray())));}catch(Exception e){throw ReleasePolicy.invalid();}
    }
    private ReleasePolicy.Archive installed(ReleasePolicy.App a){try{return identity(getPackageManager().getPackageInfo(a.packageId(),PackageManager.GET_SIGNING_CERTIFICATES));}catch(PackageManager.NameNotFoundException e){return null;}}
    private ReleasePolicy.Archive archive(File f){return identity(getPackageManager().getPackageArchiveInfo(f.getAbsolutePath(),PackageManager.GET_SIGNING_CERTIFICATES));}
    private boolean permission(){if(getPackageManager().canRequestPackageInstalls())return true;new AlertDialog.Builder(this).setTitle("Android install permission").setMessage("Allow installs from App Update Center in Android settings, then return and tap Update again. Android will still ask before each install.").setNegativeButton("Not now",null).setPositiveButton("Open settings",(d,w)->startActivity(new Intent(Settings.ACTION_MANAGE_UNKNOWN_APP_SOURCES,Uri.parse("package:"+getPackageName())))).show();return false;}
    private void beginCheck(){if(busy||checking||!resumed)return;checking=true;cancelled=false;controls();headline.setText("Checking five public releases…");ReleaseClient c=new ReleaseClient();client=c;worker.execute(()->{for(ReleasePolicy.App a:ReleasePolicy.APPS){if(c.cancelled.get())break;try{ReleasePolicy.Release r=c.latest(a);runOnUiThread(()->{if(!destroyed&&!cancelled){latest.put(a,r);refresh();}});}catch(Exception e){runOnUiThread(()->{if(!destroyed&&!cancelled)status.get(a).setText("Release check unavailable · retry");});}}runOnUiThread(()->{if(!destroyed){checking=false;client=null;controls();headline.setText(cancelled?"Check cancelled.":"Release check complete. No apps changed.");}});});}
    private void beginAll(){if(busy||checking||!resumed)return;queue.clear();allowNew=false;for(ReleasePolicy.App a:ReleasePolicy.APPS){try{if(include.get(a).isChecked()&&installed(a)!=null)queue.add(a);}catch(Exception e){status.get(a).setText("Installed identity unavailable · skipped");}}if(queue.isEmpty()){headline.setText("No selected installed apps. Choose an app to install individually or include it in the queue.");return;}if(!permission()){queue.clear();return;}startQueue();}
    private void beginOne(ReleasePolicy.App a){if(busy||checking||!resumed)return;try{boolean missing=installed(a)==null;if(missing){new AlertDialog.Builder(this).setTitle("Install "+a.name()+"?").setMessage("This app is not installed. Download only its verified public release and ask Android to install it.").setNegativeButton("Cancel",null).setPositiveButton("Continue",(d,w)->single(a,true)).show();}else single(a,false);}catch(Exception e){status.get(a).setText("Installed identity unavailable · blocked");}}
    private void single(ReleasePolicy.App a,boolean missing){if(busy||checking||!resumed||!permission())return;queue.clear();queue.add(a);allowNew=missing;startQueue();}
    private void startQueue(){busy=true;cancelled=false;controls();next();}
    private void next(){if(destroyed||cancelled||!busy)return;if(!resumed){advance=true;return;}advance=false;current=queue.poll();if(current==null){busy=false;headline.setText("Queue complete. Check each installed version below.");controls();return;}
        final ReleasePolicy.App a=current; final boolean newInstall=allowNew; ReleaseClient c=new ReleaseClient();client=c;
        headline.setText("Checking "+a.name()+"…");status.get(a).setText("Checking repository and release…");
        worker.execute(()->{
            File f=null;try{
                ReleasePolicy.Archive i=installed(a);if(i==null&&!newInstall)throw new IllegalStateException("Not installed");if(i!=null&&!a.signer().equals(i.signer()))throw ReleasePolicy.invalid();
                ReleasePolicy.Release r=c.latest(a);Long code=c.verifyManifest(r);c.check();
                runOnUiThread(()->{if(!destroyed&&!cancelled){latest.put(a,r);status.get(a).setText("Published "+r.version()+" · release checks passed");}});
                if(i!=null&&((code!=null&&code<=i.versionCode())||(code==null&&r.version().equals(i.version())))){runOnUiThread(()->finishItem(a,"No newer release found",true));return;}
                f=File.createTempFile("verified-",".apk",scratch);c.download(r,f);c.check();ReleasePolicy.Archive candidate=archive(f);ReleasePolicy.verifyArchive(r,code,installed(a),candidate,newInstall);
                File ready=f;f=null;runOnUiThread(()->{if(destroyed||cancelled||!resumed){ready.delete();finishItem(a,"Cancelled; nothing installed",false);return;}status.get(a).setText("Verified "+candidate.version()+" · waiting for Android approval");stage(a,r,code,candidate,ready,newInstall);});
            }catch(Exception e){runOnUiThread(()->finishItem(a,cancelled?"Cancelled; nothing installed":"Blocked or unavailable · retry after checking the release",!cancelled));}finally{if(f!=null)f.delete();}
        });
    }
    private void stage(ReleasePolicy.App a,ReleasePolicy.Release r,Long code,ReleasePolicy.Archive candidate,File f,boolean newInstall){
        // Staging is bounded background I/O. Commit only while the foreground activity remains active.
        final ReleaseClient c=client;worker.execute(()->{int id=-1;try{
            c.check();ReleasePolicy.verifyArchive(r,code,installed(a),archive(f),newInstall);
            PackageInstaller installer=getPackageManager().getPackageInstaller();PackageInstaller.SessionParams params=new PackageInstaller.SessionParams(PackageInstaller.SessionParams.MODE_FULL_INSTALL);
            params.setAppPackageName(a.packageId());params.setSize(r.apk().size());params.setRequireUserAction(PackageInstaller.SessionParams.USER_ACTION_REQUIRED);params.setPackageSource(PackageInstaller.PACKAGE_SOURCE_DOWNLOADED_FILE);
            id=installer.createSession(params);try(PackageInstaller.Session s=installer.openSession(id);InputStream input=new FileInputStream(f);OutputStream output=s.openWrite("base.apk",0,r.apk().size())){
                MessageDigest h=MessageDigest.getInstance("SHA-256");byte[] b=new byte[32768];long bytes=0;int n;while((n=input.read(b))!=-1){c.check();bytes+=n;ReleasePolicy.need(bytes<=r.apk().size());h.update(b,0,n);output.write(b,0,n);}ReleasePolicy.need(bytes==r.apk().size()&&ReleasePolicy.hex(h.digest()).equals(r.apk().hash()));s.fsync(output);
            }
            int ready=id;id=-1;runOnUiThread(()->commit(a,r,code,candidate,ready,newInstall));
        }catch(Exception e){if(id>=0)abandon(id);runOnUiThread(()->finishItem(a,"Staging blocked; no update committed",false));}finally{f.delete();}});
    }
    private void commit(ReleasePolicy.App a,ReleasePolicy.Release r,Long code,ReleasePolicy.Archive candidate,int ready,boolean newInstall){
        if(destroyed||cancelled||!resumed||!getPackageManager().canRequestPackageInstalls()){abandon(ready);finishItem(a,"Paused; start the update again",false);return;}
        try{ReleasePolicy.verifyArchive(r,code,installed(a),candidate,newInstall);session=ready;expected=candidate;nonce=UUID.randomUUID().toString();confirmationLaunched=false;Intent i=new Intent(this,InstallResultReceiver.class).setAction("io.github.tbols2721.appupdatecenter.INSTALL_RESULT").setData(Uri.parse("updatecenter://session/"+nonce));callback=PendingIntent.getBroadcast(this,ready,i,PendingIntent.FLAG_UPDATE_CURRENT|PendingIntent.FLAG_MUTABLE);try(PackageInstaller.Session s=getPackageManager().getPackageInstaller().openSession(ready)){s.commit(callback.getIntentSender());}headline.setText("Confirm "+a.name()+" in Android when prompted.");}catch(Exception e){abandon(ready);finishItem(a,"Install could not start",false);}
    }
    void installResult(Intent intent){if(destroyed||session<0||intent==null||!"io.github.tbols2721.appupdatecenter.INSTALL_RESULT".equals(intent.getAction())||!Uri.parse("updatecenter://session/"+nonce).equals(intent.getData())||intent.getIntExtra(PackageInstaller.EXTRA_SESSION_ID,-1)!=session)return;
        int result=intent.getIntExtra(PackageInstaller.EXTRA_STATUS,PackageInstaller.STATUS_FAILURE);
        if(result==PackageInstaller.STATUS_PENDING_USER_ACTION){if(confirmationLaunched)return;confirmation=intent.getParcelableExtra(Intent.EXTRA_INTENT,Intent.class);if(confirmation==null){cancelQueue();return;}showConfirmation();return;}
        ReleasePolicy.App a=current;boolean success=false;if(result==PackageInstaller.STATUS_SUCCESS)try{ReleasePolicy.Archive got=installed(a);success=got!=null&&got.equals(expected);}catch(Exception ignored){}
        finishItem(a,success?"Updated · Android confirmed":"Install declined, failed or not verified",success);
    }
    private void showConfirmation(){if(!resumed||cancelled||destroyed||confirmation==null||confirmationLaunched)return;Intent launch=confirmation;confirmation=null;confirmationLaunched=true;try{startActivity(launch);}catch(RuntimeException e){cancelQueue();}}
    private void finishItem(ReleasePolicy.App a,String message,boolean continueQueue){if(destroyed||a!=current)return;client=null;clearSession();status.get(a).setText(message);current=null;if(!continueQueue||cancelled){queue.clear();busy=false;headline.setText(message);controls();return;}next();}
    private void clearSession(){if(callback!=null)callback.cancel();callback=null;session=-1;expected=null;nonce=null;confirmation=null;confirmationLaunched=false;}
    private void abandon(int id){try{getPackageManager().getPackageInstaller().abandonSession(id);}catch(RuntimeException ignored){}}
    private void cancelQueue(){cancelled=true;queue.clear();advance=false;ReleaseClient c=client;if(c!=null)c.cancel();if(session>=0){abandon(session);clearSession();busy=false;current=null;}else if(current==null&&!checking){busy=false;}headline.setText("Cancelling. No further updates will start.");controls();}
    private void cleanFiles(){if(scratch==null)return;File[] files=scratch.listFiles();if(files!=null)for(File f:files)if(f.isFile()&&f.getName().startsWith("verified-")&&f.getName().endsWith(".apk"))f.delete();}
    @Override protected void onResume(){super.onResume();resumed=true;if(confirmation!=null)showConfirmation();else if(advance&&busy&&!cancelled)next();else if(!busy&&!checking)refresh();}
    @Override protected void onPause(){resumed=false;if((checking||busy)&&session<0){cancelled=true;queue.clear();advance=false;ReleaseClient c=client;if(c!=null)c.cancel();if(current==null&&!checking){busy=false;controls();}}super.onPause();}
    @Override protected void onDestroy(){destroyed=true;cancelled=true;ReleaseClient c=client;if(c!=null)c.cancel();if(session>=0)abandon(session);clearSession();worker.shutdownNow();InstallResultReceiver.controller.clear();cleanFiles();super.onDestroy();}
}
