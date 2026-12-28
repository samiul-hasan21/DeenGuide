package com.samiul.deenguide;

import android.app.*;
import android.app.job.*;
import android.content.*;
import android.os.Build;
import java.util.concurrent.*;

public final class UpdateJob extends JobService {
    static final int ID=710342;
    static final String CHANNEL="app_updates";
    static final long HOUR=3600000L;
    private ExecutorService worker;
    private volatile boolean stopped;

    static SharedPreferences prefs(Context context){
        return context.getSharedPreferences("app_updates",MODE_PRIVATE);
    }
    static boolean enabled(Context c){
        NotificationManager m=c.getSystemService(NotificationManager.class);
        NotificationChannel channel=m.getNotificationChannel(CHANNEL);
        return prefs(c).getBoolean("notify",true) && m.areNotificationsEnabled()
            && (channel==null || channel.getImportance()!=NotificationManager.IMPORTANCE_NONE)
            && (Build.VERSION.SDK_INT<33||c.checkSelfPermission(android.Manifest.permission.POST_NOTIFICATIONS)==0);
    }
    static void schedule(Context c){
        if(!UpdateManager.supported(c))return;
        NotificationManager m=c.getSystemService(NotificationManager.class);
        m.createNotificationChannel(new NotificationChannel(CHANNEL,GuideWidget.bn(c)?"অ্যাপ আপডেট":"App updates",NotificationManager.IMPORTANCE_DEFAULT));
        JobScheduler jobs=c.getSystemService(JobScheduler.class);
        if(!enabled(c)){
            jobs.cancel(ID);
            m.cancel(ID);
            return;
        }
        if(jobs.getPendingJob(ID)==null)
            jobs.schedule(new JobInfo.Builder(ID,new ComponentName(c,UpdateJob.class))
                .setRequiredNetworkType(JobInfo.NETWORK_TYPE_ANY)
                .setPeriodic(HOUR).setPersisted(true).build());
    }
    static boolean due(Context c,long code){
        SharedPreferences p=prefs(c);
        return p.getLong("laterCode",-1)!=code || System.currentTimeMillis()>=p.getLong("laterUntil",0);
    }
    private void check() throws Exception {
        if(!enabled(this))return;
        UpdateSource.Release r=UpdateManager.latest(this);
        if(stopped||r==null||!due(this,r.code)||!enabled(this)
                ||prefs(this).getLong("notified",-1)==r.code)return;
        Intent i=new Intent(this,MainActivity.class).putExtra("openUpdates",true)
            .addFlags(Intent.FLAG_ACTIVITY_CLEAR_TOP|Intent.FLAG_ACTIVITY_SINGLE_TOP);
        PendingIntent tap=PendingIntent.getActivity(this,ID,i,PendingIntent.FLAG_IMMUTABLE|PendingIntent.FLAG_UPDATE_CURRENT);
        Notification notification=new Notification.Builder(this,CHANNEL)
            .setSmallIcon(R.drawable.ic_notif)
            .setContentTitle(GuideWidget.bn(this)?"দ্বীনগাইড "+r.version+" এসেছে":"DeenGuide "+r.version+" is available")
            .setContentText(GuideWidget.bn(this)?"নতুন সুবিধাগুলো দেখুন এবং অ্যাপ থেকে আপডেট করুন।":"See what’s new and update from the app.")
            .setAutoCancel(true).setOnlyAlertOnce(true).setContentIntent(tap).build();
        getSystemService(NotificationManager.class).notify(ID,notification);
        prefs(this).edit().putLong("notified",r.code).apply();
    }
    @Override public boolean onStartJob(JobParameters params){
        stopped=false;
        worker=Executors.newSingleThreadExecutor();
        worker.execute(()->{
            try{check();}catch(Exception ignored){/* No alerts for network errors. Try at the next interval. */}
            finally{if(!stopped)jobFinished(params,false);}
        });
        worker.shutdown();
        return true;
    }
    @Override public boolean onStopJob(JobParameters params){
        stopped=true;
        if(worker!=null)worker.shutdownNow();
        return false;
    }
}
