import Foundation

// What a code holds, and how to build the text for each kind (the same rules as the Android app's Codes.kt).

enum Kind: String, CaseIterable, Identifiable {
    case link = "Link", text = "Text", wifi = "Wi-Fi", contact = "Contact", email = "Email", phone = "Phone", sms = "SMS"
    case geo = "Place", product = "Product"
    var id: String { rawValue }
    static let makeable: [Kind] = [.link, .text, .wifi, .contact, .email, .phone, .sms]
}

struct Read {
    let kind: Kind
    let title: String
    let text: String
    var fields: [(String, String)] = []
    func field(_ name: String) -> String? { fields.first { $0.0 == name }?.1 }
}

enum Codes {
    // MARK: making
    static func wifi(ssid: String, password: String, security: String = "WPA", hidden: Bool = false) -> String {
        var s = "WIFI:T:\(password.isEmpty ? "nopass" : security);S:\(esc(ssid));"
        if !password.isEmpty { s += "P:\(esc(password));" }
        if hidden { s += "H:true;" }
        return s + ";"
    }

    static func contact(name: String, phone: String = "", email: String = "", org: String = "", url: String = "") -> String {
        let n = name.trimmingCharacters(in: .whitespaces)
        let parts = n.split(separator: " ").map(String.init)
        let last = parts.count > 1 ? parts.last! : n
        let first = parts.count > 1 ? parts.dropLast().joined(separator: " ") : ""
        var s = "BEGIN:VCARD\nVERSION:3.0\nN:\(vesc(last));\(vesc(first));;;\nFN:\(vesc(n))\n"
        if !org.isEmpty { s += "ORG:\(vesc(org))\n" }
        if !phone.isEmpty { s += "TEL;TYPE=CELL:\(phone)\n" }
        if !email.isEmpty { s += "EMAIL:\(email)\n" }
        if !url.isEmpty { s += "URL:\(url)\n" }
        return s + "END:VCARD"
    }

    static func email(to: String, subject: String = "", body: String = "") -> String {
        var q: [String] = []
        if !subject.isEmpty { q.append("subject=" + pct(subject)) }
        if !body.isEmpty { q.append("body=" + pct(body)) }
        return "mailto:" + to.trimmingCharacters(in: .whitespaces) + (q.isEmpty ? "" : "?" + q.joined(separator: "&"))
    }

    static func phone(_ n: String) -> String { "tel:" + n.filter { $0.isNumber || $0 == "+" } }
    static func sms(_ n: String, _ m: String = "") -> String { "SMSTO:" + n.filter { $0.isNumber || $0 == "+" } + (m.isEmpty ? "" : ":" + m) }

    static func link(_ u: String) -> String {
        let t = u.trimmingCharacters(in: .whitespaces)
        if t.isEmpty { return t }
        return t.range(of: "^[a-zA-Z][a-zA-Z0-9+.-]*:", options: .regularExpression) != nil ? t : "https://" + t
    }

    private static func esc(_ s: String) -> String {
        var o = ""
        for c in s { if "\\;,:\"".contains(c) { o.append("\\") }; o.append(c) }
        return o
    }
    private static func vesc(_ s: String) -> String {
        s.replacingOccurrences(of: "\\", with: "\\\\").replacingOccurrences(of: ";", with: "\\;")
         .replacingOccurrences(of: ",", with: "\\,").replacingOccurrences(of: "\n", with: "\\n")
    }
    private static func pct(_ s: String) -> String {
        let allowed = CharacterSet(charactersIn: "ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789-._~")
        return s.addingPercentEncoding(withAllowedCharacters: allowed) ?? s
    }

    // MARK: reading
    static func parse(_ raw: String) -> Read {
        let s = raw.trimmingCharacters(in: .whitespacesAndNewlines)
        let up = s.uppercased()
        if up.hasPrefix("WIFI:") {
            let f = fields(String(s.dropFirst(5)))
            let ssid = f["S"] ?? ""
            return Read(kind: .wifi, title: ssid.isEmpty ? "Wi-Fi" : ssid, text: s, fields: [
                ("Network", ssid), ("Password", f["P"] ?? ""), ("Security", f["T"] ?? "nopass")].filter { !$0.1.isEmpty })
        }
        if up.hasPrefix("BEGIN:VCARD") {
            let lines = s.replacingOccurrences(of: "\r\n", with: "\n").components(separatedBy: "\n")
            func v(_ k: String) -> String {
                guard let l = lines.first(where: { $0.uppercased().hasPrefix(k) }), let i = l.firstIndex(of: ":") else { return "" }
                return String(l[l.index(after: i)...]).replacingOccurrences(of: "\\n", with: "\n").replacingOccurrences(of: "\\,", with: ",")
                    .replacingOccurrences(of: "\\;", with: ";").trimmingCharacters(in: .whitespaces)
            }
            let fn = v("FN")
            return Read(kind: .contact, title: fn.isEmpty ? "Contact" : fn, text: s, fields: [
                ("Name", fn), ("Phone", v("TEL")), ("Email", v("EMAIL")), ("Company", v("ORG")), ("Website", v("URL"))].filter { !$0.1.isEmpty })
        }
        if up.hasPrefix("MECARD:") {
            let f = fields(String(s.dropFirst(7)))
            let name = (f["N"] ?? "").split(separator: ",").reversed().joined(separator: " ")
            return Read(kind: .contact, title: name.isEmpty ? "Contact" : name, text: s, fields: [
                ("Name", name), ("Phone", f["TEL"] ?? ""), ("Email", f["EMAIL"] ?? "")].filter { !$0.1.isEmpty })
        }
        if up.hasPrefix("MAILTO:") {
            let rest = String(s.dropFirst(7))
            let to = rest.components(separatedBy: "?")[0]
            let q = query(rest.contains("?") ? rest.components(separatedBy: "?").dropFirst().joined(separator: "?") : "")
            return Read(kind: .email, title: to, text: s, fields: [("To", to), ("Subject", q["subject"] ?? ""), ("Message", q["body"] ?? "")].filter { !$0.1.isEmpty })
        }
        if up.hasPrefix("TEL:") { let n = String(s.dropFirst(4)); return Read(kind: .phone, title: n, text: s, fields: [("Number", n)]) }
        if up.hasPrefix("SMSTO:") || up.hasPrefix("SMS:") {
            let rest = s.components(separatedBy: ":").dropFirst()
            let num = rest.first ?? ""
            let msg = rest.dropFirst().joined(separator: ":")
            return Read(kind: .sms, title: num, text: s, fields: [("Number", num), ("Message", msg)].filter { !$0.1.isEmpty })
        }
        if up.hasPrefix("GEO:") { let c = String(s.dropFirst(4)).components(separatedBy: "?")[0]; return Read(kind: .geo, title: c, text: s, fields: [("Coordinates", c)]) }
        if s.range(of: "^(https?|ftp)://", options: [.regularExpression, .caseInsensitive]) != nil {
            var host = s.components(separatedBy: "://").dropFirst().joined(separator: "://").components(separatedBy: "/")[0]
            if host.hasPrefix("www.") { host = String(host.dropFirst(4)) }
            return Read(kind: .link, title: host, text: s, fields: [("Link", s)])
        }
        if s.range(of: "^(\\d{8}|\\d{12,14})$", options: .regularExpression) != nil { return Read(kind: .product, title: s, text: s, fields: [("Number", s)]) }
        return Read(kind: .text, title: String((s.components(separatedBy: "\n").first ?? "").prefix(60)), text: s, fields: [("Text", s)])
    }

    private static func fields(_ body: String) -> [String: String] {
        var out: [String: String] = [:]
        var cur = ""
        var parts: [String] = []
        var it = body.makeIterator()
        while let c = it.next() {
            if c == "\\", let n = it.next() { cur.append(c); cur.append(n); continue }
            if c == ";" { parts.append(cur); cur = "" } else { cur.append(c) }
        }
        if !cur.isEmpty { parts.append(cur) }
        for p in parts {
            guard let i = p.firstIndex(of: ":") else { continue }
            var v = ""
            var esc = false
            for c in p[p.index(after: i)...] { if esc { v.append(c); esc = false } else if c == "\\" { esc = true } else { v.append(c) } }
            out[p[..<i].uppercased()] = v
        }
        return out
    }

    private static func query(_ q: String) -> [String: String] {
        var out: [String: String] = [:]
        for p in q.split(separator: "&") {
            let kv = p.split(separator: "=", maxSplits: 1).map(String.init)
            out[kv[0].lowercased()] = (kv.count > 1 ? kv[1] : "").replacingOccurrences(of: "+", with: " ").removingPercentEncoding ?? ""
        }
        return out
    }
}
