package dev.digonto.qr

import android.graphics.Bitmap
import android.graphics.BitmapFactory
import android.graphics.Color
import android.graphics.Typeface
import android.graphics.drawable.GradientDrawable
import android.os.Bundle
import android.text.Editable
import android.text.InputType
import android.text.TextWatcher
import android.view.Gravity
import android.view.View
import android.widget.CheckBox
import android.widget.EditText
import android.widget.HorizontalScrollView
import android.widget.ImageView
import android.widget.LinearLayout
import android.widget.ScrollView
import android.widget.TextView
import android.widget.Toast
import androidx.activity.result.contract.ActivityResultContracts
import androidx.appcompat.app.AppCompatActivity

/** make a code: link, text, Wi-Fi, contact, email, phone, SMS - with colours, round dots and a logo */
class CreateActivity : AppCompatActivity() {

    companion object { const val EXTRA_TEXT = "text" }

    private val kinds = listOf(Kind.LINK, Kind.TEXT, Kind.WIFI, Kind.CONTACT, Kind.EMAIL, Kind.PHONE, Kind.SMS)
    private var kind = Kind.LINK
    private lateinit var chips: LinearLayout
    private lateinit var form: LinearLayout
    private lateinit var image: ImageView
    private lateinit var info: TextView
    private val fields = LinkedHashMap<String, EditText>()
    private var hiddenBox: CheckBox? = null
    private var security = "WPA"
    private var style = Style()
    private var current: Bitmap? = null
    private var currentText = ""

    private val colours = listOf(
        Dg.NIGHT to Color.WHITE, Color.BLACK to Color.WHITE, Dg.WINE to Color.WHITE, 0xFF0B5D4B.toInt() to Color.WHITE,
        0xFF1D5FA8.toInt() to Color.WHITE, Color.WHITE to Dg.NIGHT)

    private val pickLogo = registerForActivityResult(ActivityResultContracts.GetContent()) { uri ->
        if (uri == null) return@registerForActivityResult
        val bmp = try { contentResolver.openInputStream(uri)?.use { BitmapFactory.decodeStream(it) } } catch (_: Exception) { null }
        if (bmp == null) { Toast.makeText(this, tr("That picture could not be read"), Toast.LENGTH_SHORT).show(); return@registerForActivityResult }
        val s = 256
        val f = s.toFloat() / maxOf(bmp.width, bmp.height)
        style = style.copy(logo = Bitmap.createScaledBitmap(bmp, (bmp.width * f).toInt().coerceAtLeast(1), (bmp.height * f).toInt().coerceAtLeast(1), true))
        refresh()
    }

    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        val root = LinearLayout(this).apply { orientation = LinearLayout.VERTICAL; setBackgroundColor(Dg.PAPER) }
        root.addView(header(tr("Make a code"), null) { finish() })
        val scroll = ScrollView(this)
        val col = LinearLayout(this).apply { orientation = LinearLayout.VERTICAL; setPadding(dp(16), dp(14), dp(16), dp(24)) }

        chips = LinearLayout(this).apply { orientation = LinearLayout.HORIZONTAL }
        col.addView(HorizontalScrollView(this).apply { isHorizontalScrollBarEnabled = false; addView(chips) })

        image = ImageView(this).apply {
            adjustViewBounds = true
            background = GradientDrawable().apply { cornerRadius = dpf(20f); setColor(Dg.CARD) }
            setPadding(dp(10), dp(10), dp(10), dp(10))
        }
        val holder = LinearLayout(this).apply { gravity = Gravity.CENTER; setPadding(0, dp(14), 0, dp(4)) }
        holder.addView(image, LinearLayout.LayoutParams(dp(240), dp(240)))
        col.addView(holder)
        info = TextView(this).apply { textSize = 12f; gravity = Gravity.CENTER; setTextColor(Dg.SOFT); setPadding(0, 0, 0, dp(10)) }
        col.addView(info)

        form = LinearLayout(this).apply { orientation = LinearLayout.VERTICAL }
        col.addView(form)

        col.addView(label(tr("Look")))
        val sw = LinearLayout(this).apply { orientation = LinearLayout.HORIZONTAL; gravity = Gravity.CENTER_VERTICAL }
        for ((dark, light) in colours) sw.addView(View(this).apply {
            background = GradientDrawable(GradientDrawable.Orientation.TL_BR, intArrayOf(dark, dark, light)).apply {
                shape = GradientDrawable.OVAL; setStroke(dp(2), Dg.LINE)
            }
            setOnClickListener { style = style.copy(dark = dark, light = light); refresh() }
        }, LinearLayout.LayoutParams(dp(36), dp(36)).apply { marginEnd = dp(10) })
        col.addView(sw)
        val looks = LinearLayout(this).apply { orientation = LinearLayout.HORIZONTAL; setPadding(0, dp(10), 0, 0) }
        looks.addView(plainButton(tr("Square dots")) { style = style.copy(round = false); refresh() }.lp(0, WRAP, 1f))
        looks.addView(View(this).lp(dp(8), 1))
        looks.addView(plainButton(tr("Round dots")) { style = style.copy(round = true); refresh() }.lp(0, WRAP, 1f))
        col.addView(looks)
        val logos = LinearLayout(this).apply { orientation = LinearLayout.HORIZONTAL; setPadding(0, dp(8), 0, 0) }
        logos.addView(plainButton(tr("Add a logo")) { pickLogo.launch("image/*") }.lp(0, WRAP, 1f))
        logos.addView(View(this).lp(dp(8), 1))
        logos.addView(plainButton(tr("No logo")) { style = style.copy(logo = null); refresh() }.lp(0, WRAP, 1f))
        col.addView(logos)

        val acts = LinearLayout(this).apply { orientation = LinearLayout.HORIZONTAL; setPadding(0, dp(18), 0, 0) }
        acts.addView(mainButton(tr("Save")) { save() }.lp(0, WRAP, 1f))
        acts.addView(View(this).lp(dp(10), 1))
        acts.addView(plainButton(tr("Share")) { share() }.lp(0, WRAP, 1f))
        col.addView(acts)

        scroll.addView(col)
        root.addView(scroll, LinearLayout.LayoutParams(MATCH, 0, 1f))
        setContentView(root)

        val given = intent.getStringExtra(EXTRA_TEXT)
        if (given != null) {
            val r = Codes.parse(given)
            kind = if (r.kind in kinds) r.kind else Kind.TEXT
            buildChips(); buildForm()
            prefill(r, given)
        } else { buildChips(); buildForm() }
        refresh()
    }

    private fun label(t: String) = TextView(this).apply {
        text = t; textSize = 14f; setTextColor(Dg.INK); setTypeface(typeface, Typeface.BOLD); setPadding(dp(2), dp(18), 0, dp(8))
    }

    private fun buildChips() {
        chips.removeAllViews()
        for (k in kinds) chips.addView(TextView(this).apply {
            text = k.label
            textSize = 14f
            setPadding(dp(14), dp(8), dp(14), dp(8))
            val on = k == kind
            setTextColor(if (on) Dg.DEEP else Dg.INK)
            background = if (on) GradientDrawable(GradientDrawable.Orientation.LEFT_RIGHT, intArrayOf(Dg.ROSE, Dg.AMBER)).apply { cornerRadius = dpf(18f) }
                         else GradientDrawable().apply { cornerRadius = dpf(18f); setColor(Dg.CARD); setStroke(dp(1), Dg.LINE) }
            setOnClickListener { kind = k; buildChips(); buildForm(); refresh() }
        }, LinearLayout.LayoutParams(WRAP, WRAP).apply { marginEnd = dp(8) })
    }

    private fun field(name: String, hint: String, type: Int = InputType.TYPE_CLASS_TEXT, lines: Int = 1): EditText {
        form.addView(label(name))
        val e = EditText(this).apply {
            this.hint = hint
            inputType = type or (if (lines > 1) InputType.TYPE_TEXT_FLAG_MULTI_LINE else 0)
            minLines = lines
            gravity = Gravity.TOP or Gravity.START
            setTextColor(Dg.INK)
            setPadding(dp(14), dp(12), dp(14), dp(12))
            background = GradientDrawable().apply { cornerRadius = dpf(14f); setColor(Dg.CARD); setStroke(dp(1), Dg.LINE) }
            addTextChangedListener(object : TextWatcher {
                override fun beforeTextChanged(s: CharSequence?, a: Int, b: Int, c: Int) {}
                override fun onTextChanged(s: CharSequence?, a: Int, b: Int, c: Int) {}
                override fun afterTextChanged(s: Editable?) { refresh() }
            })
        }
        form.addView(e, LinearLayout.LayoutParams(MATCH, WRAP))
        fields[name] = e
        return e
    }

    private fun buildForm() {
        form.removeAllViews(); fields.clear(); hiddenBox = null
        val text = InputType.TYPE_CLASS_TEXT
        when (kind) {
            Kind.LINK -> field(tr("Link"), "digonto.dev", text or InputType.TYPE_TEXT_VARIATION_URI)
            Kind.TEXT -> field(tr("Text"), "Any text", text, 4)
            Kind.WIFI -> {
                field(tr("Network name"), "My Wi-Fi")
                field(tr("Password"), "Leave empty for an open network", text or InputType.TYPE_TEXT_VARIATION_VISIBLE_PASSWORD)
                val row = LinearLayout(this).apply { orientation = LinearLayout.HORIZONTAL; setPadding(0, dp(8), 0, 0) }
                for (s in listOf("WPA", "WEP")) row.addView(plainButton(if (s == "WPA") "WPA / WPA2 / WPA3" else "WEP (old)") {
                    security = s; refresh()
                }.lp(0, WRAP, 1f).apply { (layoutParams as LinearLayout.LayoutParams).marginEnd = dp(8) })
                form.addView(row)
                hiddenBox = CheckBox(this).apply { setText(tr("Hidden network")); setTextColor(Dg.INK); setOnCheckedChangeListener { _, _ -> refresh() } }
                form.addView(hiddenBox)
            }
            Kind.CONTACT -> {
                field(tr("Name"), "Full name", text or InputType.TYPE_TEXT_VARIATION_PERSON_NAME)
                field(tr("Phone"), "+49 …", InputType.TYPE_CLASS_PHONE)
                field(tr("Email"), "name@example.com", text or InputType.TYPE_TEXT_VARIATION_EMAIL_ADDRESS)
                field(tr("Company"), "Optional")
                field(tr("Website"), "Optional", text or InputType.TYPE_TEXT_VARIATION_URI)
            }
            Kind.EMAIL -> {
                field(tr("To"), "name@example.com", text or InputType.TYPE_TEXT_VARIATION_EMAIL_ADDRESS)
                field(tr("Subject"), "Optional")
                field(tr("Message"), "Optional", text, 3)
            }
            Kind.PHONE -> field(tr("Number"), "+49 …", InputType.TYPE_CLASS_PHONE)
            Kind.SMS -> { field(tr("Number"), "+49 …", InputType.TYPE_CLASS_PHONE); field(tr("Message"), "Optional", text, 3) }
            else -> field(tr("Text"), "Any text", text, 4)
        }
    }

    private fun prefill(r: Read, raw: String) {
        fun set(name: String, v: String?) { if (v != null) fields[name]?.setText(v) }
        when (kind) {
            Kind.LINK -> set("Link", r.field(tr("Link")) ?: raw)
            Kind.WIFI -> { set("Network name", r.field(tr("Network"))); set("Password", r.field(tr("Password"))) }
            Kind.CONTACT -> { set("Name", r.field(tr("Name"))); set("Phone", r.field(tr("Phone"))); set("Email", r.field(tr("Email"))); set("Company", r.field(tr("Company"))); set("Website", r.field(tr("Website"))) }
            Kind.EMAIL -> { set("To", r.field(tr("To"))); set("Subject", r.field(tr("Subject"))); set("Message", r.field(tr("Message"))) }
            Kind.PHONE -> set("Number", r.field(tr("Number")))
            Kind.SMS -> { set("Number", r.field(tr("Number"))); set("Message", r.field(tr("Message"))) }
            else -> set("Text", raw)
        }
    }

    private fun v(name: String) = fields[name]?.text?.toString() ?: ""

    private fun payload(): String = when (kind) {
        Kind.LINK -> Codes.link(v("Link"))
        Kind.WIFI -> if (v("Network name").isBlank()) "" else Codes.wifi(v("Network name"), v("Password"), security, hiddenBox?.isChecked == true)
        Kind.CONTACT -> if (v("Name").isBlank()) "" else Codes.contact(v("Name"), v("Phone"), v("Email"), v("Company"), v("Website"))
        Kind.EMAIL -> if (v("To").isBlank()) "" else Codes.email(v("To"), v("Subject"), v("Message"))
        Kind.PHONE -> if (v("Number").isBlank()) "" else Codes.phone(v("Number"))
        Kind.SMS -> if (v("Number").isBlank()) "" else Codes.sms(v("Number"), v("Message"))
        else -> v("Text")
    }

    private fun refresh() {
        val text = payload()
        currentText = text
        if (text.isEmpty()) {
            current = null
            image.setImageBitmap(null)
            info.text = tr("Fill in the fields - the code appears here")
            return
        }
        try {
            val b = QrImage.make(text, 1024, style)
            current = b
            image.setImageBitmap(b)
            info.text = "${text.toByteArray().size} bytes · scan it to try"
        } catch (e: Exception) {
            current = null
            image.setImageBitmap(null)
            info.text = tr("Too long for one QR code")
        }
    }

    private fun name() = "digonto-qr-" + java.text.SimpleDateFormat("yyyyMMdd-HHmmss", java.util.Locale.US).format(java.util.Date())

    private fun save() {
        val b = current ?: run { Toast.makeText(this, tr("Fill in the fields first"), Toast.LENGTH_SHORT).show(); return }
        val uri = Actions.savePng(this, b, name())
        if (uri == null) Toast.makeText(this, tr("Could not save"), Toast.LENGTH_LONG).show()
        else { History.add(this, currentText, made = true); Toast.makeText(this, tr("Saved in Pictures › Digonto QR"), Toast.LENGTH_LONG).show() }
    }

    private fun share() {
        val b = current ?: run { Toast.makeText(this, tr("Fill in the fields first"), Toast.LENGTH_SHORT).show(); return }
        History.add(this, currentText, made = true)
        Actions.sharePng(this, b, name())
    }
}
