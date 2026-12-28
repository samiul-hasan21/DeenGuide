package com.samiul.deenguide;

import android.content.*;

public class BootReceiver extends BroadcastReceiver {
  public void onReceive(Context c, Intent i) {
    if (Intent.ACTION_BOOT_COMPLETED.equals(i.getAction())
        || Intent.ACTION_MY_PACKAGE_REPLACED.equals(i.getAction())) {
      UpdateJob.schedule(c);
      GuideWidget.refresh(c);
      for (String key : c.getSharedPreferences("reminders", 0).getAll().keySet())
        ReminderReceiver.schedule(c, key);
    }
  }
}
