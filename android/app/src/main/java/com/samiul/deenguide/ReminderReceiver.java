package com.samiul.deenguide;

import android.app.*;
import android.content.*;
import android.os.Build;
import org.json.JSONArray;

public class ReminderReceiver extends BroadcastReceiver {
  static void schedule(Context c, String key) {
    AlarmManager alarms = c.getSystemService(AlarmManager.class);
    PendingIntent p =
        PendingIntent.getBroadcast(
            c,
            key.hashCode(),
            new Intent(c, ReminderReceiver.class).putExtra("key", key),
            PendingIntent.FLAG_IMMUTABLE | PendingIntent.FLAG_UPDATE_CURRENT);
    alarms.cancel(p);
    try {
      JSONArray times = new JSONArray(c.getSharedPreferences("reminders", 0).getString(key, "[]"));
      for (int n = 0; n < times.length(); n++)
        if (times.optLong(n) > System.currentTimeMillis()) {
          alarms.setAndAllowWhileIdle(AlarmManager.RTC_WAKEUP, times.optLong(n), p);
          return;
        }
    } catch (Exception ignored) {
    }
  }

  public void onReceive(Context c, Intent i) {
    String key = i.getStringExtra("key");
    if (key == null || !c.getSharedPreferences("reminders", 0).contains(key)) return;
    NotificationManager manager = c.getSystemService(NotificationManager.class);
    boolean daily = key.matches("quran|hifz|ayah|hadith");
    String channel = daily ? "daily" : "prayers";
    String title = key;
    String body = "It’s time for " + key + " prayer.";
    switch(key) {
      case "quran": title = "Quran reading"; body = "Continue from your last verse."; break;
      case "hifz": title = "Memorization"; body = "Review your recitation."; break;
      case "ayah": title = "Daily verse"; body = "Read today’s verse and reflect."; break;
      case "hadith": title = "Daily hadith"; body = "Read today’s hadith."; break;
    }
    boolean bn=GuideWidget.bn(c);
    if(bn){
      switch(key){
        case "quran": title="কুরআন পাঠ"; body="শেষ আয়াত থেকে পড়া চালিয়ে যান।"; break;
        case "hifz": title="মুখস্থ অনুশীলন"; body="তিলাওয়াত ঝালিয়ে নিন।"; break;
        case "ayah": title="আজকের আয়াত"; body="আজকের আয়াত পড়ুন ও ভাবুন।"; break;
        case "hadith": title="আজকের হাদিস"; body="আজকের হাদিস পড়ুন।"; break;
        case "Fajr": title="ফজর"; break;
        case "Dhuhr": title="যোহর"; break;
        case "Asr": title="আসর"; break;
        case "Maghrib": title="মাগরিব"; break;
        case "Isha": title="এশা"; break;
      }
      if(!daily)body=title+" নামাজের সময় হয়েছে।";
    }
    manager.createNotificationChannel(
        new NotificationChannel(
            channel, bn ? (daily ? "দৈনিক স্মরণবার্তা" : "নামাজের স্মরণবার্তা") : (daily ? "Daily reminders" : "Prayer reminders"), NotificationManager.IMPORTANCE_DEFAULT));
    PendingIntent open =
        PendingIntent.getActivity(
            c,
            key.hashCode(),
            new Intent(c, MainActivity.class)
                .putExtra("schedule", true).putExtra("daily", key)
                .addFlags(Intent.FLAG_ACTIVITY_SINGLE_TOP | Intent.FLAG_ACTIVITY_CLEAR_TOP),
            PendingIntent.FLAG_IMMUTABLE | PendingIntent.FLAG_UPDATE_CURRENT);
    if (Build.VERSION.SDK_INT < 33
        || c.checkSelfPermission(android.Manifest.permission.POST_NOTIFICATIONS) == 0)
      manager.notify(
          key.hashCode(),
          new Notification.Builder(c, channel)
              .setSmallIcon(R.drawable.ic_notif)
              .setContentTitle((bn?"দ্বীনগাইড · ":"DeenGuide · ") + title)
              .setContentText(body)
              .setAutoCancel(true)
              .setContentIntent(open)
              .build());
    schedule(c, key);
  }
}
