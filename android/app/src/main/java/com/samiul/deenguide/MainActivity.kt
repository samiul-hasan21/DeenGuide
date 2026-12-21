package com.samiul.deenguide

import android.Manifest
import android.annotation.SuppressLint
import android.content.Intent
import android.content.pm.PackageManager
import android.os.Build
import android.os.Bundle
import android.webkit.JavascriptInterface
import android.webkit.WebChromeClient
import android.webkit.WebResourceRequest
import android.webkit.WebView
import android.webkit.WebViewClient
import androidx.activity.OnBackPressedCallback
import androidx.activity.result.contract.ActivityResultContracts
import androidx.appcompat.app.AppCompatActivity
import androidx.core.content.ContextCompat
import androidx.webkit.WebViewAssetLoader

class MainActivity : AppCompatActivity() {
    private lateinit var web: WebView
    private var pendingTab: String? = null
    private val askNotifications = registerForActivityResult(ActivityResultContracts.RequestPermission()) { }

    /** What the page can ask the phone to do (available to JavaScript as window.DeenGuideApp). */
    inner class Bridge {
        @JavascriptInterface
        fun setReminder(id: String, hour: Int, minute: Int, enabled: Boolean, title: String, text: String, tab: String) =
            Reminders.save(this@MainActivity, Reminder(id, hour, minute, enabled, title, text, tab))

        @JavascriptInterface
        fun canNotify(): Boolean = Build.VERSION.SDK_INT < 33 ||
            ContextCompat.checkSelfPermission(this@MainActivity, Manifest.permission.POST_NOTIFICATIONS) == PackageManager.PERMISSION_GRANTED

        @JavascriptInterface
        fun requestNotify() {
            if (Build.VERSION.SDK_INT >= 33) runOnUiThread { askNotifications.launch(Manifest.permission.POST_NOTIFICATIONS) }
        }
    }

    private fun openTab(tab: String?) {
        if (tab != null && tab.matches(Regex("[a-z]+"))) web.evaluateJavascript("window.show&&show('$tab')", null)
    }

    @SuppressLint("SetJavaScriptEnabled")
    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        pendingTab = intent.getStringExtra("tab")
        // Serves assets/www/* from https://appassets.androidplatform.net so fetch() of the bundled data works.
        val loader = WebViewAssetLoader.Builder()
            .addPathHandler("/assets/", WebViewAssetLoader.AssetsPathHandler(this))
            .build()

        web = WebView(this)
        setContentView(web)
        web.settings.apply {
            javaScriptEnabled = true
            domStorageEnabled = true                    // journal, bookmark and settings live here
            mediaPlaybackRequiresUserGesture = false    // lets the recitation continue verse after verse
            allowFileAccess = false
            allowContentAccess = false
        }
        web.addJavascriptInterface(Bridge(), "DeenGuideApp")
        web.webChromeClient = WebChromeClient()
        web.webViewClient = object : WebViewClient() {
            override fun shouldInterceptRequest(view: WebView, request: WebResourceRequest) =
                loader.shouldInterceptRequest(request.url)

            override fun shouldOverrideUrlLoading(view: WebView, request: WebResourceRequest): Boolean {
                if (request.url.host == WebViewAssetLoader.DEFAULT_DOMAIN) return false
                // external links (and the mailto: address) open in the browser or mail app, never inside the WebView
                try { startActivity(Intent(Intent.ACTION_VIEW, request.url)) } catch (_: Exception) {}
                return true
            }

            override fun onPageFinished(view: WebView, url: String) {
                openTab(pendingTab); pendingTab = null     // opened from a reminder notification
            }
        }

        // Back: from any tab return to Today first, then leave the app.
        onBackPressedDispatcher.addCallback(this, object : OnBackPressedCallback(true) {
            override fun handleOnBackPressed() {
                web.evaluateJavascript(
                    "(function(){var t=document.querySelector('nav button.on');" +
                        "if(t&&t.dataset.t!=='today'){show('today');return 1}return 0})()"
                ) { handled ->
                    if (handled != "1") {
                        isEnabled = false
                        onBackPressedDispatcher.onBackPressed()
                    }
                }
            }
        })

        web.loadUrl("https://appassets.androidplatform.net/assets/www/index.html")
    }

    override fun onNewIntent(intent: Intent) {
        super.onNewIntent(intent)
        openTab(intent.getStringExtra("tab"))
    }

    override fun onDestroy() {
        web.destroy()
        super.onDestroy()
    }
}
