package com.samiul.deenguide;

import android.app.*;
import android.content.*;
import android.content.pm.*;
import android.net.Uri;
import android.os.Build;
import android.provider.Settings;
import androidx.core.content.FileProvider;
import java.io.*;
import java.util.*;
import java.util.concurrent.*;
import org.json.*;

/** All commands and UI state transitions run on the Activity thread. */
final class UpdateManager {
    private final MainActivity activity;
    private final ExecutorService executor=Executors.newSingleThreadExecutor();
    private final SharedPreferences prefs;
    private UpdateSource.Release offer;
    private File readyFile;
    private boolean started, resumed, openedByTap, checking, explicitCheck, downloading;
    private boolean installOnResume, waitingForPermission, destroyed;
    private long lastCheck;
    private volatile int generation;
    private File folder;
    private static final int NOTIFICATIONS=42;

    UpdateManager(MainActivity owner){
        activity=owner;
        prefs=UpdateJob.prefs(owner);
        folder=new File(owner.getCacheDir(),"updates");
        if(folder.isDirectory()){
            File[] old=folder.listFiles();
            if(old!=null)for(File f:old)if(f.isFile())f.delete();
        }
    }
    static boolean supported(Context c){return UpdateFormat.PACKAGE.equals(c.getPackageName());}
    private static long code(PackageInfo info){
        return Build.VERSION.SDK_INT>=28 ? info.getLongVersionCode():info.versionCode;
    }
    private static byte[] key(Context c) throws IOException {
        try(InputStream in=c.getAssets().open("dg-update.key")){
            byte[] key=new byte[32];
            new DataInputStream(in).readFully(key);
            if(in.read()!=-1)throw new IOException("Wrong key length");
            return key;
        } catch(FileNotFoundException e){return null;}
    }
    static UpdateSource.Release latest(Context c) throws Exception {
        if(!supported(c))throw new IOException("Unsupported package");
        PackageInfo info=c.getPackageManager().getPackageInfo(c.getPackageName(),0);
        return UpdateSource.latest(info.versionName,code(info),key(c));
    }
    private static android.content.pm.Signature[] signatures(PackageInfo p){
        return Build.VERSION.SDK_INT>=28 ? (p.signingInfo==null?null:p.signingInfo.getApkContentsSigners()):p.signatures;
    }
    private void verify(File file,UpdateSource.Release r) throws Exception {
        PackageManager pm=activity.getPackageManager();
        int flags=Build.VERSION.SDK_INT>=28 ? PackageManager.GET_SIGNING_CERTIFICATES:PackageManager.GET_SIGNATURES;
        PackageInfo current=pm.getPackageInfo(activity.getPackageName(),flags);
        PackageInfo next=pm.getPackageArchiveInfo(file.getAbsolutePath(),flags);
        if(next==null || !current.packageName.equals(next.packageName) || !current.packageName.equals(UpdateFormat.PACKAGE)
          || !r.version.equals(next.versionName) || code(next)!=r.code || code(next)<=code(current)
          || next.applicationInfo==null || next.applicationInfo.minSdkVersion>Build.VERSION.SDK_INT)
            throw new SecurityException("Incompatible update");
        android.content.pm.Signature[] ours=signatures(current), theirs=signatures(next);
        if(ours==null||ours.length==0||theirs==null||ours.length!=theirs.length
            || !new HashSet<>(Arrays.asList(ours)).equals(new HashSet<>(Arrays.asList(theirs))))
            throw new SecurityException("Wrong signing certificate");
    }
    private void emit(String state,String detail,int percent){
        if(destroyed)return;
        try{
            JSONObject event=offer==null?new JSONObject():offer.json();
            event.put("state",state).put("message",detail).put("percent",percent)
                .put("notifications",UpdateJob.enabled(activity))
                .put("installed",activity.getPackageManager().getPackageInfo(activity.getPackageName(),0).versionName);
            activity.js("window.updateEvent && window.updateEvent("+event.toString().replace("\u2028","\\u2028").replace("\u2029","\\u2029")+")");
        }catch(Exception ignored){}
    }
    private void send(String state){emit(state,"",0);}
    private void error(String message){emit("error",message,0);}
    void onReady(){
        started=true;
        if(!supported(activity)){send("unsupported");return;}
        UpdateJob.schedule(activity);
        send("settings");
        if(resumed)foreground();
    }
    void onResume(){
        resumed=true;
        if(!started||!supported(activity))return;
        UpdateJob.schedule(activity);
        send("settings");
        if(waitingForPermission){
            waitingForPermission=false;
            if(activity.getPackageManager().canRequestPackageInstalls())install();
            else send("permission");
        }else if(installOnResume){
            installOnResume=false;
            send("ready");
        }else foreground();
    }
    void onPause(){resumed=false;}
    void destroy(){destroyed=true;generation++;executor.shutdownNow();}
    void notificationTap(){
        openedByTap=true;
        if(started&&resumed&&supported(activity))foreground();
    }
    private void foreground(){
        if(openedByTap){openedByTap=false;check(true);}
        else if(System.currentTimeMillis()-lastCheck>900000L && !downloading)check(false);
    }
    void permissionResult(){
        UpdateJob.schedule(activity);
        send("settings");
    }
    private void notifications(boolean enable){
        prefs.edit().putBoolean("notify",enable).remove("notified").apply();
        if(enable && !UpdateJob.enabled(activity)){
            if(Build.VERSION.SDK_INT>=33 && activity.checkSelfPermission(android.Manifest.permission.POST_NOTIFICATIONS)!=0
                && (!prefs.getBoolean("requested",false) ||
                activity.shouldShowRequestPermissionRationale(android.Manifest.permission.POST_NOTIFICATIONS))){
                prefs.edit().putBoolean("requested",true).apply();
                activity.requestPermissions(new String[]{android.Manifest.permission.POST_NOTIFICATIONS},NOTIFICATIONS);
            }else{
                try{
                    String action=activity.getSystemService(NotificationManager.class).areNotificationsEnabled()
                        ? Settings.ACTION_CHANNEL_NOTIFICATION_SETTINGS:Settings.ACTION_APP_NOTIFICATION_SETTINGS;
                    activity.startActivity(new Intent(action).putExtra(Settings.EXTRA_APP_PACKAGE,activity.getPackageName())
                        .putExtra(Settings.EXTRA_CHANNEL_ID,UpdateJob.CHANNEL));
                }catch(ActivityNotFoundException missing){error("Enable notifications in Android settings.");}
            }
        }
        permissionResult();
    }
    void command(String action){
        if(destroyed||action==null)return;
        if(action.equals("ready")){onReady();return;}
        if(!supported(activity)){send("unsupported");return;}
        switch(action){
            case "check":check(true);break;
            case "enable":notifications(true);break;
            case "disable":notifications(false);break;
            case "later":
                if(offer!=null){
                    prefs.edit().putLong("laterCode",offer.code).putLong("laterUntil",System.currentTimeMillis()+24*UpdateJob.HOUR)
                        .remove("notified").apply();
                    activity.getSystemService(NotificationManager.class).cancel(UpdateJob.ID);
                }
                break;
            case "download":
                if(offer!=null && !checking && !downloading){
                    if(readyFile!=null&&readyFile.exists())install();else download();
                }
                break;
            case "cancel":
                if(downloading){generation++;downloading=false;send("cancelled");}
                break;
            case "allow":
                if(offer==null||readyFile==null)return;
                if(activity.getPackageManager().canRequestPackageInstalls()){install();return;}
                try{
                    waitingForPermission=true;
                    activity.startActivity(new Intent(Settings.ACTION_MANAGE_UNKNOWN_APP_SOURCES,
                        Uri.parse("package:"+activity.getPackageName())));
                }catch(ActivityNotFoundException e){
                    waitingForPermission=false;
                    error("Use Android settings to allow installs from DeenGuide, then try again.");
                }
                break;
        }
    }
    private void check(boolean manual){
        if(downloading){send("downloading");return;}
        if(manual){explicitCheck=true;send("checking");}
        if(checking)return;
        checking=true;
        lastCheck=System.currentTimeMillis();
        executor.execute(()->{
            try{
                UpdateSource.Release result=latest(activity);
                activity.runOnUiThread(()->{
                    checking=false;
                    boolean show=explicitCheck;
                    explicitCheck=false;
                    if(destroyed)return;
                    if(offer==null||result==null||!offer.asset.equals(result.asset))readyFile=null;
                    offer=result;
                    if(offer==null){if(show)send("current");return;}
                    if(!resumed&&!show){lastCheck=0;return;}
                    if(show||UpdateJob.due(activity,offer.code)){
                        activity.getSystemService(NotificationManager.class).cancel(UpdateJob.ID);
                        send(show?"available":"automatic");
                    }
                });
            }catch(Exception failure){
                activity.runOnUiThread(()->{
                    checking=false;
                    if(explicitCheck)error("Couldn’t check GitHub for a compatible update. Check your connection and try again later.");
                    explicitCheck=false;
                });
            }
        });
    }
    private void download(){
        final UpdateSource.Release version=offer;
        final int token=++generation;
        downloading=true;
        send("downloading");
        executor.execute(()->{
            File incoming=null,apk=null;
            try{
                if(!folder.isDirectory()&&!folder.mkdirs())throw new IOException();
                if(folder.getUsableSpace()<version.size*2+16*1024*1024L)throw new IOException();
                incoming=File.createTempFile("release-", ".part", folder);
                UpdateSource.download(version,incoming,percent->{
                    if(generation!=token)throw new InterruptedIOException();
                    activity.runOnUiThread(()->{if(generation==token)emit("progress","",percent);});
                });
                if(generation!=token)return;
                activity.runOnUiThread(()->{if(generation==token)send("verifying");});
                apk=File.createTempFile("signed-", ".apk",folder);
                byte[] k=key(activity);
                if(k==null){
                    if(!incoming.renameTo(apk))throw new IOException();
                }else try(InputStream in=new FileInputStream(incoming);OutputStream out=new FileOutputStream(apk)){
                    UpdateFormat.transform(false,version.asset,k,in,out);
                }
                verify(apk,version);
                final File verified=apk;
                apk=null;
                activity.runOnUiThread(()->{
                    if(token!=generation||destroyed){verified.delete();return;}
                    downloading=false;
                    readyFile=verified;
                    if(resumed)install();else installOnResume=true;
                });
            }catch(Exception failure){
                final boolean unsafe=failure instanceof SecurityException||failure instanceof java.security.GeneralSecurityException;
                activity.runOnUiThread(()->{
                    if(token!=generation)return;
                    downloading=false;
                    error(unsafe?"The app could not verify this update. Installation was blocked.":"Update interrupted. Check your connection and storage, then try again.");
                });
            }finally{
                if(incoming!=null)incoming.delete();
                if(apk!=null)apk.delete();
            }
        });
    }
    private void install(){
        if(!resumed){installOnResume=true;return;}
        if(readyFile==null||!readyFile.isFile()){error("Download the update again.");return;}
        if(!activity.getPackageManager().canRequestPackageInstalls()){send("permission");return;}
        try{
            Uri uri=FileProvider.getUriForFile(activity,activity.getPackageName()+".updates",readyFile);
            Intent intent=new Intent(Intent.ACTION_VIEW)
                .setDataAndType(uri,"application/vnd.android.package-archive")
                .addFlags(Intent.FLAG_GRANT_READ_URI_PERMISSION);
            send("ready");
            activity.startActivity(intent);
        }catch(RuntimeException e){error("Android couldn’t open the installer. Check your installation settings.");}
    }
}
