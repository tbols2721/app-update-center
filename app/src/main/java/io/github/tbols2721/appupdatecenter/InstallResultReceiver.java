package io.github.tbols2721.appupdatecenter;
import android.content.*;
import java.lang.ref.WeakReference;

/** Explicit, non-exported receiver; only active foreground controller handles its nonce/session. */
public final class InstallResultReceiver extends BroadcastReceiver {
    static WeakReference<MainActivity> controller=new WeakReference<>(null);
    @Override public void onReceive(Context context,Intent intent){MainActivity activity=controller.get();if(activity!=null)activity.installResult(intent);}
}
