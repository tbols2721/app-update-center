package io.github.tbols2721.appupdatecenter;

/** Local display state only. Every install still runs the independent release trust policy. */
final class UpdateState {
    static final long MAX_FRESH_MS = 15 * 60 * 1000L;
    enum Kind { NOT_CHECKED, CHECKING, UPDATE_READY, CANDIDATE, CURRENT, SAME_CODE_DIFFERENT_NAME, INSTALLED_NEWER, ABSENT, BLOCKED, UNAVAILABLE, STALE }
    record Snapshot(ReleasePolicy.Release release, Long code, long checkedAt, String failure, boolean checking) {
        static Snapshot empty() { return new Snapshot(null,null,0,null,false); }
        Snapshot start() { return new Snapshot(release,code,checkedAt,null,true); }
        Snapshot success(ReleasePolicy.Release r,Long c,long now) { return new Snapshot(r,c,now,null,false); }
        Snapshot fail(String message) { return new Snapshot(release,code,checkedAt,message,false); }
        boolean fresh(long now) { return release!=null && failure==null && !checking && now>=checkedAt && now-checkedAt<=MAX_FRESH_MS; }
    }
    static Kind classify(ReleasePolicy.App app, ReleasePolicy.Archive installed, boolean identityError, Snapshot s,long now) {
        if(identityError || installed!=null && !app.signer().equals(installed.signer())) return Kind.BLOCKED;
        if(installed==null) return Kind.ABSENT;
        if(s.checking()) return Kind.CHECKING;
        if(s.failure()!=null) return s.release()==null ? Kind.UNAVAILABLE : Kind.STALE;
        if(s.release()==null) return Kind.NOT_CHECKED;
        if(!s.fresh(now)) return Kind.STALE;
        if(s.code()==null) return Kind.CANDIDATE;
        if(s.code()>installed.versionCode()) return Kind.UPDATE_READY;
        if(s.code()==installed.versionCode())return s.release().version().equals(installed.version())?Kind.CURRENT:Kind.SAME_CODE_DIFFERENT_NAME;
        return Kind.INSTALLED_NEWER;
    }
    static boolean queueEligible(Kind k) {
        return k==Kind.NOT_CHECKED || k==Kind.UPDATE_READY || k==Kind.CANDIDATE || k==Kind.STALE || k==Kind.UNAVAILABLE;
    }
    static boolean individualEligible(Kind k) { return queueEligible(k)||k==Kind.ABSENT; }
    enum Outcome { UPDATED, NO_NEWER, FAILED, CANCELLED, DECLINED, UNRESOLVED }
    static boolean advance(Outcome outcome,boolean cancelled) { return !cancelled && (outcome==Outcome.UPDATED||outcome==Outcome.NO_NEWER); }
    /** Actual queue accounting: remaining counts only entries never started, even after cancel clears the list. */
    static final class Batch {
        final int total;
        int started, completed, updated, noNewer;
        boolean stopped;
        Batch(int count){if(count<=0)throw new IllegalArgumentException("Empty queue");total=count;}
        void begin(){if(stopped||started!=completed||started>=total)throw new IllegalStateException("Queue cannot advance");started++;}
        int notStarted(){return total-started;}
        void stop(){stopped=true;}
        boolean finish(Outcome outcome){
            if(started!=completed+1)throw new IllegalStateException("No current item");
            completed++;
            if(outcome==Outcome.UPDATED)updated++;
            if(outcome==Outcome.NO_NEWER)noNewer++;
            if(!advance(outcome,stopped))stop();
            return !stopped;
        }
        String summary(boolean done){
            return (done?"Queue complete":"Queue stopped")+" · "+updated+" updated · "+noNewer+" no newer release · "+notStarted()+" remaining not started.";
        }
    }
    static Outcome preCommitFailure(boolean cancelled){return cancelled?Outcome.CANCELLED:Outcome.FAILED;}
    static boolean canShowPrompt(boolean resumed,boolean cancelled,boolean destroyed,boolean available,boolean shown){
        return resumed&&!cancelled&&!destroyed&&available&&!shown;
    }
    /** No callback/readback means unresolved, even if a later local scan shows a different package version. */
    static Outcome installerOutcome(boolean successReported,boolean exactReadback,boolean aborted,boolean cancelled){
        if(successReported)return exactReadback?Outcome.UPDATED:Outcome.UNRESOLVED;
        if(aborted)return cancelled?Outcome.CANCELLED:Outcome.DECLINED;
        return Outcome.FAILED;
    }
    static String label(Kind k) {
        return switch(k) {
            case NOT_CHECKED -> "Check needed";
            case CHECKING -> "Checking release";
            case UPDATE_READY -> "Update available";
            case CANDIDATE -> "Candidate release · APK version code not yet verified";
            case CURRENT -> "Up to date";
            case SAME_CODE_DIFFERENT_NAME -> "Same version code · different version name · not a newer install";
            case INSTALLED_NEWER -> "Installed version is newer";
            case ABSENT -> "Not installed";
            case BLOCKED -> "Installed identity cannot be verified · blocked";
            case UNAVAILABLE -> "Release check unavailable";
            case STALE -> "Release information is stale";
        };
    }
}
