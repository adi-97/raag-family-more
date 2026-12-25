package app.raag

import org.json.JSONObject
import java.net.HttpURLConnection
import java.net.URL

object RaagApi {
    private const val TIMEOUT_MS = 20_000

    fun hear(link: Link, language: String, wav: ByteArray): String? {
        val connection = URL(link.hearUrl(language)).openConnection() as HttpURLConnection
        return try {
            connection.requestMethod = "POST"
            connection.connectTimeout = TIMEOUT_MS
            connection.readTimeout = TIMEOUT_MS
            connection.doOutput = true
            connection.setRequestProperty("Content-Type", "audio/wav")
            connection.outputStream.use { it.write(wav) }
            if (connection.responseCode != 200) return null
            val body = connection.inputStream.bufferedReader().use { it.readText() }
            JSONObject(body).optString("text").ifBlank { null }
        } catch (_: Exception) {
            null
        } finally {
            connection.disconnect()
        }
    }
}
