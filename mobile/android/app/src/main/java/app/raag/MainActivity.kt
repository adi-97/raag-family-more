package app.raag

import android.Manifest
import android.annotation.SuppressLint
import android.app.Activity
import android.content.Intent
import android.content.pm.PackageManager
import android.graphics.Color
import android.graphics.Typeface
import android.net.Uri
import android.os.Build
import android.os.Bundle
import android.provider.Settings
import android.speech.tts.TextToSpeech
import android.speech.tts.UtteranceProgressListener
import android.view.Gravity
import android.view.View
import android.view.ViewGroup
import android.view.WindowManager
import android.webkit.JavascriptInterface
import android.webkit.PermissionRequest
import android.webkit.WebChromeClient
import android.webkit.WebResourceRequest
import android.webkit.WebView
import android.webkit.WebViewClient
import android.widget.Button
import android.widget.EditText
import android.widget.LinearLayout
import android.widget.ScrollView
import android.widget.TextView
import android.widget.Toast
import org.json.JSONObject
import java.util.Locale
import java.util.concurrent.Executors

class MainActivity : Activity() {
    private var web: WebView? = null
    private var tts: TextToSpeech? = null
    private var ttsReady = false
    private var listening = false
    private val worker = Executors.newSingleThreadExecutor()

    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        window.addFlags(WindowManager.LayoutParams.FLAG_KEEP_SCREEN_ON)
        tts = TextToSpeech(this) { status -> ttsReady = status == TextToSpeech.SUCCESS }
        show()
        if (intent?.action == ACTION_WAKE) web?.postDelayed({ answerWake() }, WAKE_DELAY_MS)
    }

    override fun onNewIntent(intent: Intent) {
        super.onNewIntent(intent)
        setIntent(intent)
        if (intent.action == ACTION_WAKE) answerWake()
    }

    override fun onDestroy() {
        tts?.shutdown()
        worker.shutdownNow()
        web?.destroy()
        super.onDestroy()
    }

    override fun onRequestPermissionsResult(requestCode: Int, permissions: Array<out String>, grantResults: IntArray) {
        super.onRequestPermissionsResult(requestCode, permissions, grantResults)
        show()
    }

    @Deprecated("Deprecated in Java")
    override fun onBackPressed() {
        val page = web
        if (page != null && page.canGoBack()) page.goBack() else super.onBackPressed()
    }

    private fun show() {
        val link = Prefs.link(this)
        if (link == null || missing().isNotEmpty()) setup(link) else open(link)
    }

    private fun missing(): List<String> {
        val needed = mutableListOf(Manifest.permission.RECORD_AUDIO)
        if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.TIRAMISU) needed += Manifest.permission.POST_NOTIFICATIONS
        return needed.filter { checkSelfPermission(it) != PackageManager.PERMISSION_GRANTED }
    }

    private fun setup(saved: Link?) {
        web = null
        val column = LinearLayout(this).apply {
            orientation = LinearLayout.VERTICAL
            setPadding(48, 72, 48, 48)
        }
        column.addView(label("Raag", 34f, true))
        column.addView(label("Where care sounds like family.", 18f, false))
        column.addView(label("Paste Amma's link from the Family Hub (Family → Amma's screen).", 18f, false).apply { setPadding(0, 48, 0, 12) })
        val field = EditText(this).apply {
            hint = "http://192.168.1.10:8765/link/…"
            textSize = 18f
            setSingleLine()
            setText(saved?.page ?: "")
        }
        column.addView(field)
        column.addView(button("Save and continue") {
            val link = Prefs.parse(field.text.toString())
            if (link == null) {
                Toast.makeText(this, "That doesn't look like Amma's link", Toast.LENGTH_LONG).show()
            } else {
                Prefs.saveLink(this, link)
                val need = missing()
                if (need.isEmpty()) show() else requestPermissions(need.toTypedArray(), PERMISSIONS)
            }
        })
        column.addView(label("For \"Hey Raag\" to open Raag by itself, allow it to display over other apps.", 16f, false).apply { setPadding(0, 48, 0, 12) })
        column.addView(button(if (Settings.canDrawOverlays(this)) "Allowed ✓" else "Allow Raag to open by itself") {
            startActivity(Intent(Settings.ACTION_MANAGE_OVERLAY_PERMISSION, Uri.parse("package:$packageName")))
        })
        setContentView(ScrollView(this).apply { addView(column) })
    }

    @SuppressLint("SetJavaScriptEnabled")
    private fun open(link: Link) {
        WakeService.start(this)
        if (web != null) return
        val page = WebView(this).apply {
            settings.javaScriptEnabled = true
            settings.domStorageEnabled = true
            settings.mediaPlaybackRequiresUserGesture = false
            settings.textZoom = 100
            addJavascriptInterface(Bridge(), "RaagNative")
            webViewClient = object : WebViewClient() {
                override fun shouldOverrideUrlLoading(view: WebView, request: WebResourceRequest): Boolean = route(request.url, link)
            }
            webChromeClient = object : WebChromeClient() {
                override fun onPermissionRequest(request: PermissionRequest) {
                    val audio = PermissionRequest.RESOURCE_AUDIO_CAPTURE
                    if (audio in request.resources && checkSelfPermission(Manifest.permission.RECORD_AUDIO) == PackageManager.PERMISSION_GRANTED) {
                        request.grant(arrayOf(audio))
                    } else {
                        request.deny()
                    }
                }
            }
            layoutParams = ViewGroup.LayoutParams(ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.MATCH_PARENT)
            loadUrl(link.page)
        }
        web = page
        setContentView(page)
    }

    private fun route(url: Uri, link: Link): Boolean {
        if (url.scheme == "tel") {
            startActivity(Intent(Intent.ACTION_DIAL, url))
            return true
        }
        val home = Uri.parse(link.base)
        if (url.host == home.host && url.port == home.port) return false
        runCatching { startActivity(Intent(Intent.ACTION_VIEW, url)) }
        return true
    }

    private fun answerWake() {
        if (web == null || listening) return
        val language = Prefs.language(this)
        say(PROMPTS[language] ?: PROMPTS.getValue("en-IN"), language) { listen(language) }
    }

    private fun listen(language: String) {
        val link = Prefs.link(this) ?: return
        if (listening) return
        listening = true
        WakeService.send(this, WakeService.ACTION_PAUSE)
        script("document.querySelector('#mic')?.classList.add('on')")
        worker.execute {
            val audio = CommandRecorder.record()
            val text = audio?.let { RaagApi.hear(link, language, it) }
            runOnUiThread {
                listening = false
                script("document.querySelector('#mic')?.classList.remove('on')")
                WakeService.send(this, WakeService.ACTION_RESUME)
                if (text != null) script("window.raagHeard && window.raagHeard(${JSONObject.quote(text)})")
                else say(NOT_HEARD[language] ?: NOT_HEARD.getValue("en-IN"), language) {}
            }
        }
    }

    private fun say(text: String, language: String, then: () -> Unit) {
        val engine = tts
        if (engine == null || !ttsReady) {
            then()
            return
        }
        engine.language = Locale.forLanguageTag(language)
        val id = "raag-${System.nanoTime()}"
        engine.setOnUtteranceProgressListener(object : UtteranceProgressListener() {
            override fun onStart(utteranceId: String?) {}
            override fun onDone(utteranceId: String?) {
                if (utteranceId == id) runOnUiThread(then)
            }
            @Deprecated("Deprecated in Java")
            override fun onError(utteranceId: String?) {
                if (utteranceId == id) runOnUiThread(then)
            }
        })
        engine.speak(text, TextToSpeech.QUEUE_FLUSH, null, id)
    }

    private fun script(code: String) {
        web?.evaluateJavascript(code, null)
    }

    private fun label(text: String, size: Float, bold: Boolean) = TextView(this).apply {
        this.text = text
        textSize = size
        setTextColor(Color.parseColor("#1B3366"))
        if (bold) typeface = Typeface.DEFAULT_BOLD
    }

    private fun button(text: String, onClick: () -> Unit) = Button(this).apply {
        this.text = text
        textSize = 18f
        isAllCaps = false
        gravity = Gravity.CENTER
        minHeight = 140
        setOnClickListener { onClick() }
        layoutParams = LinearLayout.LayoutParams(ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.WRAP_CONTENT).apply { topMargin = 16 }
        visibility = View.VISIBLE
    }

    inner class Bridge {
        @JavascriptInterface
        fun speak(text: String, language: String) {
            runOnUiThread { say(text, language) {} }
        }

        @JavascriptInterface
        fun stopSpeaking() {
            runOnUiThread { tts?.stop() }
        }

        @JavascriptInterface
        fun listen(language: String) {
            runOnUiThread {
                Prefs.saveLanguage(this@MainActivity, language)
                listen(language)
            }
        }

        @JavascriptInterface
        fun setLanguage(language: String) {
            Prefs.saveLanguage(this@MainActivity, language)
        }

        @JavascriptInterface
        fun changeLink() {
            runOnUiThread {
                Prefs.clearLink(this@MainActivity)
                setup(null)
            }
        }
    }

    companion object {
        const val ACTION_WAKE = "app.raag.WAKE"
        private const val PERMISSIONS = 7
        private const val WAKE_DELAY_MS = 1_500L
        private val PROMPTS = mapOf("ta-IN" to "சொல்லுங்கள்", "en-IN" to "Yes, tell me", "hi-IN" to "जी, बोलिए", "ml-IN" to "പറയൂ")
        private val NOT_HEARD = mapOf("ta-IN" to "கேட்கவில்லை, மீண்டும் சொல்லுங்கள்", "en-IN" to "I didn't hear that. Please say it again", "hi-IN" to "सुनाई नहीं दिया, फिर से कहिए", "ml-IN" to "കേട്ടില്ല, ഒന്നുകൂടി പറയൂ")
    }
}
