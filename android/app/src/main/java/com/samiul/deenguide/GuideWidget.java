package com.samiul.deenguide;

import android.app.*;
import android.appwidget.*;
import android.content.*;
import android.widget.RemoteViews;
import org.json.*;
import java.util.*;
import java.text.SimpleDateFormat;

/** The launcher never needs to run the reader or access its WebView storage. */
public class GuideWidget extends AppWidgetProvider {
    public static final class Reading extends GuideWidget {}
    private static final String STORE="widget_data";
    private static final String TICK="com.samiul.deenguide.NEXT_PRAYER";
    static boolean bn(Context c){return c.getSharedPreferences(STORE,0).getBoolean("bn",false);}
    static void save(Context c,String raw){
        if(raw==null||raw.length()>50000)return;
        try{
            JSONObject data=new JSONObject(raw);
            if(data.getJSONArray("times").length()!=1850)return;
            c.getSharedPreferences(STORE,0).edit().putString("data",raw)
                .putBoolean("bn",data.getBoolean("bn")).apply();
            refresh(c);
        }catch(JSONException ignored){}
    }
    static boolean pin(Context c,String kind){
        try{
            AppWidgetManager manager=AppWidgetManager.getInstance(c);
            Class<?> type="reading".equals(kind)?Reading.class:GuideWidget.class;
            return manager.isRequestPinAppWidgetSupported() &&
                manager.requestPinAppWidget(new ComponentName(c,type),null,null);
        }catch(RuntimeException e){return false;}
    }
    @Override public void onReceive(Context c,Intent intent){
        if(TICK.equals(intent.getAction())||Intent.ACTION_TIME_CHANGED.equals(intent.getAction())
            ||Intent.ACTION_TIMEZONE_CHANGED.equals(intent.getAction()))refresh(c);
        else super.onReceive(c,intent);
    }
    @Override public void onUpdate(Context c,AppWidgetManager m,int[] ids){refresh(c);}
    @Override public void onDisabled(Context c){refresh(c);}
    static void refresh(Context c){
        AppWidgetManager m=AppWidgetManager.getInstance(c);
        int[] clocks=m.getAppWidgetIds(new ComponentName(c,GuideWidget.class));
        int[] books=m.getAppWidgetIds(new ComponentName(c,Reading.class));
        AlarmManager alarms=c.getSystemService(AlarmManager.class);
        PendingIntent alarm=PendingIntent.getBroadcast(c,425,new Intent(c,GuideWidget.class)
            .setAction(TICK),PendingIntent.FLAG_IMMUTABLE);
        alarms.cancel(alarm);
        if(clocks.length+books.length==0)return;
        boolean bangla=bn(c);
        JSONObject data;
        try{data=new JSONObject(c.getSharedPreferences(STORE,0).getString("data","{}"));}
        catch(JSONException e){data=new JSONObject();}
        String open=bangla?"একবার অ্যাপটি খুলুন":"Open DeenGuide to refresh";
        if(clocks.length>0){
            JSONArray stamps=data.optJSONArray("times");
            long now=System.currentTimeMillis();
            String value=open,sub="";
            if(stamps!=null)for(int i=0;i<stamps.length();i++){
                long next=stamps.optLong(i,0);
                if(next<=now)continue;
                String[] names=bangla?new String[]{"ফজর","যোহর","আসর","মাগরিব","এশা"}:
                    new String[]{"Fajr","Dhuhr","Asr","Maghrib","Isha"};
                SimpleDateFormat fmt=new SimpleDateFormat(bangla?"HH:mm":"h:mm a",bangla?new Locale("bn","BD"):Locale.US);
                fmt.setTimeZone(TimeZone.getTimeZone(data.optString("zone","Asia/Dhaka")));
                value=names[i%5]+" · "+fmt.format(new Date(next));
                sub=data.optString("place");
                alarms.setAndAllowWhileIdle(AlarmManager.RTC_WAKEUP,next,alarm);
                break;
            }
            draw(c,m,clocks,false,bangla?"পরবর্তী নামাজ":"Next prayer",value,sub);
        }
        if(books.length>0)draw(c,m,books,true,bangla?"পড়া চালিয়ে যান":"Continue reading",
            data.optString("surah",open),data.optString("ref",""));
    }
    private static void draw(Context c,AppWidgetManager m,int[] ids,boolean book,String heading,String value,String sub){
        RemoteViews v=new RemoteViews(c.getPackageName(),R.layout.guide_widget);
        v.setTextViewText(R.id.widget_label,heading);
        v.setTextViewText(R.id.widget_value,value);
        v.setTextViewText(R.id.widget_detail,sub);
        Intent intent=new Intent(c,MainActivity.class).putExtra("widget",book?"reading":"prayer")
            .addFlags(Intent.FLAG_ACTIVITY_CLEAR_TOP|Intent.FLAG_ACTIVITY_SINGLE_TOP);
        v.setOnClickPendingIntent(R.id.widget_body,PendingIntent.getActivity(c,book?471:472,intent,
            PendingIntent.FLAG_IMMUTABLE|PendingIntent.FLAG_UPDATE_CURRENT));
        m.updateAppWidget(ids,v);
    }
}
