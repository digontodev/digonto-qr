package dev.digonto.qr

import android.content.Intent
import android.graphics.Color
import android.graphics.Typeface
import android.graphics.drawable.GradientDrawable
import android.net.Uri
import android.os.Build
import android.os.Bundle
import android.view.Gravity
import android.widget.LinearLayout
import android.widget.ScrollView
import android.widget.TextView
import android.widget.Toast
import androidx.appcompat.app.AlertDialog
import androidx.appcompat.app.AppCompatActivity

class MainActivity : AppCompatActivity() {

    private lateinit var recentBox: LinearLayout

    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        val root = LinearLayout(this).apply { orientation = LinearLayout.VERTICAL; setBackgroundColor(Dg.PAPER) }
        root.addView(header(tr("Digonto QR"), "Scan and make QR codes - offline", null))
        val scroll = ScrollView(this)
        val col = LinearLayout(this).apply { orientation = LinearLayout.VERTICAL; setPadding(dp(18), dp(18), dp(18), dp(24)) }

        col.addView(mainButton(tr("Scan a code")) { startActivity(Intent(this, ScanActivity::class.java)) }.lp(MATCH, WRAP))
        col.addView(TextView(this).apply {
            text = tr("QR codes, bar codes, Wi-Fi, contacts, links - the camera finds them by itself.")
            textSize = 13f
            setTextColor(Dg.SOFT)
            setPadding(dp(4), dp(8), dp(4), dp(16))
        })
        col.addView(plainButton(tr("Make a QR code")) { startActivity(Intent(this, CreateActivity::class.java)) }.lp(MATCH, WRAP))
        col.addView(plainButton(tr("History")) { startActivity(Intent(this, HistoryActivity::class.java)) }
            .lp(MATCH, WRAP).apply { (layoutParams as LinearLayout.LayoutParams).topMargin = dp(10) })

        col.addView(TextView(this).apply {
            text = tr("Recent")
            textSize = 15f
            setTextColor(Dg.INK)
            setTypeface(typeface, Typeface.BOLD)
            setPadding(dp(4), dp(26), 0, dp(8))
        })
        recentBox = LinearLayout(this).apply { orientation = LinearLayout.VERTICAL }
        col.addView(recentBox)
        col.addView(TextView(this).apply {
            text = tr("Digonto QR works without internet - nothing you scan leaves your phone.\n") +
                   "Version ${packageManager.getPackageInfo(packageName, 0).versionName} · digonto.dev"
            textSize = 12f
            gravity = Gravity.CENTER
            setTextColor(Dg.SOFT)
            setPadding(0, dp(28), 0, 0)
        })
        scroll.addView(col)
        root.addView(scroll, LinearLayout.LayoutParams(MATCH, 0, 1f))
        setContentView(root)
        if (savedInstanceState == null) Splash.show(this, tr("Digonto QR"))
        handleIntent(intent)
    }

    override fun onNewIntent(intent: Intent) {
        super.onNewIntent(intent)
        handleIntent(intent)
    }

    override fun onResume() {
        super.onResume()
        fillRecent()
    }

    @Suppress("DEPRECATION")
    private fun handleIntent(i: Intent?) {
        if (i?.action != Intent.ACTION_SEND) return
        val type = i.type ?: ""
        if (type.startsWith("image/")) {
            val uri: Uri? = if (Build.VERSION.SDK_INT >= 33) i.getParcelableExtra(Intent.EXTRA_STREAM, Uri::class.java) else i.getParcelableExtra(Intent.EXTRA_STREAM)
            val bytes = uri?.let { try { contentResolver.openInputStream(it)?.use { s -> s.readBytes() } } catch (_: Exception) { null } }
            val res = bytes?.let { QrImage.decodeFile(it) }?.let { QrImage.read(it) }
            if (res == null) Toast.makeText(this, tr("No code found in this picture"), Toast.LENGTH_LONG).show()
            else { History.add(this, res.text, false); showRead(res.text) }
        } else if (type == "text/plain") {
            i.getStringExtra(Intent.EXTRA_TEXT)?.let { startActivity(Intent(this, CreateActivity::class.java).putExtra(CreateActivity.EXTRA_TEXT, it)) }
        }
        i.action = null
    }

    fun showRead(text: String) {
        val scroll = ScrollView(this)
        val box = LinearLayout(this).apply { setPadding(dp(8), dp(8), dp(8), dp(8)) }
        box.addView(resultCard(Codes.parse(text), null), LinearLayout.LayoutParams(MATCH, WRAP))
        scroll.addView(box)
        AlertDialog.Builder(this).setView(scroll).setPositiveButton(tr("Close"), null).show()
    }

    private fun fillRecent() {
        recentBox.removeAllViews()
        val list = History.all(this).take(5)
        if (list.isEmpty()) {
            recentBox.addView(TextView(this).apply {
                text = tr("Codes you scan or make show up here.")
                textSize = 14f
                setTextColor(Dg.SOFT)
                setPadding(dp(4), dp(4), 0, 0)
            })
            return
        }
        for (e in list) recentBox.addView(entryRow(e) { showRead(e.text) }, LinearLayout.LayoutParams(MATCH, WRAP).apply { bottomMargin = dp(8) })
    }
}

/** one line of the history: kind, title, made / scanned and when */
fun android.app.Activity.entryRow(e: Entry, onClick: () -> Unit): LinearLayout {
    val r = Codes.parse(e.text)
    val row = LinearLayout(this).apply {
        orientation = LinearLayout.VERTICAL
        setPadding(dp(14), dp(10), dp(14), dp(10))
        background = GradientDrawable().apply { cornerRadius = dpf(14f); setColor(Dg.CARD); setStroke(dp(1), Dg.LINE) }
        setOnClickListener { onClick() }
    }
    row.addView(TextView(this).apply {
        text = r.title.ifBlank { r.kind.label }
        textSize = 15f
        setTextColor(Dg.INK)
        maxLines = 1
        ellipsize = android.text.TextUtils.TruncateAt.END
    })
    val whenText = android.text.format.DateUtils.getRelativeTimeSpanString(e.time, System.currentTimeMillis(), 60_000L)
    row.addView(TextView(this).apply {
        text = "${r.kind.label} · ${if (e.made) "made" else "scanned"} · $whenText"
        textSize = 12f
        setTextColor(Dg.SOFT)
    })
    return row
}
