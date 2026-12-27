package app.raag

import android.content.Context
import android.net.Uri

data class Link(val base: String, val token: String) {
    val page: String get() = "$base/link/$token"
    fun hearUrl(language: String): String = "$base/v1/link/$token/hear?language=${Uri.encode(language)}"
}

object Prefs {
    private const val FILE = "raag"
    private const val LINK = "link"
    private const val LANGUAGE = "language"
    const val DEFAULT_LANGUAGE = "ta-IN"

    fun parse(text: String): Link? {
        val uri = Uri.parse(text.trim())
        val scheme = uri.scheme ?: return null
        val host = uri.host ?: return null
        if (scheme != "https" && !(BuildConfig.DEBUG && scheme == "http")) return null
        val parts = uri.pathSegments
        val at = parts.indexOf("link")
        if (at < 0 || at + 1 >= parts.size) return null
        val port = if (uri.port > 0) ":${uri.port}" else ""
        return Link("$scheme://$host$port", parts[at + 1])
    }

    fun link(context: Context): Link? =
        context.getSharedPreferences(FILE, Context.MODE_PRIVATE).getString(LINK, null)?.let(::parse)

    fun saveLink(context: Context, link: Link) {
        context.getSharedPreferences(FILE, Context.MODE_PRIVATE).edit().putString(LINK, link.page).apply()
    }

    fun clearLink(context: Context) {
        context.getSharedPreferences(FILE, Context.MODE_PRIVATE).edit().remove(LINK).apply()
    }

    fun language(context: Context): String =
        context.getSharedPreferences(FILE, Context.MODE_PRIVATE).getString(LANGUAGE, DEFAULT_LANGUAGE) ?: DEFAULT_LANGUAGE

    fun saveLanguage(context: Context, language: String) {
        context.getSharedPreferences(FILE, Context.MODE_PRIVATE).edit().putString(LANGUAGE, language).apply()
    }
}
