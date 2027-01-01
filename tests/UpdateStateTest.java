package io.github.tbols2721.appupdatecenter;
import java.util.*;
import static io.github.tbols2721.appupdatecenter.UpdateState.Kind.*;
public final class UpdateStateTest {
    private static int checks;
    private static void yes(boolean value){checks++;if(!value)throw new AssertionError("state check "+checks);}
    private static ReleasePolicy.Archive installed(ReleasePolicy.App a,long code){return new ReleasePolicy.Archive(a.packageId(),"9.9.9",code,a.signer());}
    private static ReleasePolicy.Release release(ReleasePolicy.App a){return new ReleasePolicy.Release(a,a.prefix()+"1.2.3","1.2.3",null,null,null);}
    public static void main(String[] ignored){
        long now=1000000;
        ReleasePolicy.App mappa=ReleasePolicy.APPS.get(0),waylog=ReleasePolicy.APPS.get(1);
        UpdateState.Snapshot empty=UpdateState.Snapshot.empty();
        UpdateState.Snapshot checked=empty.success(release(mappa),1033L,now);
        yes(UpdateState.classify(mappa,installed(mappa,1032),false,empty,now)==NOT_CHECKED);
        yes(UpdateState.classify(mappa,installed(mappa,1032),false,empty.start(),now)==CHECKING);
        yes(UpdateState.classify(mappa,installed(mappa,1032),false,checked,now)==UPDATE_READY);
        yes(UpdateState.classify(mappa,installed(mappa,1033),false,checked,now)==SAME_CODE_DIFFERENT_NAME);
        yes(UpdateState.classify(mappa,new ReleasePolicy.Archive(mappa.packageId(),"1.2.3",1033,mappa.signer()),false,checked,now)==CURRENT);
        yes(UpdateState.classify(mappa,installed(mappa,1034),false,checked,now)==INSTALLED_NEWER);
        yes(UpdateState.classify(mappa,null,false,checked,now)==ABSENT);
        yes(UpdateState.classify(mappa,null,true,checked,now)==BLOCKED);
        yes(UpdateState.classify(mappa,new ReleasePolicy.Archive(mappa.packageId(),"1.2.3",1032,"wrong"),false,checked,now)==BLOCKED);
        UpdateState.Snapshot error=checked.fail("unavailable");
        yes(UpdateState.classify(mappa,installed(mappa,1032),false,error,now)==STALE);
        yes(error.release().equals(checked.release())&&error.checkedAt()==now&&error.code()==1033L&&!error.fresh(now));
        yes(UpdateState.classify(mappa,installed(mappa,1032),false,empty.fail("bad"),now)==UNAVAILABLE);
        yes(UpdateState.classify(mappa,installed(mappa,1032),false,checked,now+UpdateState.MAX_FRESH_MS+1)==STALE);
        yes(UpdateState.classify(mappa,installed(mappa,1032),false,checked,now-1)==STALE);
        UpdateState.Snapshot candidate=empty.success(release(waylog),null,now);
        yes(UpdateState.classify(waylog,installed(waylog,20),false,candidate,now)==CANDIDATE);
        yes(UpdateState.classify(waylog,new ReleasePolicy.Archive(waylog.packageId(),"1.2.3",20,waylog.signer()),false,candidate,now)==CANDIDATE);
        yes(UpdateState.classify(waylog,installed(waylog,20),false,candidate.success(release(waylog),21L,now),now)==UPDATE_READY);
        // A later unrelated successful lookup must not erase another app's failure/last good result.
        Map<ReleasePolicy.App,UpdateState.Snapshot> mixed=new LinkedHashMap<>();
        mixed.put(mappa,error);mixed.put(waylog,candidate);mixed.put(waylog,candidate.success(release(waylog),21L,now+1));
        yes(mixed.get(mappa)==error&&mixed.get(mappa).failure().equals("unavailable"));
        yes(UpdateState.classify(mappa,installed(mappa,1032),false,mixed.get(mappa),now+1)==STALE);
        yes(UpdateState.classify(waylog,installed(waylog,20),false,mixed.get(waylog),now+1)==UPDATE_READY);
        for(UpdateState.Kind kind:UpdateState.Kind.values()){
            boolean expected=Set.of(NOT_CHECKED,UPDATE_READY,CANDIDATE,UNAVAILABLE,STALE).contains(kind);
            yes(UpdateState.queueEligible(kind)==expected);yes(UpdateState.individualEligible(kind)==(expected||kind==ABSENT));
        }
        // The real queue uses this decision for every result, including failures before Android staging.
        for(UpdateState.Outcome outcome:UpdateState.Outcome.values()){
            yes(UpdateState.advance(outcome,false)==(outcome==UpdateState.Outcome.UPDATED||outcome==UpdateState.Outcome.NO_NEWER));
            yes(!UpdateState.advance(outcome,true));
        }
        // Same Batch implementation is used by MainActivity when onPause/cancel/finish stop a queue.
        UpdateState.Batch beforeCommit=new UpdateState.Batch(5);
        beforeCommit.begin();beforeCommit.stop();
        yes(!beforeCommit.finish(UpdateState.preCommitFailure(true)));yes(beforeCommit.notStarted()==4);
        yes(beforeCommit.summary(false).contains("4 remaining not started"));
        UpdateState.Batch failed=new UpdateState.Batch(3);
        failed.begin();yes(failed.finish(UpdateState.Outcome.UPDATED));failed.begin();
        yes(!failed.finish(UpdateState.preCommitFailure(false)));yes(failed.updated==1&&failed.notStarted()==1);
        UpdateState.Batch pending=new UpdateState.Batch(4);
        pending.begin();pending.stop();
        // Cancel after commit: verified success can still arrive, but no later item starts.
        yes(UpdateState.installerOutcome(true,true,false,true)==UpdateState.Outcome.UPDATED);
        yes(!pending.finish(UpdateState.installerOutcome(true,true,false,true)));
        yes(pending.updated==1&&pending.notStarted()==3);
        try{pending.begin();throw new AssertionError("Cancelled batch advanced");}catch(IllegalStateException expected){checks++;}
        UpdateState.Batch unknown=new UpdateState.Batch(2);
        unknown.begin();unknown.stop();yes(!unknown.finish(UpdateState.Outcome.UNRESOLVED));
        yes(unknown.updated==0&&unknown.notStarted()==1);
        yes(UpdateState.installerOutcome(true,false,false,false)==UpdateState.Outcome.UNRESOLVED);
        yes(UpdateState.installerOutcome(false,false,true,true)==UpdateState.Outcome.CANCELLED);
        yes(UpdateState.installerOutcome(false,false,true,false)==UpdateState.Outcome.DECLINED);
        yes(UpdateState.installerOutcome(false,false,false,false)==UpdateState.Outcome.FAILED);
        yes(UpdateState.canShowPrompt(true,false,false,true,false));
        yes(!UpdateState.canShowPrompt(true,true,false,true,false));
        yes(!UpdateState.canShowPrompt(false,false,false,true,false));
        yes(!UpdateState.canShowPrompt(true,false,true,true,false));
        yes(!UpdateState.canShowPrompt(true,false,false,true,true));
        yes(!UpdateState.canShowPrompt(true,false,false,false,false));
        UpdateState.Batch complete=new UpdateState.Batch(2);
        complete.begin();yes(complete.finish(UpdateState.Outcome.NO_NEWER));complete.begin();
        yes(complete.finish(UpdateState.Outcome.UPDATED));yes(complete.notStarted()==0);
        yes(complete.summary(true).contains("Queue complete · 1 updated · 1 no newer release"));
        // Cancel while waiting to advance (no active item).
        UpdateState.Batch idleStop=new UpdateState.Batch(3);idleStop.begin();yes(idleStop.finish(UpdateState.Outcome.NO_NEWER));
        idleStop.stop();yes(idleStop.notStarted()==2);
        try{idleStop.begin();throw new AssertionError("Paused batch advanced");}catch(IllegalStateException expected){checks++;}
        System.out.println(checks+" dashboard state and queue assertions passed");
    }
}
