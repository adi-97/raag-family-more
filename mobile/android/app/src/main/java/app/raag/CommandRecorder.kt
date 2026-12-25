package app.raag

import android.annotation.SuppressLint
import android.media.AudioFormat
import android.media.AudioRecord
import android.media.MediaRecorder
import java.io.ByteArrayOutputStream
import java.nio.ByteBuffer
import java.nio.ByteOrder
import kotlin.math.abs

object CommandRecorder {
    const val RATE = 16000
    private const val MAX_MS = 10_000
    private const val WAIT_FOR_SPEECH_MS = 4_000
    private const val SILENCE_MS = 1_200
    private const val LOUD = 900

    @SuppressLint("MissingPermission")
    fun record(): ByteArray? {
        val min = AudioRecord.getMinBufferSize(RATE, AudioFormat.CHANNEL_IN_MONO, AudioFormat.ENCODING_PCM_16BIT)
        val recorder = AudioRecord(MediaRecorder.AudioSource.VOICE_RECOGNITION, RATE, AudioFormat.CHANNEL_IN_MONO, AudioFormat.ENCODING_PCM_16BIT, min * 4)
        if (recorder.state != AudioRecord.STATE_INITIALIZED) {
            recorder.release()
            return null
        }
        val pcm = ByteArrayOutputStream()
        val chunk = ShortArray(RATE / 10)
        var elapsed = 0
        var heard = false
        var quiet = 0
        recorder.startRecording()
        try {
            while (elapsed < MAX_MS) {
                val read = recorder.read(chunk, 0, chunk.size)
                if (read <= 0) break
                val ms = read * 1000 / RATE
                elapsed += ms
                val bytes = ByteBuffer.allocate(read * 2).order(ByteOrder.LITTLE_ENDIAN)
                var peak = 0
                for (i in 0 until read) {
                    bytes.putShort(chunk[i])
                    peak = maxOf(peak, abs(chunk[i].toInt()))
                }
                pcm.write(bytes.array())
                if (peak > LOUD) {
                    heard = true
                    quiet = 0
                } else {
                    quiet += ms
                }
                if (!heard && elapsed > WAIT_FOR_SPEECH_MS) return null
                if (heard && quiet > SILENCE_MS) break
            }
        } finally {
            recorder.stop()
            recorder.release()
        }
        return if (heard) wav(pcm.toByteArray()) else null
    }

    fun wav(pcm: ByteArray): ByteArray {
        val header = ByteBuffer.allocate(44).order(ByteOrder.LITTLE_ENDIAN)
        header.put("RIFF".toByteArray()).putInt(36 + pcm.size).put("WAVE".toByteArray())
        header.put("fmt ".toByteArray()).putInt(16).putShort(1).putShort(1).putInt(RATE).putInt(RATE * 2).putShort(2).putShort(16)
        header.put("data".toByteArray()).putInt(pcm.size)
        return header.array() + pcm
    }
}
