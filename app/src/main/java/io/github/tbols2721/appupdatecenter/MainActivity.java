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
    private final Map<ReleasePolicy.App,UpdateState.Snapshot> latest=new LinkedHashMap<>();
    private final Map<ReleasePolicy.App,UpdateState.Kind> kinds=new LinkedHashMap<>();
    private final Map<ReleasePolicy.App,String> outcomes=new LinkedHashMap<>();
    private TextView queueSummary;
    private String operationHeadline="Check releases or update installed apps.";
    private UpdateState.Batch batch;
    private Runnable committedCancelDeadline;
    private final Handler clock=new Handler(Looper.getMainLooper());
    private final Runnable updateClock=new Runnable(){public void run(){if(!destroyed&&resumed){if(!busy&&!checking)refresh();clock.postDelayed(this,60000);}}};
    private TextView headline; private Button all,check,cancel,whatsNew; private ProgressBar progress;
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
        TextView title=text("App Update Center",28,TEXT);title.setTypeface(null,Typeface.BOLD);title.setAccessibilityHeading(true);add(content,title,10);
        add(content,text("Five apps. One queue. Android approves each update.",16,MUTED),8);
        whatsNew=button("What's new",false);
        whatsNew.setOnClickListener(v->showChangelog());
        add(content,whatsNew,8);
        headline=text(operationHeadline,14,TEXT);headline.setAccessibilityLiveRegion(View.ACCESSIBILITY_LIVE_REGION_POLITE);add(content,headline,16);
        queueSummary=text("",14,MUTED);queueSummary.setAccessibilityLiveRegion(View.ACCESSIBILITY_LIVE_REGION_POLITE);add(content,queueSummary,6);
        progress=new ProgressBar(this);progress.setVisibility(View.GONE);add(content,progress,8);
        all=button("Update all installed apps",true);all.setOnClickListener(v->beginAll());add(content,all,12);
        check=button("Check releases",false);check.setOnClickListener(v->beginCheck());add(content,check,8);
        cancel=button("Cancel queue",false);cancel.setEnabled(false);cancel.setOnClickListener(v->cancelQueue());add(content,cancel,8);
        for(ReleasePolicy.App app:ReleasePolicy.APPS){
            LinearLayout card=vertical();card.setBackground(rounded(PANEL,16));card.setPadding(dp(16),dp(14),dp(16),dp(14));
            TextView name=text(app.name(),20,TEXT);name.setTypeface(null,Typeface.BOLD);name.setAccessibilityHeading(true);add(card,name,0);
            TextView badge=text("Checking installed version…",14,MUTED);status.put(app,badge);add(card,badge,6);
            CheckBox opt=new CheckBox(this);opt.setText("Include in installed-app queue");opt.setContentDescription("Include "+app.name()+" in installed-app queue");opt.setTextColor(MUTED);opt.setMinHeight(dp(48));opt.setChecked(true);opt.setOnCheckedChangeListener((b,v)->updateControls());include.put(app,opt);add(card,opt,4);
            Button action=button("Check and update",false);actions.put(app,action);action.setOnClickListener(v->beginOne(app));add(card,action,12);add(content,card,12);
        }
        add(content,text("Checks and downloads contact only GitHub’s public release services. No account, analytics, background service or silent install. Existing data stays with the installed app if Android accepts its update.",13,MUTED),18);
        setContentView(scroll);
    }
    private void showChangelog(){
        if(!resumed||destroyed||busy||checking)return;
        String details;
        try{
            PackageInfo self=getPackageManager().getPackageInfo(getPackageName(),0);
            details=Changelog.display(Changelog.read(getAssets().open("CHANGELOG.md")),self.versionName,self.getLongVersionCode());
        }catch(Exception ignored){
            details="Release history is unavailable for this installed version.";
        }
        ScrollView page=new ScrollView(this);
        TextView notes=text(details,16,TEXT);
        notes.setPadding(dp(24),dp(12),dp(24),dp(16));
        page.addView(notes);
        new AlertDialog.Builder(this).setTitle("What's new in App Update Center")
            .setView(page).setPositiveButton("Close",null).show();
    }
    private static String safeVersion(String v){return v.matches("[A-Za-z0-9._+-]{1,40}")?v:"unknown";}
    private UpdateState.Snapshot snapshot(ReleasePolicy.App a){return latest.getOrDefault(a,UpdateState.Snapshot.empty());}
    private void message(String value){operationHeadline=value;headline.setText(value);}
    private String time(long ms){return android.text.format.DateFormat.getDateFormat(this).format(new Date(ms))+" "+android.text.format.DateFormat.getTimeFormat(this).format(new Date(ms));}
    private void updateControls(){
        if(headline==null||queueSummary==null||all==null||check==null||cancel==null||progress==null)return;
        boolean idle=!busy&&!checking&&!destroyed;
        int ready=0,needCheck=0,eligible=0,currentCount=0,absent=0,issues=0;
        for(ReleasePolicy.App a:ReleasePolicy.APPS){
            UpdateState.Kind k=kinds.get(a);if(k==null)continue;
            if(k==UpdateState.Kind.UPDATE_READY)ready++;
            if(k==UpdateState.Kind.NOT_CHECKED||k==UpdateState.Kind.CANDIDATE)needCheck++;
            if(k==UpdateState.Kind.CURRENT||k==UpdateState.Kind.SAME_CODE_DIFFERENT_NAME||k==UpdateState.Kind.INSTALLED_NEWER)currentCount++;
            if(k==UpdateState.Kind.ABSENT)absent++;
            if(k==UpdateState.Kind.BLOCKED||k==UpdateState.Kind.STALE||k==UpdateState.Kind.UNAVAILABLE)issues++;
            CheckBox box=include.get(a);Button action=actions.get(a);if(box==null||action==null)continue;
            box.setEnabled(idle&&UpdateState.queueEligible(k));
            action.setEnabled(idle&&UpdateState.individualEligible(k));
            if(box.isChecked()&&UpdateState.queueEligible(k))eligible++;
        }
        queueSummary.setText(ready+" ready · "+needCheck+" need verification · "+currentCount+" no newer code\n"+absent+" not installed · "+issues+" installed apps need attention\n"+eligible+" installed apps selected for fresh verification");
        all.setEnabled(idle&&eligible>0);check.setEnabled(idle);whatsNew.setEnabled(idle);cancel.setEnabled(!idle&&!destroyed&&!cancelled);progress.setVisibility(idle?View.GONE:View.VISIBLE);
    }
    private void controls(){refresh();}
    private void refresh(){
        long now=System.currentTimeMillis();
        for(ReleasePolicy.App a:ReleasePolicy.APPS){
            ReleasePolicy.Archive i=null;boolean error=false;try{i=installed(a);}catch(Exception e){error=true;}
            UpdateState.Snapshot snap=snapshot(a);UpdateState.Kind kind=UpdateState.classify(a,i,error,snap,now);kinds.put(a,kind);
            String line=error?"Installed identity unavailable":i==null?"Not installed":"Installed "+safeVersion(i.version())+" ("+i.versionCode()+")";
            if(snap.release()!=null)line+="\nPublished "+snap.release().version()+(snap.code()==null?" · version code not yet verified":" ("+snap.code()+")")+" · checked "+time(snap.checkedAt())+(snap.fresh(now)?"":" · last known");
            if(snap.failure()!=null)line+="\n"+snap.failure();
            if(kind!=UpdateState.Kind.ABSENT)line+="\n"+UpdateState.label(kind);
            else if(snap.checking())line+="\nChecking release…";
            if(outcomes.containsKey(a))line+="\n"+outcomes.get(a);
            status.get(a).setText(line);
            actions.get(a).setText(switch(kind){
                case ABSENT -> "Install this app…";
                case UPDATE_READY -> "Update this app";
                case CANDIDATE,NOT_CHECKED -> "Check and update";
                case UNAVAILABLE,STALE -> "Retry check and update";
                case CURRENT -> "Up to date";
                case SAME_CODE_DIFFERENT_NAME -> "Same code · no newer release";
                case INSTALLED_NEWER -> "Installed version is newer";
                case BLOCKED -> "Blocked";
                case CHECKING -> "Checking…";
            });
            actions.get(a).setContentDescription(actions.get(a).getText()+": "+a.name());
        }
        updateControls();
    }
    private ReleasePolicy.Archive identity(PackageInfo p){
        if(p==null||p.signingInfo==null||p.versionName==null)throw ReleasePolicy.invalid();
        Signature[] s=p.signingInfo.getApkContentsSigners();if(s==null||s.length!=1||p.signingInfo.hasMultipleSigners())throw ReleasePolicy.invalid();
        try{return new ReleasePolicy.Archive(p.packageName,p.versionName,p.getLongVersionCode(),ReleasePolicy.hex(MessageDigest.getInstance("SHA-256").digest(s[0].toByteArray())));}catch(Exception e){throw ReleasePolicy.invalid();}
    }
    private ReleasePolicy.Archive installed(ReleasePolicy.App a){try{return identity(getPackageManager().getPackageInfo(a.packageId(),PackageManager.GET_SIGNING_CERTIFICATES));}catch(PackageManager.NameNotFoundException e){return null;}}
    private ReleasePolicy.Archive archive(File f){return identity(getPackageManager().getPackageArchiveInfo(f.getAbsolutePath(),PackageManager.GET_SIGNING_CERTIFICATES));}
    private boolean permission(){if(getPackageManager().canRequestPackageInstalls())return true;new AlertDialog.Builder(this).setTitle("Android install permission").setMessage("Allow installs from App Update Center in Android settings, then return and tap Update again. Android will still ask before each install.").setNegativeButton("Not now",null).setPositiveButton("Open settings",(d,w)->startActivity(new Intent(Settings.ACTION_MANAGE_UNKNOWN_APP_SOURCES,Uri.parse("package:"+getPackageName())))).show();return false;}
    private void beginCheck(){
        if(busy||checking||!resumed)return;checking=true;cancelled=false;outcomes.clear();
        for(ReleasePolicy.App a:ReleasePolicy.APPS)latest.put(a,snapshot(a).start());
        message("Checking five public releases…");controls();ReleaseClient c=new ReleaseClient();client=c;
        worker.execute(()->{
            for(ReleasePolicy.App a:ReleasePolicy.APPS){
                if(c.cancelled.get())break;
                try{ReleasePolicy.Release r=c.latest(a);Long code=c.verifyManifest(r);c.check();
                    runOnUiThread(()->{if(!destroyed&&!cancelled){latest.put(a,snapshot(a).success(r,code,System.currentTimeMillis()));refresh();}});
                }catch(Exception e){runOnUiThread(()->{if(!destroyed&&!cancelled){latest.put(a,snapshot(a).fail("Release check blocked or unavailable · retry"));refresh();}});}
            }
            runOnUiThread(()->{if(!destroyed){
                checking=false;client=null;int ok=0,failed=0,notCompleted=0;
                for(ReleasePolicy.App a:ReleasePolicy.APPS){UpdateState.Snapshot snap=snapshot(a);if(snap.checking()){latest.put(a,snap.fail("Check cancelled"));notCompleted++;}else if(snap.failure()==null)ok++;else failed++;}
                message(cancelled?"Check cancelled. "+ok+" checked · "+failed+" failed · "+notCompleted+" not completed.": "Checked "+ok+" of 5 releases · "+failed+" failed. No apps changed.");controls();
            }});
        });
    }
    private void beginAll(){if(busy||checking||!resumed)return;refresh();queue.clear();allowNew=false;
        for(ReleasePolicy.App a:ReleasePolicy.APPS){if(include.get(a).isChecked()&&UpdateState.queueEligible(kinds.get(a)))queue.add(a);}
        if(queue.isEmpty()){message("No selected installed apps. Check releases or install an absent app individually.");return;}
        if(!permission()){queue.clear();return;}startQueue();
    }
    private void beginOne(ReleasePolicy.App a){if(busy||checking||!resumed)return;refresh();if(!UpdateState.individualEligible(kinds.get(a)))return;try{boolean missing=installed(a)==null;if(missing){new AlertDialog.Builder(this).setTitle("Install "+a.name()+"?").setMessage("This app is not installed. Download only its verified public release and ask Android to install it.").setNegativeButton("Cancel",null).setPositiveButton("Continue",(d,w)->single(a,true)).show();}else single(a,false);}catch(Exception e){status.get(a).setText("Installed identity unavailable · blocked");}}
    private void single(ReleasePolicy.App a,boolean missing){if(busy||checking||!resumed||!permission())return;queue.clear();queue.add(a);allowNew=missing;startQueue();}
    private void startQueue(){busy=true;cancelled=false;batch=new UpdateState.Batch(queue.size());for(ReleasePolicy.App a:queue)outcomes.remove(a);controls();next();}
    private void next(){if(destroyed||cancelled||!busy)return;if(!resumed){advance=true;return;}advance=false;current=queue.poll();if(current==null){busy=false;message(batch.summary(true));controls();return;}
        batch.begin();final ReleasePolicy.App a=current; final boolean newInstall=allowNew; ReleaseClient c=new ReleaseClient();client=c;
        latest.put(a,snapshot(a).start());message("Checking "+batch.started+" of "+batch.total+" · "+a.name());outcomes.put(a,"Checking repository and release…");refresh();
        worker.execute(()->{
            File f=null;try{
                ReleasePolicy.Archive i=installed(a);if(i==null&&!newInstall)throw new IllegalStateException("Not installed");if(i!=null&&!a.signer().equals(i.signer()))throw ReleasePolicy.invalid();
                ReleasePolicy.Release r=c.latest(a);Long code=c.verifyManifest(r);c.check();
                runOnUiThread(()->{if(!destroyed&&!cancelled){latest.put(a,snapshot(a).success(r,code,System.currentTimeMillis()));outcomes.put(a,"Release metadata checks passed");refresh();}});
                if(i!=null&&(code!=null&&code<=i.versionCode())){runOnUiThread(()->finishItem(a,cancelled?"Cancelled before Android commit":"No newer release found",cancelled?UpdateState.Outcome.CANCELLED:UpdateState.Outcome.NO_NEWER));return;}
                runOnUiThread(()->{if(!destroyed&&!cancelled){outcomes.put(a,"Downloading verified release asset…");refresh();}});
                f=File.createTempFile("verified-",".apk",scratch);c.download(r,f);c.check();ReleasePolicy.Archive candidate=archive(f);
                // A release without metadata only gets an exact numeric code after verifying the APK identity.
                if(code==null&&i!=null){ReleasePolicy.verifyArchive(r,null,null,candidate,true);if(candidate.versionCode()<=i.versionCode()){runOnUiThread(()->{if(!destroyed&&!cancelled)latest.put(a,snapshot(a).success(r,candidate.versionCode(),System.currentTimeMillis()));finishItem(a,cancelled?"Cancelled before Android commit":"No newer release found",cancelled?UpdateState.Outcome.CANCELLED:UpdateState.Outcome.NO_NEWER);});return;}}
                ReleasePolicy.verifyArchive(r,code,installed(a),candidate,newInstall);
                File ready=f;f=null;runOnUiThread(()->{if(destroyed||cancelled||!resumed){ready.delete();finishItem(a,"Cancelled; nothing installed",UpdateState.Outcome.CANCELLED);return;}latest.put(a,snapshot(a).success(r,candidate.versionCode(),System.currentTimeMillis()));outcomes.put(a,"Verified "+candidate.version()+" · waiting for Android approval");refresh();stage(a,r,code,candidate,ready,newInstall);});
            }catch(Exception e){runOnUiThread(()->finishItem(a,cancelled?"Cancelled; nothing installed":"Blocked or unavailable · retry after checking the release",UpdateState.preCommitFailure(cancelled)));}finally{if(f!=null)f.delete();}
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
        }catch(Exception e){if(id>=0)abandon(id);runOnUiThread(()->finishItem(a,cancelled?"Cancelled before Android commit":"Staging blocked; no update committed",UpdateState.preCommitFailure(cancelled)));}finally{f.delete();}});
    }
    private void commit(ReleasePolicy.App a,ReleasePolicy.Release r,Long code,ReleasePolicy.Archive candidate,int ready,boolean newInstall){
        if(destroyed||cancelled||!resumed||!getPackageManager().canRequestPackageInstalls()){abandon(ready);finishItem(a,"Paused; start the update again",UpdateState.Outcome.CANCELLED);return;}
        boolean commitAttempted=false;
        try{ReleasePolicy.verifyArchive(r,code,installed(a),candidate,newInstall);session=ready;expected=candidate;nonce=UUID.randomUUID().toString();confirmationLaunched=false;Intent i=new Intent(this,InstallResultReceiver.class).setAction("io.github.tbols2721.appupdatecenter.INSTALL_RESULT").setData(Uri.parse("updatecenter://session/"+nonce));callback=PendingIntent.getBroadcast(this,ready,i,PendingIntent.FLAG_UPDATE_CURRENT|PendingIntent.FLAG_MUTABLE);try(PackageInstaller.Session s=getPackageManager().getPackageInstaller().openSession(ready)){commitAttempted=true;s.commit(callback.getIntentSender());}message("Confirm "+a.name()+" in Android when prompted.");}catch(Exception e){abandon(ready);finishItem(a,commitAttempted?"Android commit result unresolved":"Install could not start",commitAttempted?UpdateState.Outcome.UNRESOLVED:UpdateState.Outcome.FAILED);}
    }
    void installResult(Intent intent){if(destroyed||session<0||intent==null||!"io.github.tbols2721.appupdatecenter.INSTALL_RESULT".equals(intent.getAction())||!Uri.parse("updatecenter://session/"+nonce).equals(intent.getData())||intent.getIntExtra(PackageInstaller.EXTRA_SESSION_ID,-1)!=session)return;
        int result=intent.getIntExtra(PackageInstaller.EXTRA_STATUS,PackageInstaller.STATUS_FAILURE);
        if(result==PackageInstaller.STATUS_PENDING_USER_ACTION){
            if(cancelled){abandon(session);return;} // never show a new system prompt after cancel
            if(confirmationLaunched)return;
            confirmation=intent.getParcelableExtra(Intent.EXTRA_INTENT,Intent.class);
            if(confirmation==null){abandon(session);finishItem(current,"Android confirmation unavailable",UpdateState.Outcome.UNRESOLVED);return;}
            showConfirmation();return;
        }
        ReleasePolicy.App a=current;boolean exact=false;
        if(result==PackageInstaller.STATUS_SUCCESS)try{ReleasePolicy.Archive got=installed(a);exact=got!=null&&got.equals(expected);}catch(Exception ignored){}
        UpdateState.Outcome outcome=UpdateState.installerOutcome(result==PackageInstaller.STATUS_SUCCESS,exact,result==PackageInstaller.STATUS_FAILURE_ABORTED,cancelled);
        String detail=switch(outcome){
            case UPDATED -> "Updated · Android confirmed";
            case CANCELLED -> "Android cancelled or aborted installation";
            case DECLINED -> "Android declined or aborted installation";
            case UNRESOLVED -> "Android reported success; installed identity could not be verified";
            default -> "Android installation failed";
        };
        finishItem(a,detail,outcome);
    }
    private void showConfirmation(){if(!UpdateState.canShowPrompt(resumed,cancelled,destroyed,confirmation!=null,confirmationLaunched))return;Intent launch=confirmation;confirmation=null;confirmationLaunched=true;try{startActivity(launch);}catch(RuntimeException e){abandon(session);finishItem(current,"Android confirmation could not be shown; result unresolved",UpdateState.Outcome.UNRESOLVED);}}
    private void finishItem(ReleasePolicy.App a,String result,UpdateState.Outcome outcome){
        if(destroyed||a==null||a!=current)return;
        client=null;clearSession();outcomes.put(a,result);current=null;
        if(outcome==UpdateState.Outcome.FAILED||outcome==UpdateState.Outcome.CANCELLED||outcome==UpdateState.Outcome.UNRESOLVED)latest.put(a,snapshot(a).fail(result));
        if(!batch.finish(outcome)){
            queue.clear();busy=false;advance=false;message(batch.summary(false)+" "+result);controls();return;
        }
        next();
    }
    private void clearSession(){if(committedCancelDeadline!=null){clock.removeCallbacks(committedCancelDeadline);committedCancelDeadline=null;}if(callback!=null)callback.cancel();callback=null;session=-1;expected=null;nonce=null;confirmation=null;confirmationLaunched=false;}
    private void abandon(int id){try{getPackageManager().getPackageInstaller().abandonSession(id);}catch(RuntimeException ignored){}}
    private void cancelQueue(){
        if(cancelled)return;
        cancelled=true;advance=false;
        ReleaseClient c=client;if(c!=null)c.cancel();
        if(busy&&batch!=null)batch.stop();
        // Keep remaining count in Batch; discard no work until the active item has a terminal result.
        if(session>=0){
            int pendingSession=session;ReleasePolicy.App pending=current;
            confirmation=null; // do not start a new approval prompt
            abandon(pendingSession);
            message("Stopping queue · awaiting Android result for "+pending.name()+". No further updates will start.");
            committedCancelDeadline=()->{
                if(destroyed||session!=pendingSession||current!=pending)return;
                // The OS may still finish a committed install. Don't invent a cancelled or successful result.
                finishItem(pending,"Android install result unresolved. Installed version shown below; recheck before retrying.",UpdateState.Outcome.UNRESOLVED);
            };
            clock.postDelayed(committedCancelDeadline,15000);
        }else if(current==null&&!checking){
            queue.clear();busy=false;message(batch==null?"Queue stopped.":batch.summary(false));
        }else message(checking?"Cancelling release check…":"Stopping queue before Android commit…");
        controls();
    }
    private void cleanFiles(){if(scratch==null)return;File[] files=scratch.listFiles();if(files!=null)for(File f:files)if(f.isFile()&&f.getName().startsWith("verified-")&&f.getName().endsWith(".apk"))f.delete();}
    @Override protected void onResume(){super.onResume();resumed=true;clock.removeCallbacks(updateClock);clock.postDelayed(updateClock,60000);if(confirmation!=null)showConfirmation();else if(advance&&busy&&!cancelled)next();else if(!busy&&!checking)refresh();}
    @Override protected void onPause(){resumed=false;clock.removeCallbacks(updateClock);if((checking||busy)&&session<0)cancelQueue();super.onPause();}
    @Override protected void onDestroy(){destroyed=true;clock.removeCallbacks(updateClock);cancelled=true;ReleaseClient c=client;if(c!=null)c.cancel();if(session>=0)abandon(session);clearSession();worker.shutdownNow();InstallResultReceiver.controller.clear();cleanFiles();super.onDestroy();}
}
