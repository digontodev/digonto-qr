package dev.digonto.qr

import android.os.Bundle
import android.widget.LinearLayout
import android.widget.ScrollView
import android.widget.TextView
import androidx.appcompat.app.AlertDialog
import androidx.appcompat.app.AppCompatActivity

/** every code scanned or made on this phone (kept only here) */
class HistoryActivity : AppCompatActivity() {

    private lateinit var list: LinearLayout

    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        val root = LinearLayout(this).apply { orientation = LinearLayout.VERTICAL; setBackgroundColor(Dg.PAPER) }
        val bar = header("History", null) { finish() }
        headerAction(bar, "Clear") {
            AlertDialog.Builder(this).setMessage("Remove the whole history from this phone?")
                .setPositiveButton("Remove") { _, _ -> History.clear(this); fill() }
                .setNegativeButton("Cancel", null).show()
        }
        root.addView(bar)
        val scroll = ScrollView(this)
        list = LinearLayout(this).apply { orientation = LinearLayout.VERTICAL; setPadding(dp(16), dp(14), dp(16), dp(24)) }
        scroll.addView(list)
        root.addView(scroll, LinearLayout.LayoutParams(MATCH, 0, 1f))
        setContentView(root)
        fill()
    }

    private fun fill() {
        list.removeAllViews()
        val all = History.all(this)
        if (all.isEmpty()) {
            list.addView(TextView(this).apply { text = "Nothing yet."; textSize = 14f; setTextColor(Dg.SOFT) })
            return
        }
        for (e in all) {
            val row = entryRow(e) { show(e) }
            row.setOnLongClickListener {
                AlertDialog.Builder(this).setMessage("Remove this one?")
                    .setPositiveButton("Remove") { _, _ -> History.remove(this, e); fill() }
                    .setNegativeButton("Cancel", null).show()
                true
            }
            list.addView(row, LinearLayout.LayoutParams(MATCH, WRAP).apply { bottomMargin = dp(8) })
        }
    }

    private fun show(e: Entry) {
        val scroll = ScrollView(this)
        val box = LinearLayout(this).apply { setPadding(dp(8), dp(8), dp(8), dp(8)) }
        box.addView(resultCard(Codes.parse(e.text), null), LinearLayout.LayoutParams(MATCH, WRAP))
        scroll.addView(box)
        AlertDialog.Builder(this).setView(scroll).setPositiveButton("Close", null).show()
    }
}
