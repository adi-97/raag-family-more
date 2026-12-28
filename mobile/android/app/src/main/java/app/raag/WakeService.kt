package app.raag

import android.app.Notification
import android.app.NotificationChannel
import android.app.NotificationManager
import android.app.PendingIntent
import android.app.Service
import android.content.Context
import android.content.Intent
import android.content.pm.ServiceInfo
import android.os.Build
import android.os.Handler
import android.os.IBinder
import android.os.Looper
import android.os.SystemClock
import android.provider.Settings
import org.json.JSONObject
import org.vosk.Model
import org.vosk.Recognizer
import org.vosk.android.RecognitionListener
import org.vosk.android.SpeechService
import org.vosk.android.StorageService

class WakeService : Service(), RecognitionListener {
    private var model: Model? = null
    private var speech: SpeechService? = null
    private var paused = false
    private var lastWake = 0L
    private val handler = Handler(Looper.getMainLooper())
    private val safetyResume = Runnable { resume() }

    override fun onBind(intent: Intent?): IBinder? = null

    override fun onCreate() {
        super.onCreate()
        channels()
        val notification = listening()
        try {
            if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.Q) {
                startForeground(LISTENING_ID, notification, ServiceInfo.FOREGROUND_SERVICE_TYPE_MICROPHONE)
            } else {
                startForeground(LISTENING_ID, notification)
            }
        } catch (_: IllegalStateException) {
            stopSelf()
            return
        } catch (_: SecurityException) {
            stopSelf()
            return
        }
        instance = this
        StorageService.unpack(this, MODEL_ASSET, "model", { loaded ->
            model = loaded
            if (!paused) listen()
        }, { stopSelf() })
    }

    override fun onStartCommand(intent: Intent?, flags: Int, startId: Int): Int {
        when (intent?.action) {
            ACTION_PAUSE -> pause(intent.getLongExtra(EXTRA_HOLD_MS, SAFETY_RESUME_MS))
            ACTION_RESUME -> resume()
        }
        return START_NOT_STICKY
    }

    override fun onDestroy() {
        if (instance === this) instance = null
        handler.removeCallbacks(safetyResume)
        speech?.shutdown()
        speech = null
        model?.close()
        super.onDestroy()
    }

    private fun listen() {
        val loaded = model ?: return
        if (speech != null) return
        speech = try {
            SpeechService(Recognizer(loaded, CommandRecorder.RATE.toFloat(), GRAMMAR), CommandRecorder.RATE.toFloat()).also { it.startListening(this) }
        } catch (_: Exception) {
            null
        }
    }

    private fun pause(holdMs: Long = SAFETY_RESUME_MS) {
        paused = true
        speech?.shutdown()
        speech = null
        handler.removeCallbacks(safetyResume)
        handler.postDelayed(safetyResume, holdMs)
    }

    private fun resume() {
        handler.removeCallbacks(safetyResume)
        paused = false
        listen()
    }

    private fun heard(json: String, key: String) {
        val text = runCatching { JSONObject(json).optString(key) }.getOrDefault("")
        if (!isWake(text)) return
        val now = SystemClock.elapsedRealtime()
        if (now - lastWake < DEBOUNCE_MS) return
        lastWake = now
        pause()
        wake()
    }

    private fun wake() {
        val open = Intent(this, MainActivity::class.java).setAction(MainActivity.ACTION_WAKE).addFlags(Intent.FLAG_ACTIVITY_NEW_TASK or Intent.FLAG_ACTIVITY_SINGLE_TOP)
        if (Settings.canDrawOverlays(this)) {
            startActivity(open)
            return
        }
        val tap = PendingIntent.getActivity(this, 1, open, PendingIntent.FLAG_IMMUTABLE or PendingIntent.FLAG_UPDATE_CURRENT)
        val alert = Notification.Builder(this, ALERT_CHANNEL)
            .setSmallIcon(R.drawable.ic_raag)
            .setContentTitle("Raag")
            .setContentText(getString(R.string.tap_to_talk))
            .setContentIntent(tap)
            .setAutoCancel(true)
            .setCategory(Notification.CATEGORY_CALL)
            .build()
        getSystemService(NotificationManager::class.java).notify(ALERT_ID, alert)
        resume()
    }

    private fun channels() {
        val manager = getSystemService(NotificationManager::class.java)
        manager.createNotificationChannel(NotificationChannel(LISTENING_CHANNEL, getString(R.string.listening_channel), NotificationManager.IMPORTANCE_LOW))
        manager.createNotificationChannel(NotificationChannel(ALERT_CHANNEL, getString(R.string.heard_channel), NotificationManager.IMPORTANCE_HIGH))
    }

    private fun listening(): Notification {
        val open = PendingIntent.getActivity(this, 0, Intent(this, MainActivity::class.java), PendingIntent.FLAG_IMMUTABLE)
        return Notification.Builder(this, LISTENING_CHANNEL)
            .setSmallIcon(R.drawable.ic_raag)
            .setContentTitle("Raag")
            .setContentText(getString(R.string.say_hey))
            .setContentIntent(open)
            .setOngoing(true)
            .build()
    }

    override fun onPartialResult(hypothesis: String) = heard(hypothesis, "partial")

    override fun onResult(hypothesis: String) = heard(hypothesis, "text")

    override fun onFinalResult(hypothesis: String) = heard(hypothesis, "text")

    override fun onError(exception: Exception) {
        speech?.shutdown()
        speech = null
        if (!paused) listen()
    }

    override fun onTimeout() {
        speech = null
        if (!paused) listen()
    }

    companion object {
        const val ACTION_PAUSE = "app.raag.PAUSE"
        const val ACTION_RESUME = "app.raag.RESUME"
        const val EXTRA_HOLD_MS = "hold_ms"
        const val PAGE_RECORDING_HOLD_MS = 200_000L
        private const val MODEL_ASSET = "model-en-in"
        private const val LISTENING_CHANNEL = "listening"
        private const val ALERT_CHANNEL = "alert"
        private const val LISTENING_ID = 1
        private const val ALERT_ID = 2
        private const val DEBOUNCE_MS = 3_000L
        private const val SAFETY_RESUME_MS = 30_000L
        @Volatile private var instance: WakeService? = null
        private val WAKE_CALLS = setOf("hey", "a", "ay", "hi", "o")
        private val WAKE_NAMES = setOf("rag", "raga", "rog", "ragu")
        private val GRAMMAR = (WAKE_CALLS.flatMap { call -> WAKE_NAMES.map { "\"$call $it\"" } } +
            listOf("\"hey rock\"", "\"hey rug\"", "\"hey rob\"", "\"hey\"", "\"okay\"", "\"hello\"", "\"[unk]\""))
            .joinToString(", ", "[", "]")

        fun isWake(text: String): Boolean {
            val words = text.lowercase().split(" ").filter { it.isNotBlank() }
            return words.zipWithNext().any { (call, name) -> call in WAKE_CALLS && name in WAKE_NAMES }
        }

        fun start(context: Context) {
            context.startForegroundService(Intent(context, WakeService::class.java))
        }

        fun releaseMic(context: Context, holdMs: Long = SAFETY_RESUME_MS) {
            val running = instance
            if (running != null) running.pause(holdMs)
            else context.startService(Intent(context, WakeService::class.java).setAction(ACTION_PAUSE).putExtra(EXTRA_HOLD_MS, holdMs))
        }

        fun send(context: Context, action: String) {
            context.startService(Intent(context, WakeService::class.java).setAction(action))
        }
    }
}
