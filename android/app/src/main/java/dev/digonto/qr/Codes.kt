package dev.digonto.qr

/** what a code holds, and how to build the text for each kind of code (plain Kotlin: unit-tested) */
enum class Kind(val label: String) {
    LINK("Link"), TEXT("Text"), WIFI("Wi-Fi"), CONTACT("Contact"), EMAIL("Email"), PHONE("Phone"),
    SMS("SMS"), GEO("Place"), PRODUCT("Product")
}

data class Read(val kind: Kind, val title: String, val text: String, val fields: List<Pair<String, String>> = emptyList()) {
    fun field(name: String): String? = fields.firstOrNull { it.first == name }?.second
}

object Codes {

    // ---------------------------------------------------------------- making
    /** Wi-Fi: the format every phone camera understands (WIFI:T:WPA;S:name;P:pass;H:false;;) */
    fun wifi(ssid: String, password: String, security: String = "WPA", hidden: Boolean = false): String {
        val t = if (password.isEmpty()) "nopass" else security
        val sb = StringBuilder("WIFI:T:").append(t).append(";S:").append(esc(ssid)).append(';')
        if (password.isNotEmpty()) sb.append("P:").append(esc(password)).append(';')
        if (hidden) sb.append("H:true;")
        return sb.append(';').toString()
    }

    /** a contact card (vCard 3.0) */
    fun contact(name: String, phone: String = "", email: String = "", org: String = "", url: String = "", note: String = ""): String {
        val n = name.trim()
        val parts = n.split(Regex("\\s+"))
        val last = if (parts.size > 1) parts.last() else n
        val first = if (parts.size > 1) parts.dropLast(1).joinToString(" ") else ""
        val sb = StringBuilder("BEGIN:VCARD\nVERSION:3.0\n")
        sb.append("N:").append(vesc(last)).append(';').append(vesc(first)).append(";;;\n")
        sb.append("FN:").append(vesc(n)).append('\n')
        if (org.isNotBlank()) sb.append("ORG:").append(vesc(org.trim())).append('\n')
        if (phone.isNotBlank()) sb.append("TEL;TYPE=CELL:").append(phone.trim()).append('\n')
        if (email.isNotBlank()) sb.append("EMAIL:").append(email.trim()).append('\n')
        if (url.isNotBlank()) sb.append("URL:").append(url.trim()).append('\n')
        if (note.isNotBlank()) sb.append("NOTE:").append(vesc(note.trim())).append('\n')
        return sb.append("END:VCARD").toString()
    }

    fun email(to: String, subject: String = "", body: String = ""): String {
        val q = listOfNotNull(subject.takeIf { it.isNotBlank() }?.let { "subject=" + pct(it) },
                              body.takeIf { it.isNotBlank() }?.let { "body=" + pct(it) })
        return "mailto:" + to.trim() + if (q.isEmpty()) "" else "?" + q.joinToString("&")
    }

    fun phone(number: String): String = "tel:" + number.filter { it.isDigit() || it == '+' }

    fun sms(number: String, message: String = ""): String =
        "SMSTO:" + number.filter { it.isDigit() || it == '+' } + if (message.isBlank()) "" else ":$message"

    /** a link: adds https:// when someone types just "digonto.dev" */
    fun link(url: String): String {
        val u = url.trim()
        if (u.isEmpty()) return u
        return if (Regex("^[a-zA-Z][a-zA-Z0-9+.-]*:").containsMatchIn(u)) u else "https://$u"
    }

    private fun esc(s: String) = s.replace("\\", "\\\\").replace(";", "\\;").replace(",", "\\,")
        .replace(":", "\\:").replace("\"", "\\\"")

    private fun vesc(s: String) = s.replace("\\", "\\\\").replace(";", "\\;").replace(",", "\\,").replace("\n", "\\n")

    private fun pct(s: String): String {
        val sb = StringBuilder()
        for (b in s.toByteArray(Charsets.UTF_8)) {
            val c = b.toInt() and 0xFF
            val ch = c.toChar()
            if (ch.isLetterOrDigit() && c < 128 || ch in "-._~") sb.append(ch) else sb.append('%').append("%02X".format(c))
        }
        return sb.toString()
    }

    // ---------------------------------------------------------------- reading
    fun parse(raw: String): Read {
        val s = raw.trim()
        val up = s.uppercase()
        return when {
            up.startsWith("WIFI:") -> {
                val f = wifiFields(s.substring(5))
                val ssid = f["S"] ?: ""
                Read(Kind.WIFI, ssid.ifEmpty { "Wi-Fi" }, s, listOf(
                    "Network" to ssid, "Password" to (f["P"] ?: ""), "Security" to (f["T"] ?: "nopass"),
                    "Hidden" to (if (f["H"].equals("true", true)) "yes" else "no")).filter { it.second.isNotEmpty() })
            }
            up.startsWith("BEGIN:VCARD") -> {
                val lines = unfold(s)
                fun v(key: String) = lines.firstOrNull { it.uppercase().startsWith(key) }?.substringAfter(':')?.let { unv(it) } ?: ""
                val fn = v("FN").ifEmpty { v("N").split(';').filter { it.isNotBlank() }.reversed().joinToString(" ") }
                Read(Kind.CONTACT, fn.ifEmpty { "Contact" }, s, listOf(
                    "Name" to fn, "Phone" to v("TEL"), "Email" to v("EMAIL"), "Company" to v("ORG"),
                    "Website" to v("URL"), "Note" to v("NOTE")).filter { it.second.isNotEmpty() })
            }
            up.startsWith("MECARD:") -> {
                val f = HashMap<String, String>()
                for (p in splitEsc(s.substring(7), ';')) { val i = p.indexOf(':'); if (i > 0) f[p.substring(0, i).uppercase()] = unesc(p.substring(i + 1)) }
                val name = (f["N"] ?: "").split(',').reversed().joinToString(" ").trim()
                Read(Kind.CONTACT, name.ifEmpty { "Contact" }, s, listOf(
                    "Name" to name, "Phone" to (f["TEL"] ?: ""), "Email" to (f["EMAIL"] ?: ""), "Website" to (f["URL"] ?: ""))
                    .filter { it.second.isNotEmpty() })
            }
            up.startsWith("MAILTO:") -> {
                val to = s.substring(7).substringBefore('?')
                val q = query(s.substringAfter('?', ""))
                Read(Kind.EMAIL, to, s, listOf("To" to to, "Subject" to (q["subject"] ?: ""), "Message" to (q["body"] ?: ""))
                    .filter { it.second.isNotEmpty() })
            }
            up.startsWith("MATMSG:") -> {
                val f = HashMap<String, String>()
                for (p in splitEsc(s.substring(7), ';')) { val i = p.indexOf(':'); if (i > 0) f[p.substring(0, i).uppercase()] = unesc(p.substring(i + 1)) }
                val to = f["TO"] ?: ""
                Read(Kind.EMAIL, to.ifEmpty { "Email" }, s, listOf("To" to to, "Subject" to (f["SUB"] ?: ""), "Message" to (f["BODY"] ?: ""))
                    .filter { it.second.isNotEmpty() })
            }
            up.startsWith("TEL:") -> s.substring(4).let { Read(Kind.PHONE, it, s, listOf("Number" to it)) }
            up.startsWith("SMSTO:") || up.startsWith("SMS:") -> {
                val rest = s.substringAfter(':')
                val num = rest.substringBefore(':').substringBefore('?')
                val msg = if (rest.contains(':')) rest.substringAfter(':') else query(rest.substringAfter('?', ""))["body"] ?: ""
                Read(Kind.SMS, num, s, listOf("Number" to num, "Message" to msg).filter { it.second.isNotEmpty() })
            }
            up.startsWith("GEO:") -> {
                val c = s.substring(4).substringBefore('?')
                Read(Kind.GEO, c, s, listOf("Coordinates" to c))
            }
            Regex("^(https?|ftp)://", RegexOption.IGNORE_CASE).containsMatchIn(s) ->
                Read(Kind.LINK, s.substringAfter("://").substringBefore('/').removePrefix("www."), s, listOf("Link" to s))
            Regex("^www\\.[^\\s]+\\.[a-z]{2,}", RegexOption.IGNORE_CASE).containsMatchIn(s) ->
                Read(Kind.LINK, s.removePrefix("www.").substringBefore('/'), "https://$s", listOf("Link" to "https://$s"))
            Regex("^\\d{8}$|^\\d{12,14}$").matches(s) -> Read(Kind.PRODUCT, s, s, listOf("Number" to s))
            else -> Read(Kind.TEXT, s.lineSequence().firstOrNull()?.take(60) ?: "", s, listOf("Text" to s))
        }
    }

    private fun wifiFields(body: String): Map<String, String> {
        val out = HashMap<String, String>()
        for (p in splitEsc(body, ';')) {
            val i = p.indexOf(':')
            if (i > 0) out[p.substring(0, i).uppercase()] = unesc(p.substring(i + 1))
        }
        return out
    }

    /** split at sep, but not at an escaped \sep */
    private fun splitEsc(s: String, sep: Char): List<String> {
        val out = ArrayList<String>()
        val cur = StringBuilder()
        var i = 0
        while (i < s.length) {
            val c = s[i]
            if (c == '\\' && i + 1 < s.length) { cur.append(c).append(s[i + 1]); i += 2; continue }
            if (c == sep) { out.add(cur.toString()); cur.setLength(0) } else cur.append(c)
            i++
        }
        if (cur.isNotEmpty()) out.add(cur.toString())
        return out
    }

    private fun unesc(s: String): String {
        val sb = StringBuilder()
        var i = 0
        while (i < s.length) {
            if (s[i] == '\\' && i + 1 < s.length) { sb.append(s[i + 1]); i += 2 } else { sb.append(s[i]); i++ }
        }
        return sb.toString()
    }

    private fun unv(s: String) = s.replace("\\n", "\n").replace("\\N", "\n").replace("\\,", ",").replace("\\;", ";").replace("\\\\", "\\").trim()

    /** vCard lines; a line starting with a space continues the one before */
    private fun unfold(s: String): List<String> {
        val out = ArrayList<String>()
        for (line in s.replace("\r\n", "\n").split('\n')) {
            if ((line.startsWith(" ") || line.startsWith("\t")) && out.isNotEmpty()) out[out.size - 1] = out.last() + line.substring(1)
            else out.add(line)
        }
        return out
    }

    private fun query(q: String): Map<String, String> {
        if (q.isEmpty()) return emptyMap()
        val out = HashMap<String, String>()
        for (p in q.split('&')) {
            val k = p.substringBefore('=').lowercase()
            out[k] = unpct(p.substringAfter('=', ""))
        }
        return out
    }

    private fun unpct(s: String): String {
        val bytes = java.io.ByteArrayOutputStream()
        var i = 0
        while (i < s.length) {
            val c = s[i]
            if (c == '%' && i + 2 < s.length) {
                val h = s.substring(i + 1, i + 3).toIntOrNull(16)
                if (h != null) { bytes.write(h); i += 3; continue }
            }
            if (c == '+') bytes.write(' '.code) else bytes.write(c.toString().toByteArray(Charsets.UTF_8))
            i++
        }
        return bytes.toString("UTF-8")
    }
}
