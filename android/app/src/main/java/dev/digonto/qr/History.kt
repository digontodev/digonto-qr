package dev.digonto.qr

import android.content.ClipData
import android.content.ClipboardManager
import android.content.ContentValues
import android.content.Context
import android.content.Intent
import android.graphics.Bitmap
import android.net.Uri
import android.os.Environment
import android.provider.MediaStore
import android.provider.Settings
import android.widget.Toast
import androidx.core.content.FileProvider
import org.json.JSONArray
import org.json.JSONObject
import java.io.File

/** scanned and made codes, kept on the phone only (newest first, at most 200) */
data class Entry(val text: String, val made: Boolean, val time: Long)

object History {
    private const val KEY = "history"

    fun all(ctx: Context): List<Entry> {
        val raw = ctx.getSharedPreferences("qr", Context.MODE_PRIVATE).getString(KEY, "[]") ?: "[]"
        return try {
            val a = JSONArray(raw)
            (0 until a.length()).map { a.getJSONObject(it) }.map { Entry(it.getString("t"), it.optBoolean("m"), it.optLong("at")) }
        } catch (_: Exception) { emptyList() }
    }

    fun add(ctx: Context, text: String, made: Boolean) {
        val list = all(ctx).filterNot { it.text == text && it.made == made }.toMutableList()
        list.add(0, Entry(text, made, System.currentTimeMillis()))
        save(ctx, list.take(200))
    }

    fun remove(ctx: Context, e: Entry) = save(ctx, all(ctx).filterNot { it.text == e.text && it.time == e.time })

    fun clear(ctx: Context) = save(ctx, emptyList())

    private fun save(ctx: Context, list: List<Entry>) {
        val a = JSONArray()
        for (e in list) a.put(JSONObject().put("t", e.text).put("m", e.made).put("at", e.time))
        ctx.getSharedPreferences("qr", Context.MODE_PRIVATE).edit().putString(KEY, a.toString()).apply()
    }
}

/** what can be done with a read code: open, copy, share, add a contact, join Wi-Fi … */
object Actions {

    fun copy(ctx: Context, text: String, label: String = "Copied") {
        val cm = ctx.getSystemService(Context.CLIPBOARD_SERVICE) as ClipboardManager
        cm.setPrimaryClip(ClipData.newPlainText("Digonto QR", text))
        Toast.makeText(ctx, label, Toast.LENGTH_SHORT).show()
    }

    fun shareText(ctx: Context, text: String) {
        ctx.startActivity(Intent.createChooser(Intent(Intent.ACTION_SEND).setType("text/plain").putExtra(Intent.EXTRA_TEXT, text), "Share"))
    }

    private fun open(ctx: Context, i: Intent) {
        try { ctx.startActivity(i) } catch (_: Exception) { Toast.makeText(ctx, tr("No app on this phone can open it"), Toast.LENGTH_LONG).show() }
    }

    /** the main action for each kind, with its button label */
    fun main(ctx: Context, r: Read): Pair<String, () -> Unit>? = when (r.kind) {
        Kind.LINK -> "Open link" to { open(ctx, Intent(Intent.ACTION_VIEW, Uri.parse(r.field(tr("Link")) ?: r.text))) }
        Kind.EMAIL -> "Write email" to {
            val uri = if (r.text.uppercase().startsWith("MAILTO:")) Uri.parse(r.text)
                      else Uri.parse(Codes.email(r.field(tr("To")) ?: "", r.field(tr("Subject")) ?: "", r.field(tr("Message")) ?: ""))
            open(ctx, Intent(Intent.ACTION_SENDTO, uri))
        }
        Kind.PHONE -> "Call" to { open(ctx, Intent(Intent.ACTION_DIAL, Uri.parse("tel:" + (r.field(tr("Number")) ?: "")))) }
        Kind.SMS -> "Write SMS" to {
            open(ctx, Intent(Intent.ACTION_SENDTO, Uri.parse("smsto:" + (r.field(tr("Number")) ?: ""))).putExtra("sms_body", r.field(tr("Message")) ?: ""))
        }
        Kind.GEO -> "Show on map" to { open(ctx, Intent(Intent.ACTION_VIEW, Uri.parse(r.text.lowercase().let { if (it.startsWith("geo:")) r.text else "geo:${r.text}" }))) }
        Kind.CONTACT -> "Add to contacts" to {
            val i = Intent(Intent.ACTION_INSERT).setType(android.provider.ContactsContract.Contacts.CONTENT_TYPE)
                .putExtra(android.provider.ContactsContract.Intents.Insert.NAME, r.field(tr("Name")) ?: "")
                .putExtra(android.provider.ContactsContract.Intents.Insert.PHONE, r.field(tr("Phone")) ?: "")
                .putExtra(android.provider.ContactsContract.Intents.Insert.EMAIL, r.field(tr("Email")) ?: "")
                .putExtra(android.provider.ContactsContract.Intents.Insert.COMPANY, r.field(tr("Company")) ?: "")
            open(ctx, i)
        }
        Kind.WIFI -> "Copy password, open Wi-Fi" to {
            // Android lets apps only suggest networks; the simple, honest way: copy the password, open Wi-Fi settings
            r.field(tr("Password"))?.let { copy(ctx, it, "Password copied - choose \"${r.field(tr("Network"))}\" and paste it") }
            open(ctx, Intent(Settings.ACTION_WIFI_SETTINGS))
        }
        Kind.PRODUCT -> "Search the number" to { open(ctx, Intent(Intent.ACTION_WEB_SEARCH).putExtra("query", r.text)) }
        Kind.TEXT -> null
    }

    /** a made code as a PNG: saved to Pictures › Digonto QR */
    fun savePng(ctx: Context, bmp: Bitmap, name: String): Uri? {
        val v = ContentValues().apply {
            put(MediaStore.MediaColumns.DISPLAY_NAME, "$name.png")
            put(MediaStore.MediaColumns.MIME_TYPE, "image/png")
            put(MediaStore.MediaColumns.RELATIVE_PATH, Environment.DIRECTORY_PICTURES + "/Digonto QR")
        }
        val uri = ctx.contentResolver.insert(MediaStore.Images.Media.getContentUri(MediaStore.VOLUME_EXTERNAL_PRIMARY), v) ?: return null
        ctx.contentResolver.openOutputStream(uri)?.use { bmp.compress(Bitmap.CompressFormat.PNG, 100, it) }
        return uri
    }

    fun sharePng(ctx: Context, bmp: Bitmap, name: String) {
        val dir = File(ctx.cacheDir, "share").apply { mkdirs() }
        val f = File(dir, "$name.png")
        f.outputStream().use { bmp.compress(Bitmap.CompressFormat.PNG, 100, it) }
        val uri = FileProvider.getUriForFile(ctx, "dev.digonto.qr.files", f)
        ctx.startActivity(Intent.createChooser(Intent(Intent.ACTION_SEND).setType("image/png")
            .putExtra(Intent.EXTRA_STREAM, uri).addFlags(Intent.FLAG_GRANT_READ_URI_PERMISSION), "Share the code"))
    }
}
