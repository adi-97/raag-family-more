package app.raag

import android.Manifest
import android.annotation.SuppressLint
import android.app.Activity
import android.content.Intent
import android.content.pm.PackageManager
import android.graphics.Bitmap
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
import com.google.mlkit.vision.barcode.common.Barcode
import com.google.mlkit.vision.codescanner.GmsBarcodeScannerOptions
import com.google.mlkit.vision.codescanner.GmsBarcodeScanning
import org.json.JSONObject
import java.util.Locale
import java.util.concurrent.Executors

class MainActivity : Activity() {
    private var web: WebView? = null
    private var tts: TextToSpeech? = null
    private var ttsReady = false
    private var listening = false
    private val worker = Executors.newSingleThreadExecutor()
    @Volatile private var trusted = false
    private var pageMic = false

    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        tts = TextToSpeech(this) { status ->
            ttsReady = status == TextToSpeech.SUCCESS
            if (ttsReady) tts?.setOnUtteranceProgressListener(object : UtteranceProgressListener() {
                override fun onStart(utteranceId: String?) = Unit
                override fun onDone(utteranceId: String?) = runOnUiThread { awake(false) }
                override fun onStop(utteranceId: String?, interrupted: Boolean) = runOnUiThread { awake(false) }
                @Deprecated("Deprecated in Java")
                override fun onError(utteranceId: String?) = runOnUiThread { awake(false) }
            })
        }
        show()
        if (intent?.action == ACTION_WAKE) web?.postDelayed({ answerWake() }, WAKE_DELAY_MS)
    }

    override fun onNewIntent(intent: Intent) {
        super.onNewIntent(intent)
        setIntent(intent)
        if (intent.action == ACTION_WAKE) answerWake()
    }

    override fun onDestroy() {
        freePageMic()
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
        column.addView(label("Scan the QR code on Amma's card in the Family Hub (Users & access).", 18f, false).apply { setPadding(0, 48, 0, 12) })
        column.addView(button("Scan QR code") { scan() })
        column.addView(label("Or paste her link:", 16f, false).apply { setPadding(0, 36, 0, 12) })
        val field = EditText(this).apply {
            hint = "http://192.168.1.10:8765/link/…"
            textSize = 18f
            setSingleLine()
            setText(saved?.page ?: "")
        }
        column.addView(field)
        column.addView(button("Save and continue") { useLink(field.text.toString()) })
        column.addView(label("For \"Hey Raag\" to open Raag by itself, allow it to display over other apps.", 16f, false).apply { setPadding(0, 48, 0, 12) })
        column.addView(button(if (Settings.canDrawOverlays(this)) "Allowed ✓" else "Allow Raag to open by itself") {
            startActivity(Intent(Settings.ACTION_MANAGE_OVERLAY_PERMISSION, Uri.parse("package:$packageName")))
        })
        setContentView(ScrollView(this).apply { addView(column) })
    }

    private fun useLink(text: String) {
        val link = Prefs.parse(text)
        if (link == null) {
            Toast.makeText(this, "That doesn't look like Amma's link", Toast.LENGTH_LONG).show()
            return
        }
        Prefs.saveLink(this, link)
        val need = missing()
        if (need.isEmpty()) show() else requestPermissions(need.toTypedArray(), PERMISSIONS)
    }

    private fun scan() {
        val options = GmsBarcodeScannerOptions.Builder().setBarcodeFormats(Barcode.FORMAT_QR_CODE).build()
        GmsBarcodeScanning.getClient(this, options).startScan()
            .addOnSuccessListener { code -> useLink(code.rawValue ?: "") }
            .addOnFailureListener { Toast.makeText(this, "Couldn't scan. Paste the link instead.", Toast.LENGTH_LONG).show() }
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

                override fun onPageStarted(view: WebView, url: String, favicon: Bitmap?) {
                    trusted = sameOrigin(Uri.parse(url), Uri.parse(link.base))
                    freePageMic()
                }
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
        if (sameOrigin(url, Uri.parse(link.base))) return false
        runCatching { startActivity(Intent(Intent.ACTION_VIEW, url)) }
        return true
    }

    private fun sameOrigin(url: Uri, home: Uri): Boolean =
        url.scheme == home.scheme && url.host == home.host && url.port == home.port

    private fun awake(on: Boolean) {
        if (on) window.addFlags(WindowManager.LayoutParams.FLAG_KEEP_SCREEN_ON)
        else if (!listening) window.clearFlags(WindowManager.LayoutParams.FLAG_KEEP_SCREEN_ON)
    }

    private fun answerWake() {
        val page = web
        if (page == null || listening) {
            WakeService.send(this, WakeService.ACTION_RESUME)
            return
        }
        page.evaluateJavascript("!!window.raagWake && (window.raagWake(), true)") { ran ->
            if (ran != "true") WakeService.send(this, WakeService.ACTION_RESUME)
        }
    }

    private fun listen(language: String) {
        val link = Prefs.link(this) ?: return
        if (listening) return
        listening = true
        awake(true)
        WakeService.releaseMic(this)
        script("document.querySelector('#mic')?.classList.add('on')")
        worker.execute {
            val audio = CommandRecorder.record()
            val text = audio?.let { RaagApi.hear(link, language, it) }
            runOnUiThread {
                listening = false
                awake(false)
                script("document.querySelector('#mic')?.classList.remove('on')")
                WakeService.send(this, WakeService.ACTION_RESUME)
                if (text != null) script("window.raagHeard && window.raagHeard(${JSONObject.quote(text)})")
                else script("window.raagNotHeard && window.raagNotHeard()")
            }
        }
    }

    private fun say(text: String, language: String) {
        val engine = tts
        if (engine == null || !ttsReady) return
        engine.language = Locale.forLanguageTag(language)
        awake(true)
        engine.speak(text, TextToSpeech.QUEUE_FLUSH, null, "raag-${System.nanoTime()}")
    }

    private fun pageRecording(on: Boolean) {
        if (on == pageMic) return
        pageMic = on
        awake(on)
        if (on) WakeService.releaseMic(this, WakeService.PAGE_RECORDING_HOLD_MS) else if (!listening) WakeService.send(this, WakeService.ACTION_RESUME)
    }

    private fun freePageMic() {
        if (pageMic) pageRecording(false)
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
            if (!trusted) return
            runOnUiThread { say(text, language) }
        }

        @JavascriptInterface
        fun stopSpeaking() {
            if (!trusted) return
            runOnUiThread { tts?.stop() }
        }

        @JavascriptInterface
        fun listen(language: String) {
            if (!trusted) return
            runOnUiThread {
                Prefs.saveLanguage(this@MainActivity, language)
                listen(language)
            }
        }

        @JavascriptInterface
        fun micBusy(on: Boolean) {
            if (!trusted) return
            runOnUiThread { pageRecording(on) }
        }

        @JavascriptInterface
        fun setLanguage(language: String) {
            if (!trusted) return
            Prefs.saveLanguage(this@MainActivity, language)
        }

        @JavascriptInterface
        fun changeLink() {
            if (!trusted) return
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
    }
}
