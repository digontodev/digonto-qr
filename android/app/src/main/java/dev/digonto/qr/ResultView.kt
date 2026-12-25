package dev.digonto.qr

import android.app.Activity
import android.content.Intent
import android.graphics.Color
import android.graphics.Typeface
import android.graphics.drawable.GradientDrawable
import android.view.View
import android.widget.LinearLayout
import android.widget.TextView

/** the card that shows what a code holds, with what you can do with it (scan, picture, history) */
fun Activity.resultCard(r: Read, onAgain: (() -> Unit)?): View {
    val card = LinearLayout(this).apply {
        orientation = LinearLayout.VERTICAL
        setPadding(dp(18), dp(16), dp(18), dp(18))
        background = GradientDrawable().apply {
            cornerRadius = dpf(22f)
            setColor(Dg.CARD)
        }
    }
    card.addView(TextView(this).apply {
        text = r.kind.label.uppercase()
        textSize = 12f
        letterSpacing = 0.08f
        setTextColor(Dg.ACCENT)
        setTypeface(typeface, Typeface.BOLD)
    })
    card.addView(TextView(this).apply {
        text = r.title
        textSize = 20f
        setTextColor(Dg.INK)
        setTypeface(typeface, Typeface.BOLD)
        setPadding(0, dp(2), 0, dp(10))
        maxLines = 2
        ellipsize = android.text.TextUtils.TruncateAt.END
    })
    for ((name, value) in r.fields) {
        if (r.fields.size == 1 && value == r.title) continue
        val row = LinearLayout(this).apply {
            orientation = LinearLayout.VERTICAL
            setPadding(dp(12), dp(8), dp(12), dp(8))
            background = GradientDrawable().apply { cornerRadius = dpf(12f); setColor(Dg.PAPER) }
            setOnClickListener { Actions.copy(this@resultCard, value, "$name copied") }
        }
        row.addView(TextView(this).apply { text = name; textSize = 12f; setTextColor(Dg.SOFT) })
        row.addView(TextView(this).apply {
            text = if (name == "Password") value else value
            textSize = 15f
            setTextColor(Dg.INK)
            setTextIsSelectable(true)
            maxLines = 8
        })
        card.addView(row.lp(MATCH, WRAP).apply { (layoutParams as LinearLayout.LayoutParams).bottomMargin = dp(6) })
    }
    Actions.main(this, r)?.let { (label, go) ->
        card.addView(mainButton(label) { go() }.lp(MATCH, WRAP).apply { (layoutParams as LinearLayout.LayoutParams).topMargin = dp(8) })
    }
    val row = LinearLayout(this).apply { orientation = LinearLayout.HORIZONTAL }
    row.addView(plainButton(tr("Copy")) { Actions.copy(this, r.text) }.lp(0, WRAP, 1f))
    row.addView(View(this).lp(dp(8), 1))
    row.addView(plainButton(tr("Share")) { Actions.shareText(this, r.text) }.lp(0, WRAP, 1f))
    row.addView(View(this).lp(dp(8), 1))
    row.addView(plainButton(tr("Make QR")) {
        startActivity(Intent(this, CreateActivity::class.java).putExtra(CreateActivity.EXTRA_TEXT, r.text))
    }.lp(0, WRAP, 1f))
    card.addView(row.lp(MATCH, WRAP).apply { (layoutParams as LinearLayout.LayoutParams).topMargin = dp(8) })
    if (onAgain != null) {
        card.addView(TextView(this).apply {
            text = tr("Scan another")
            textSize = 15f
            gravity = android.view.Gravity.CENTER
            setTextColor(Dg.ACCENT)
            setPadding(0, dp(14), 0, dp(2))
            setOnClickListener { onAgain() }
        })
    }
    return card
}
