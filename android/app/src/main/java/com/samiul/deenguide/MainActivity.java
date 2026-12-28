package com.samiul.deenguide;

import android.app.*;
import android.content.*;
import android.hardware.*;
import android.net.Uri;
import android.os.*;
import android.speech.RecognizerIntent;
import android.view.*;
import android.webkit.*;
import java.io.*;
import java.net.*;
import java.util.*;

public class MainActivity extends Activity implements SensorEventListener {
  private static final String HOST = "appassets.androidplatform.net";
  private static final String ROOT = "https://" + HOST + "/assets/www/";
  private WebView web;
  private ValueCallback<Uri[]> images;
  private GeolocationPermissions.Callback location;
  private String origin;
  private boolean wantsCompass;
  private PermissionRequest pendingMic;
  private SensorManager sensors;
  private long last;

  private UpdateManager updates;

  void js(String s) {
    runOnUiThread(
        () -> {
          if (web != null) web.evaluateJavascript(s, null);
        });
  }

  private boolean granted(String p) {
    return checkSelfPermission(p) == 0;
  }

  private void mode(boolean dark) {
    int color = dark ? 0xff071c19 : 0xfffbf8f3;
    getWindow().setStatusBarColor(color);
    getWindow().setNavigationBarColor(color);
    getWindow()
        .getDecorView()
        .setSystemUiVisibility(
            dark
                ? 0
                : View.SYSTEM_UI_FLAG_LIGHT_STATUS_BAR | View.SYSTEM_UI_FLAG_LIGHT_NAVIGATION_BAR);
  }

  private void sensor(boolean enabled) {
    if (sensors == null || sensors.getDefaultSensor(Sensor.TYPE_ROTATION_VECTOR) == null) return;
    sensors.unregisterListener(this);
    if (enabled)
      sensors.registerListener(
          this,
          sensors.getDefaultSensor(Sensor.TYPE_ROTATION_VECTOR),
          SensorManager.SENSOR_DELAY_UI);
  }

  public void onAccuracyChanged(Sensor s, int accuracy) {}

  public void onSensorChanged(SensorEvent e) {
    if (SystemClock.elapsedRealtime() - last < 120) return;
    last = SystemClock.elapsedRealtime();
    float[] rot = new float[9], angles = new float[3];
    SensorManager.getRotationMatrixFromVector(rot, e.values);
    SensorManager.getOrientation(rot, angles);
    js("window.heading && heading(" + Math.toDegrees(angles[0]) + ")");
  }

  public class Bridge {
    @JavascriptInterface public void widgetData(String data) { GuideWidget.save(MainActivity.this,data); }
    @JavascriptInterface public boolean pinWidget(String kind) { return GuideWidget.pin(MainActivity.this,kind); }
    @JavascriptInterface public boolean audioCached(String key) {
      File f=RecitationService.cache(MainActivity.this,key);
      return f!=null&&f.isFile();
    }
    @JavascriptInterface public void audioRemove(String key) {
      File f=RecitationService.cache(MainActivity.this,key);
      if(f!=null)f.delete();
    }
    @JavascriptInterface public boolean audioChunk(String key,int offset,String data,boolean last) {
      return RecitationService.chunk(MainActivity.this,key,offset,data,last);
    }
    @JavascriptInterface public void audioStart(String queue) {
      if(queue==null||queue.length()>100000)return;
      runOnUiThread(()->{
        try{
          startForegroundService(new Intent(MainActivity.this,RecitationService.class).putExtra("playlist",queue));
        }catch(RuntimeException e){js("window.mediaEvent && mediaEvent({error:true})");}
      });
    }
    @JavascriptInterface public void audioCommand(String action,int value) {
      runOnUiThread(()->{
        if(RecitationService.current!=null&&action!=null)RecitationService.current.command(action,value);
      });
    }
    @JavascriptInterface public void audioSync() {
      runOnUiThread(()->{
        if(RecitationService.current!=null)RecitationService.current.attach();
        else js("window.mediaEvent && mediaEvent({})");
      });
    }

    @JavascriptInterface
    public void updateAction(String command) {
      runOnUiThread(() -> updates.command(command));
    }

    @JavascriptInterface
    public boolean originalPackage() {
      return "com.samiul.deenguide".equals(getPackageName());
    }

    @JavascriptInterface
    public void dark(boolean value) {
      runOnUiThread(() -> mode(value));
    }

    @JavascriptInterface
    public void compass(boolean value) {
      runOnUiThread(
          () -> {
            wantsCompass = value;
            sensor(value);
          });
    }

    @JavascriptInterface
    public boolean canNotify() {
      return (Build.VERSION.SDK_INT < 33 || granted("android.permission.POST_NOTIFICATIONS"))
          && getSystemService(NotificationManager.class).areNotificationsEnabled();
    }

    @JavascriptInterface
    public void requestNotify() {
      runOnUiThread(
          () -> {
            if (Build.VERSION.SDK_INT >= 33 && !granted("android.permission.POST_NOTIFICATIONS"))
              requestPermissions(new String[] {"android.permission.POST_NOTIFICATIONS"}, 10);
            else
              startActivity(
                  new Intent("android.settings.APP_NOTIFICATION_SETTINGS")
                      .putExtra("android.provider.extra.APP_PACKAGE", getPackageName()));
          });
    }

    @JavascriptInterface
    public void setPrayerSchedule(String name, String times) {
      if (name == null
          || !name.matches("Fajr|Dhuhr|Asr|Maghrib|Isha|quran|hifz|ayah|hadith")
          || times == null
          || times.length() > 8000) return;
      SharedPreferences.Editor edit = getSharedPreferences("reminders", 0).edit();
      if ("[]".equals(times)) edit.remove(name);
      else edit.putString(name, times);
      edit.apply();
      ReminderReceiver.schedule(MainActivity.this, name);
    }

    @JavascriptInterface
    public void unlock() {
      runOnUiThread(
          () -> {
            Intent prompt =
                getSystemService(KeyguardManager.class)
                    .createConfirmDeviceCredentialIntent(
                        GuideWidget.bn(MainActivity.this)?"ব্যক্তিগত ডায়েরি":"Private journal",
                        GuideWidget.bn(MainActivity.this)?"ফোনের লক খুলে প্রবেশ করুন":"Unlock with your device screen lock");
            if (prompt == null) js("toast('Set a phone screen lock first.')");
            else startActivityForResult(prompt, 22);
          });
    }

    @JavascriptInterface
    public void dictate(String language) {
      runOnUiThread(
          () -> {
            try {
              startActivityForResult(
                  new Intent(RecognizerIntent.ACTION_RECOGNIZE_SPEECH)
                      .putExtra(
                          RecognizerIntent.EXTRA_LANGUAGE_MODEL,
                          RecognizerIntent.LANGUAGE_MODEL_FREE_FORM)
                      .putExtra(
                          RecognizerIntent.EXTRA_LANGUAGE,
                          "bn".equals(language) ? "bn-BD" : "en-US")
                      .putExtra(RecognizerIntent.EXTRA_PREFER_OFFLINE, true),
                  23);
            } catch (Exception e) {
              js("toast('No speech recognition app available.')");
            }
          });
    }

    @JavascriptInterface
    public void share(String text) {
      if (text != null && text.length() < 16000)
        runOnUiThread(
            () ->
                startActivity(
                    Intent.createChooser(
                        new Intent(Intent.ACTION_SEND)
                            .setType("text/plain")
                            .putExtra(Intent.EXTRA_TEXT, text),
                        GuideWidget.bn(MainActivity.this)?"শেয়ার করুন":"Share passage")));
    }
  }

  @Override
  public void onRequestPermissionsResult(int n, String[] names, int[] ans) {
    boolean ok = ans.length > 0 && ans[0] == 0;
    if (n == 24 && pendingMic != null) {
      if (ok) pendingMic.grant(new String[] {PermissionRequest.RESOURCE_AUDIO_CAPTURE});
      else pendingMic.deny();
      pendingMic = null;
    }
    if (n == 11 && location != null) {
      location.invoke(origin, ok, false);
      location = null;
    }
    if (n == 42) updates.permissionResult();
    if (n == 10) js("permissionChanged(" + ok + ")");
  }

  @Override
  protected void onActivityResult(int n, int result, Intent data) {
    super.onActivityResult(n, result, data);
    if (n == 21 && images != null) {
      Uri uri = result == RESULT_OK && data != null ? data.getData() : null;
      String type =
          uri != null && "content".equals(uri.getScheme())
              ? getContentResolver().getType(uri)
              : null;
      images.onReceiveValue(type != null && type.startsWith("image/") ? new Uri[] {uri} : null);
      images = null;
    }
    if (n == 22 && result == RESULT_OK) js("go('journal')");
    if (n == 23 && result == RESULT_OK && data != null) {
      ArrayList<String> words = data.getStringArrayListExtra(RecognizerIntent.EXTRA_RESULTS);
      if (words != null && !words.isEmpty())
        js("dictated(" + org.json.JSONObject.quote(words.get(0)) + ")");
    }
  }

  static WebResourceResponse denied() {
    return new WebResourceResponse(
        "text/plain",
        "UTF-8",
        403,
        "Blocked",
        Collections.emptyMap(),
        new ByteArrayInputStream(new byte[0]));
  }

  private WebResourceResponse serve(WebResourceRequest req) {
    String url = req.getUrl().toString();
    if ((url.matches("https://generativelanguage\\.googleapis\\.com/v1beta/models/gemini-[0-9.]+-flash(-lite)?:generateContent")
           && ("POST".equals(req.getMethod()) || "OPTIONS".equals(req.getMethod())))
        || (url.equals("https://generativelanguage.googleapis.com/v1beta/models?pageSize=200")
           && ("GET".equals(req.getMethod()) || "OPTIONS".equals(req.getMethod())))) return null;
    if (url.equals("https://openrouter.ai/api/v1/chat/completions")
        && ("POST".equals(req.getMethod()) || "OPTIONS".equals(req.getMethod()))) return null;
    if (!"GET".equals(req.getMethod())) return denied();
    if (url.matches("https://everyayah\\.com/data/[a-zA-Z0-9_\\-]+/\\d{6}\\.mp3")) return null;
    if (!url.startsWith(ROOT)) return denied();
    String path = url.substring(ROOT.length());
    if (!path.matches("[a-zA-Z0-9_.\\-/]+") || path.contains("..")) return denied();
    try {
      if (path.matches("saveaudio/[a-zA-Z0-9_\\-]+/\\d{6}\\.mp3")) {
        HttpURLConnection c =
            (HttpURLConnection)
                new URL("https://everyayah.com/data/" + path.substring(10)).openConnection();
        c.setInstanceFollowRedirects(false);
        c.setConnectTimeout(10000);
        c.setReadTimeout(25000);
        if (c.getResponseCode() != 200 || c.getContentLength() > 16000000) {
          c.disconnect();
          return denied();
        }
        return new WebResourceResponse("audio/mpeg", null, c.getInputStream());
      }
      String ext = path.substring(path.lastIndexOf('.') + 1);
      String mime = MimeTypeMap.getSingleton().getMimeTypeFromExtension(ext);
      if (ext.equals("js")) mime = "application/javascript";
      if (ext.equals("woff2")) mime = "font/woff2";
      if (ext.equals("json")) mime = "application/json";
      return new WebResourceResponse(
          mime == null ? "application/octet-stream" : mime, null, getAssets().open("www/" + path));
    } catch (Exception e) {
      return denied();
    }
  }

  @Override
  protected void onCreate(Bundle state) {
    super.onCreate(state);
    sensors = getSystemService(SensorManager.class);
    updates = new UpdateManager(this);
    web = new WebView(this);
    setContentView(web);
    mode(false);
    WebSettings s = web.getSettings();
    s.setJavaScriptEnabled(true);
    s.setDomStorageEnabled(true);
    s.setMediaPlaybackRequiresUserGesture(false);
    s.setAllowFileAccess(false);
    s.setAllowContentAccess(false);
    s.setMixedContentMode(WebSettings.MIXED_CONTENT_NEVER_ALLOW);
    web.addJavascriptInterface(new Bridge(), "DeenGuideApp");
    web.setWebChromeClient(
        new WebChromeClient() {
          public void onPermissionRequest(PermissionRequest r) {
            if (!("https://" + HOST).equals(r.getOrigin().toString().replaceAll("/$", ""))
                || pendingMic != null
                || r.getResources().length != 1
                || !PermissionRequest.RESOURCE_AUDIO_CAPTURE.equals(r.getResources()[0])) {
              r.deny();
              return;
            }
            if (granted(android.Manifest.permission.RECORD_AUDIO))
              r.grant(new String[] {PermissionRequest.RESOURCE_AUDIO_CAPTURE});
            else {
              pendingMic = r;
              requestPermissions(new String[] {android.Manifest.permission.RECORD_AUDIO}, 24);
            }
          }

          public void onPermissionRequestCanceled(PermissionRequest r) {
            if (r == pendingMic) pendingMic = null;
          }

          public void onGeolocationPermissionsShowPrompt(
              String o, GeolocationPermissions.Callback cb) {
            if (!o.replaceAll("/$", "").equals("https://" + HOST) || location != null) {
              cb.invoke(o, false, false);
              return;
            }
            String p = android.Manifest.permission.ACCESS_COARSE_LOCATION;
            if (granted(p)) {
              cb.invoke(o, true, false);
              return;
            }
            origin = o;
            location = cb;
            requestPermissions(new String[] {p}, 11);
          }

          public boolean onShowFileChooser(
              WebView w, ValueCallback<Uri[]> cb, FileChooserParams options) {
            if (images != null) images.onReceiveValue(null);
            images = cb;
            try {
              startActivityForResult(
                  new Intent(Intent.ACTION_OPEN_DOCUMENT)
                      .addCategory(Intent.CATEGORY_OPENABLE)
                      .setType("image/*"),
                  21);
            } catch (Exception e) {
              images = null;
              cb.onReceiveValue(null);
            }
            return true;
          }
        });
    web.setWebViewClient(
        new WebViewClient() {
          public WebResourceResponse shouldInterceptRequest(
              WebView view, WebResourceRequest request) {
            return serve(request);
          }

          public boolean shouldOverrideUrlLoading(WebView view, WebResourceRequest request) {
            Uri u = request.getUrl();
            if (request.isForMainFrame()
                && request.hasGesture()
                && ("mailto:samiulhasan226@gmail.com".equals(u.toString()) || ("https".equals(u.getScheme())
                && Arrays.asList("tanzil.net", "quranenc.com", "sunnah.com").contains(u.getHost()))))
              try {
                startActivity(new Intent(Intent.ACTION_VIEW, u));
              } catch (Exception ignored) {
              }
            return true;
          }

          public void onPageFinished(WebView w, String url) {
            handle(getIntent());
          }
        });
    web.loadUrl(ROOT + "index.html");
  }

  void handle(Intent i) {
    if(i!=null&&i.hasExtra("widget")){
      String target="reading".equals(i.getStringExtra("widget"))?"reading":"prayer";
      i.removeExtra("widget");
      js("window.widgetTarget='"+target+"';if(window.ready)openWidget(window.widgetTarget)");
    }
    if (i != null && i.getBooleanExtra("openUpdates",false)) {
      i.removeExtra("openUpdates");
      updates.notificationTap();
    }
    if (i != null && i.getBooleanExtra("schedule", false)) {
      i.removeExtra("schedule");
      String dest = i.getStringExtra("daily");
      if (dest == null || !dest.matches("quran|hifz|ayah|hadith")) dest = "times";
      js("window.openSchedule='" + dest + "'; if(window.ready)openReminder(window.openSchedule)");
    }
  }

  @Override
  protected void onNewIntent(Intent i) {
    super.onNewIntent(i);
    handle(i);
  }

  @Override
  public void onBackPressed() {
    web.evaluateJavascript(
        "window.backDG ? backDG() : false",
        r -> {
          if (!"true".equals(r)) finish();
        });
  }

  @Override
  protected void onPause() {
    updates.onPause();
    if(RecitationService.listener.get()==this)RecitationService.listener.clear();
    super.onPause();
    sensor(false);
    js("window.lockJournal && lockJournal()");
  }

  @Override
  protected void onResume() {
    super.onResume();
    updates.onResume();
    RecitationService.listener=new java.lang.ref.WeakReference<>(this);
    if(RecitationService.current!=null)RecitationService.current.attach();
    else js("window.mediaEvent && mediaEvent({})");
    sensor(wantsCompass);
  }

  @Override
  protected void onDestroy() {
    if (images != null) images.onReceiveValue(null);
    updates.destroy();
    web.destroy();
    web = null;
    super.onDestroy();
  }
}
