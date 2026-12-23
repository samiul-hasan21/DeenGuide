package com.samiul.deenguide

import android.app.AlarmManager
import android.app.PendingIntent
import android.content.Context
import android.content.Intent
import org.json.JSONObject
import java.util.Calendar

data class Reminder(val id: String, val hour: Int, val minute: Int, val enabled: Boolean,
                    val title: String, val text: String, val tab: String, val dates: org.json.JSONArray? = null)

/** Daily reminders. The page (JavaScript) is the source of truth; a copy is kept here so they survive a reboot. */
object Reminders {
    private fun prefs(c: Context) = c.getSharedPreferences("reminders", Context.MODE_PRIVATE)
    private fun alarms(c: Context) = c.getSystemService(Context.ALARM_SERVICE) as AlarmManager

    fun save(c: Context, r: Reminder) {
        val json = JSONObject().put("h", r.hour).put("m", r.minute).put("on", r.enabled)
            .put("title", r.title).put("text", r.text).put("tab", r.tab).put("dates", r.dates)
        prefs(c).edit().putString(r.id, json.toString()).apply()
        if (r.enabled) schedule(c, r) else cancel(c, r.id)
    }

    fun load(c: Context, id: String): Reminder? {
        val s = prefs(c).getString(id, null) ?: return null
        val j = JSONObject(s)
        return Reminder(id, j.getInt("h"), j.getInt("m"), j.getBoolean("on"),
            j.getString("title"), j.getString("text"), j.getString("tab"), j.optJSONArray("dates"))
    }

    fun rescheduleAll(c: Context) {
        for (id in prefs(c).all.keys) load(c, id)?.let { if (it.enabled) schedule(c, it) }
    }

    private fun pending(c: Context, id: String) = PendingIntent.getBroadcast(
        c, id.hashCode(), Intent(c, ReminderReceiver::class.java).putExtra("id", id),
        PendingIntent.FLAG_IMMUTABLE or PendingIntent.FLAG_UPDATE_CURRENT)

    /** Next occurrence of hh:mm. Inexact on purpose (no special permission); it can be a few minutes late in Doze. */
    fun schedule(c: Context, r: Reminder) {
        // Each prayer has its own changing daily time. Only arm its next occurrence.
        r.dates?.let { dates ->
            val now = System.currentTimeMillis()
            for (i in 0 until dates.length()) {
                val at = dates.optLong(i)
                if (at > now) {
                    alarms(c).setAndAllowWhileIdle(AlarmManager.RTC_WAKEUP, at, pending(c, r.id))
                    return
                }
            }
            cancel(c, r.id)
            return
        }
        val now = Calendar.getInstance()
        val t = Calendar.getInstance().apply {
            set(Calendar.HOUR_OF_DAY, r.hour); set(Calendar.MINUTE, r.minute)
            set(Calendar.SECOND, 0); set(Calendar.MILLISECOND, 0)
            if (!after(now)) add(Calendar.DAY_OF_YEAR, 1)
        }
        alarms(c).setAndAllowWhileIdle(AlarmManager.RTC_WAKEUP, t.timeInMillis, pending(c, r.id))
    }

    fun cancel(c: Context, id: String) = alarms(c).cancel(pending(c, id))
}
