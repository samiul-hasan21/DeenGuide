package com.samiul.deenguide;

import android.app.*;
import android.content.*;
import android.media.*;
import android.media.session.*;
import android.os.*;
import java.io.*;
import java.lang.ref.WeakReference;
import org.json.*;

/** Media owner independent of the WebView, with Android transport and audio focus. */
public final class RecitationService extends Service {
    private static final int ID=46926;
    private static final String CHANNEL="recitation";
    static WeakReference<MainActivity> listener=new WeakReference<>(null);
    static RecitationService current;
    private final Handler main=new Handler(Looper.getMainLooper());
    private MediaSession session;
    private AudioFocusRequest focus;
    private AudioManager manager;
    private MediaPlayer player;
    private JSONArray tracks;
    private String reciter="", ref="", title="";
    private int index;
    private long until;
    private boolean prepared,playing,resume,hasFocus,playWhenReady;
    private final AudioAttributes attrs=new AudioAttributes.Builder()
        .setUsage(AudioAttributes.USAGE_MEDIA).setContentType(AudioAttributes.CONTENT_TYPE_SPEECH).build();
    private final BroadcastReceiver unplug=new BroadcastReceiver(){
        public void onReceive(Context c,Intent i){ pause(false); }
    };

    // Never accept a path, URI or extension supplied by JavaScript for local file access.
    static File cache(Context context,String key){
        if(key==null||!key.matches("[a-z]{2,16}\\|[1-9][0-9]{0,2}:[1-9][0-9]{0,2}"))return null;
        return new File(context.getCacheDir(),"quran-"+key.replace('|','-').replace(':','-')+".mp3");
    }
    static boolean chunk(Context c,String key,int offset,String text,boolean last){
        File file=cache(c,key);
        if(file==null||text==null||text.length()>32768||offset<0)return false;
        File part=new File(file+".part");
        try{
            byte[] bytes=android.util.Base64.decode(text,android.util.Base64.NO_WRAP);
            if(offset>16000000-bytes.length||(offset>0&&offset!=part.length()))return false;
            try(FileOutputStream out=new FileOutputStream(part,offset>0)){out.write(bytes);}
            return !last||part.renameTo(file);
        }catch(Exception e){part.delete();return false;}
    }
    @Override public IBinder onBind(Intent intent){return null;}
    @Override public void onCreate(){
        super.onCreate();
        current=this;
        manager=getSystemService(AudioManager.class);
        focus=new AudioFocusRequest.Builder(AudioManager.AUDIOFOCUS_GAIN)
            .setAudioAttributes(attrs).setWillPauseWhenDucked(true)
            .setOnAudioFocusChangeListener(change->{
                if(change==AudioManager.AUDIOFOCUS_GAIN){hasFocus=true;if(resume)play();}
                else if(change==AudioManager.AUDIOFOCUS_LOSS){hasFocus=false;pause(false);}
                else if(playing)pause(true);
            },main).build();
        session=new MediaSession(this,"DeenGuide");
        session.setCallback(new MediaSession.Callback(){
            @Override public void onPlay(){play();}
            @Override public void onPause(){pause(false);}
            @Override public void onStop(){end(false);}
            @Override public void onSkipToNext(){skip(1);}
            @Override public void onSkipToPrevious(){skip(-1);}
            @Override public void onSeekTo(long time){seek(time);}
        });
        session.setActive(true);
        IntentFilter filter=new IntentFilter(AudioManager.ACTION_AUDIO_BECOMING_NOISY);
        if(Build.VERSION.SDK_INT>=33)registerReceiver(unplug,filter,Context.RECEIVER_NOT_EXPORTED);
        else registerReceiver(unplug,filter);
        getSystemService(NotificationManager.class).createNotificationChannel(
            new NotificationChannel(CHANNEL,local("Quran playback","কুরআন তিলাওয়াত"),NotificationManager.IMPORTANCE_LOW));
    }
    private String local(String en,String bn){return GuideWidget.bn(this)?bn:en;}
    @Override public int onStartCommand(Intent intent,int flags,int id){
        if(intent==null){end(false);return START_NOT_STICKY;}
        String action=intent.getAction();
        if(action!=null){
            if(tracks==null)end(false);else command(action,0);
            return START_NOT_STICKY;
        }
        try{
            JSONObject data=new JSONObject(intent.getStringExtra("playlist"));
            tracks=data.getJSONArray("tracks");
            if(tracks.length()==0||tracks.length()>300)throw new IOException();
            reciter=data.getString("reciter");
            index=0;
            timer(data.optLong("until",0));
            load();
        }catch(Exception invalid){end(true);}
        return START_NOT_STICKY;
    }
    void command(String action,int value){
        if(tracks==null)return;
        switch(action){
            case "stop":end(false);break;
            case "toggle":if(playing||(!prepared&&playWhenReady))pause(false);else play();break;
            case "next":skip(1);break;
            case "previous":skip(-1);break;
            case "track":skip(value);break;
            case "seek":if(prepared)seek((long)player.getDuration()*value/1000);break;
            case "timer":timer(value>0?System.currentTimeMillis()+value*60000L:0);break;
        }
    }
    private final Runnable timeout=()->end(false);
    private void timer(long deadline){
        main.removeCallbacks(timeout);
        until=deadline>System.currentTimeMillis()?deadline:0;
        if(until>0)main.postDelayed(timeout,Math.max(1,until-System.currentTimeMillis()));
    }
    private void skip(int by){
        if(tracks!=null && index+by>=0 && index+by<tracks.length()){index+=by;load();}
    }
    private void seek(long ms){
        if(prepared){player.seekTo(Math.max(0,Math.min(ms,player.getDuration())),MediaPlayer.SEEK_CLOSEST);update();}
    }
    private void load(){
        release();
        try{
            JSONObject t=tracks.getJSONObject(index);
            String key=t.getString("key"),url=t.getString("url");
            File file=cache(this,key);
            if(file==null||!url.matches("https://everyayah\\.com/data/[A-Za-z0-9_-]+/[0-9]{6}\\.mp3"))throw new IOException();
            ref=key.split("\\|")[1];
            title=t.getString("name")+" · "+ref;
            playWhenReady=true;
            update();
            MediaPlayer p=player=new MediaPlayer();
            p.setAudioAttributes(attrs);
            p.setWakeMode(this,PowerManager.PARTIAL_WAKE_LOCK);
            p.setOnPreparedListener(x->{if(player==x){prepared=true;if(playWhenReady)play();else update();}});
            p.setOnCompletionListener(x->{
                if(x!=player)return;
                if(index+1<tracks.length())skip(1);else end(false);
            });
            p.setOnErrorListener((x,what,extra)->{if(x==player)end(true);return true;});
            p.setDataSource(file.exists()?file.getAbsolutePath():url);
            p.prepareAsync();
        }catch(Exception error){end(true);}
    }
    private void play(){
        playWhenReady=true;
        if(!prepared||playing)return;
        if(!hasFocus)hasFocus=manager.requestAudioFocus(focus)==AudioManager.AUDIOFOCUS_REQUEST_GRANTED;
        if(!hasFocus){end(true);return;}
        resume=false;
        player.start();
        playing=true;
        update();
    }
    private void pause(boolean transientLoss){
        playWhenReady=false;
        resume=transientLoss&&playing;
        if(playing){player.pause();playing=false;}
        if(!transientLoss&&hasFocus){manager.abandonAudioFocusRequest(focus);hasFocus=false;}
        if(tracks!=null)update();
    }
    private Notification.Action action(int icon,String label,String cmd){
        PendingIntent i=PendingIntent.getService(this,ID,new Intent(this,RecitationService.class)
            .setAction(cmd),PendingIntent.FLAG_IMMUTABLE|PendingIntent.FLAG_UPDATE_CURRENT);
        return new Notification.Action.Builder(icon,label,i).build();
    }
    private void update(){
        if(tracks==null)return;
        int duration=prepared?player.getDuration():0;
        session.setMetadata(new MediaMetadata.Builder()
            .putString(MediaMetadata.METADATA_KEY_TITLE,title)
            .putString(MediaMetadata.METADATA_KEY_ARTIST,reciter)
            .putLong(MediaMetadata.METADATA_KEY_DURATION,duration).build());
        long actions=PlaybackState.ACTION_PLAY|PlaybackState.ACTION_PAUSE|PlaybackState.ACTION_PLAY_PAUSE|
            PlaybackState.ACTION_SEEK_TO|PlaybackState.ACTION_STOP;
        if(index>0)actions|=PlaybackState.ACTION_SKIP_TO_PREVIOUS;
        if(index+1<tracks.length())actions|=PlaybackState.ACTION_SKIP_TO_NEXT;
        session.setPlaybackState(new PlaybackState.Builder().setActions(actions)
            .setState(!prepared?PlaybackState.STATE_BUFFERING:playing?PlaybackState.STATE_PLAYING:PlaybackState.STATE_PAUSED,
                      prepared?player.getCurrentPosition():0,playing?1f:0f).build());
        PendingIntent open=PendingIntent.getActivity(this,ID,new Intent(this,MainActivity.class)
            .addFlags(Intent.FLAG_ACTIVITY_SINGLE_TOP|Intent.FLAG_ACTIVITY_CLEAR_TOP),PendingIntent.FLAG_IMMUTABLE);
        session.setSessionActivity(open);
        Notification bar=new Notification.Builder(this,CHANNEL).setSmallIcon(R.drawable.ic_notif)
            .setContentTitle(title).setContentText(reciter).setContentIntent(open)
            .setOnlyAlertOnce(true).setOngoing(playing).setCategory(Notification.CATEGORY_TRANSPORT)
            .setVisibility(Notification.VISIBILITY_PUBLIC)
            .addAction(action(android.R.drawable.ic_media_previous,local("Previous","আগের"),"previous"))
            .addAction(action(playing?android.R.drawable.ic_media_pause:android.R.drawable.ic_media_play,
                playing?local("Pause","বিরতি"):local("Play","চালান"),"toggle"))
            .addAction(action(android.R.drawable.ic_media_next,local("Next","পরের"),"next"))
            .addAction(action(android.R.drawable.ic_menu_close_clear_cancel,local("Stop","বন্ধ করুন"),"stop"))
            .setStyle(new Notification.MediaStyle().setMediaSession(session.getSessionToken())
                .setShowActionsInCompactView(0,1,2)).build();
        startForeground(ID,bar);
        main.removeCallbacks(tick);
        tick.run();
    }
    private final Runnable tick=new Runnable(){
        public void run(){
            if(tracks==null)return;
            if(until>0&&System.currentTimeMillis()>=until){end(false);return;}
            sync(false);
            if(playing&&listener.get()!=null)main.postDelayed(this,750);
        }
    };
    void attach(){main.removeCallbacks(tick);tick.run();}
    private void sync(boolean error){
        MainActivity owner=listener.get();
        if(owner==null)return;
        try{
            JSONObject e=new JSONObject().put("error",error);
            if(tracks!=null)e.put("ref",ref).put("playing",playing).put("first",index==0)
                .put("last",index==tracks.length()-1).put("until",until)
                .put("progress",prepared?player.getCurrentPosition()*1000L/Math.max(1,player.getDuration()):0);
            owner.js("window.mediaEvent && mediaEvent("+e+")");
        }catch(JSONException ignored){}
    }
    private void release(){
        if(player!=null){player.release();player=null;}
        playing=prepared=resume=false;
    }
    private void end(boolean error){
        tracks=null;
        release();
        main.removeCallbacksAndMessages(null);
        if(hasFocus)manager.abandonAudioFocusRequest(focus);
        hasFocus=false;
        sync(error);
        stopForeground(STOP_FOREGROUND_REMOVE);
        stopSelf();
    }
    @Override public void onDestroy(){
        if(current==this)current=null;
        unregisterReceiver(unplug);
        main.removeCallbacksAndMessages(null);
        if(hasFocus)manager.abandonAudioFocusRequest(focus);
        release();
        session.release();
        super.onDestroy();
    }
}
