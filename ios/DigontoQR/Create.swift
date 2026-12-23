import SwiftUI
import PhotosUI
import CoreImage.CIFilterBuiltins

// Make a code: link, text, Wi-Fi, contact, email, phone, SMS - with colours, round dots and a logo.

struct QrStyle {
    var dark = UIColor(red: 0x1D / 255, green: 0x15 / 255, blue: 0x48 / 255, alpha: 1)
    var light = UIColor.white
    var round = false
    var logo: UIImage?
}

enum QrMaker {
    /** the code's dots (true = dark), from Apple's on-device QR generator */
    static func modules(_ text: String, strong: Bool) -> [[Bool]]? {
        let f = CIFilter.qrCodeGenerator()
        f.message = Data(text.utf8)
        f.correctionLevel = strong ? "H" : "M"
        guard let out = f.outputImage else { return nil }
        let ctx = CIContext()
        guard let cg = ctx.createCGImage(out, from: out.extent) else { return nil }
        let w = cg.width, h = cg.height
        var px = [UInt8](repeating: 0, count: w * h * 4)
        guard let bc = CGContext(data: &px, width: w, height: h, bitsPerComponent: 8, bytesPerRow: w * 4,
                                 space: CGColorSpaceCreateDeviceRGB(), bitmapInfo: CGImageAlphaInfo.premultipliedLast.rawValue) else { return nil }
        bc.draw(cg, in: CGRect(x: 0, y: 0, width: w, height: h))
        // the generator adds a 1-dot white border
        let n = w - 2
        guard n > 0 else { return nil }
        return (0..<n).map { y in (0..<n).map { x in px[((y + 1) * w + (x + 1)) * 4] < 128 } }
    }

    static func image(_ text: String, size: CGFloat, style: QrStyle) -> UIImage? {
        guard let m = modules(text, strong: style.logo != nil) else { return nil }
        let n = m.count
        let quiet = 4
        let cell = size / CGFloat(n + quiet * 2)
        let eye = 7
        func inEye(_ x: Int, _ y: Int) -> Bool { (x < eye && y < eye) || (x >= n - eye && y < eye) || (x < eye && y >= n - eye) }
        let r = UIGraphicsImageRenderer(size: CGSize(width: size, height: size))
        return r.image { c in
            style.light.setFill()
            c.fill(CGRect(x: 0, y: 0, width: size, height: size))
            style.dark.setFill()
            for y in 0..<n { for x in 0..<n where m[y][x] && !inEye(x, y) {
                let rect = CGRect(x: CGFloat(x + quiet) * cell, y: CGFloat(y + quiet) * cell, width: cell + 0.5, height: cell + 0.5)
                if style.round { UIBezierPath(ovalIn: rect.insetBy(dx: cell * 0.05, dy: cell * 0.05)).fill() } else { UIBezierPath(rect: rect).fill() }
            } }
            for (ex, ey) in [(0, 0), (n - eye, 0), (0, n - eye)] {
                let l = CGFloat(ex + quiet) * cell, t = CGFloat(ey + quiet) * cell
                let rad = style.round ? cell * 1.8 : 0
                style.dark.setFill(); UIBezierPath(roundedRect: CGRect(x: l, y: t, width: 7 * cell, height: 7 * cell), cornerRadius: rad).fill()
                style.light.setFill(); UIBezierPath(roundedRect: CGRect(x: l + cell, y: t + cell, width: 5 * cell, height: 5 * cell), cornerRadius: rad * 0.6).fill()
                style.dark.setFill(); UIBezierPath(roundedRect: CGRect(x: l + 2 * cell, y: t + 2 * cell, width: 3 * cell, height: 3 * cell), cornerRadius: rad * 0.45).fill()
            }
            if let logo = style.logo {
                let box = size * 0.22, l = (size - box) / 2
                style.light.setFill()
                UIBezierPath(roundedRect: CGRect(x: l - cell, y: l - cell, width: box + 2 * cell, height: box + 2 * cell), cornerRadius: cell * 2).fill()
                logo.draw(in: CGRect(x: l, y: l, width: box, height: box))
            }
        }
    }
}

struct CreateView: View {
    let start: String?
    @EnvironmentObject var history: HistoryStore
    @Environment(\.dismiss) private var dismiss
    @State private var kind: Kind = .link
    @State private var f: [String: String] = [:]
    @State private var security = "WPA"
    @State private var hidden = false
    @State private var style = QrStyle()
    @State private var logoPick: PhotosPickerItem?
    @State private var saved: String?

    private let colours: [(UIColor, UIColor)] = [
        (UIColor(red: 0x1D / 255, green: 0x15 / 255, blue: 0x48 / 255, alpha: 1), .white), (.black, .white),
        (UIColor(red: 0x8A / 255, green: 0x21 / 255, blue: 0x50 / 255, alpha: 1), .white),
        (UIColor(red: 0x0B / 255, green: 0x5D / 255, blue: 0x4B / 255, alpha: 1), .white),
        (UIColor(red: 0x1D / 255, green: 0x5F / 255, blue: 0xA8 / 255, alpha: 1), .white),
        (.white, UIColor(red: 0x1D / 255, green: 0x15 / 255, blue: 0x48 / 255, alpha: 1))]

    var body: some View {
        VStack(spacing: 0) {
            HeaderBar(title: "Make a code", onBack: { dismiss() })
            ScrollView {
                VStack(alignment: .leading, spacing: 10) {
                    ScrollView(.horizontal, showsIndicators: false) {
                        HStack { ForEach(Kind.makeable) { k in
                            Text(k.rawValue).padding(.horizontal, 14).padding(.vertical, 8)
                                .foregroundStyle(k == kind ? Dg.deep : Dg.ink)
                                .background(Capsule().fill(k == kind ? AnyShapeStyle(Dg.main) : AnyShapeStyle(Color.white)))
                                .overlay(Capsule().stroke(k == kind ? .clear : Color(red: 0.82, green: 0.77, blue: 0.88)))
                                .onTapGesture { kind = k }
                        } }
                    }
                    HStack {
                        Spacer()
                        Group {
                            if let img = current() { Image(uiImage: img).resizable().interpolation(.none).scaledToFit() }
                            else { Text("Fill in the fields - the code appears here").font(.footnote).foregroundStyle(Dg.soft).multilineTextAlignment(.center) }
                        }
                        .frame(width: 240, height: 240).padding(10).background(RoundedRectangle(cornerRadius: 20).fill(.white))
                        Spacer()
                    }.padding(.vertical, 8)
                    form
                    Text("Look").font(.headline).foregroundStyle(Dg.ink).padding(.top, 10)
                    HStack(spacing: 10) { ForEach(0..<colours.count, id: \.self) { i in
                        Circle().fill(LinearGradient(colors: [Color(colours[i].0), Color(colours[i].0), Color(colours[i].1)], startPoint: .topLeading, endPoint: .bottomTrailing))
                            .frame(width: 36, height: 36).overlay(Circle().stroke(Color(red: 0.82, green: 0.77, blue: 0.88), lineWidth: 2))
                            .onTapGesture { style.dark = colours[i].0; style.light = colours[i].1 }
                    } }
                    HStack(spacing: 8) {
                        PlainButton(title: "Square dots") { style.round = false }
                        PlainButton(title: "Round dots") { style.round = true }
                    }
                    HStack(spacing: 8) {
                        PhotosPicker(selection: $logoPick, matching: .images) {
                            Text("Add a logo").foregroundStyle(Dg.ink).frame(maxWidth: .infinity).padding(.vertical, 12)
                                .background(RoundedRectangle(cornerRadius: 14).fill(.white))
                                .overlay(RoundedRectangle(cornerRadius: 14).stroke(Color(red: 0.82, green: 0.77, blue: 0.88)))
                        }
                        PlainButton(title: "No logo") { style.logo = nil }
                    }
                    HStack(spacing: 10) {
                        MainButton(title: "Save to Photos") { save() }
                        if let img = current() {
                            ShareLink(item: Image(uiImage: img), preview: SharePreview("QR code", image: Image(uiImage: img))) {
                                Text("Share").foregroundStyle(Dg.ink).frame(maxWidth: .infinity).padding(.vertical, 12)
                                    .background(RoundedRectangle(cornerRadius: 14).fill(.white))
                                    .overlay(RoundedRectangle(cornerRadius: 14).stroke(Color(red: 0.82, green: 0.77, blue: 0.88)))
                            }.simultaneousGesture(TapGesture().onEnded { history.add(payload(), made: true) })
                        }
                    }.padding(.top, 8)
                    if let saved { Text(saved).font(.footnote).foregroundStyle(Dg.soft) }
                }.padding(16)
            }
        }
        .background(Dg.paper)
        .onAppear { prefill() }
        .onChange(of: logoPick) { _, item in
            guard let item else { return }
            Task { if let d = try? await item.loadTransferable(type: Data.self), let img = UIImage(data: d) { style.logo = img }; logoPick = nil }
        }
    }

    @ViewBuilder private var form: some View {
        switch kind {
        case .link: field("Link", "digonto.dev", .URL)
        case .wifi:
            field("Network name", "My Wi-Fi")
            field("Password", "Leave empty for an open network")
            Picker("Security", selection: $security) { Text("WPA / WPA2 / WPA3").tag("WPA"); Text("WEP (old)").tag("WEP") }.pickerStyle(.segmented)
            Toggle("Hidden network", isOn: $hidden).foregroundStyle(Dg.ink)
        case .contact:
            field("Name", "Full name"); field("Phone", "+49 …", .phonePad); field("Email", "name@example.com", .emailAddress)
            field("Company", "Optional"); field("Website", "Optional", .URL)
        case .email: field("To", "name@example.com", .emailAddress); field("Subject", "Optional"); field("Message", "Optional")
        case .phone: field("Number", "+49 …", .phonePad)
        case .sms: field("Number", "+49 …", .phonePad); field("Message", "Optional")
        default: field("Text", "Any text")
        }
    }

    private func field(_ name: String, _ hint: String, _ kb: UIKeyboardType = .default) -> some View {
        VStack(alignment: .leading, spacing: 4) {
            Text(name).font(.subheadline.bold()).foregroundStyle(Dg.ink)
            TextField(hint, text: Binding(get: { f[name] ?? "" }, set: { f[name] = $0 }), axis: name == "Text" || name == "Message" ? .vertical : .horizontal)
                .keyboardType(kb).textInputAutocapitalization(kb == .default ? .sentences : .never).autocorrectionDisabled(kb != .default)
                .padding(12).background(RoundedRectangle(cornerRadius: 14).fill(.white))
                .overlay(RoundedRectangle(cornerRadius: 14).stroke(Color(red: 0.82, green: 0.77, blue: 0.88)))
        }
    }

    private func v(_ k: String) -> String { (f[k] ?? "").trimmingCharacters(in: .whitespaces) }

    private func payload() -> String {
        switch kind {
        case .link: return Codes.link(v("Link"))
        case .wifi: return v("Network name").isEmpty ? "" : Codes.wifi(ssid: v("Network name"), password: f["Password"] ?? "", security: security, hidden: hidden)
        case .contact: return v("Name").isEmpty ? "" : Codes.contact(name: v("Name"), phone: v("Phone"), email: v("Email"), org: v("Company"), url: v("Website"))
        case .email: return v("To").isEmpty ? "" : Codes.email(to: v("To"), subject: v("Subject"), body: f["Message"] ?? "")
        case .phone: return v("Number").isEmpty ? "" : Codes.phone(v("Number"))
        case .sms: return v("Number").isEmpty ? "" : Codes.sms(v("Number"), f["Message"] ?? "")
        default: return f["Text"] ?? ""
        }
    }

    private func current() -> UIImage? {
        let p = payload()
        return p.isEmpty ? nil : QrMaker.image(p, size: 1024, style: style)
    }

    private func prefill() {
        guard let start else { return }
        let r = Codes.parse(start)
        kind = Kind.makeable.contains(r.kind) ? r.kind : .text
        switch kind {
        case .link: f["Link"] = r.field("Link") ?? start
        case .wifi: f["Network name"] = r.field("Network"); f["Password"] = r.field("Password")
        case .contact: f["Name"] = r.field("Name"); f["Phone"] = r.field("Phone"); f["Email"] = r.field("Email"); f["Company"] = r.field("Company"); f["Website"] = r.field("Website")
        case .email: f["To"] = r.field("To"); f["Subject"] = r.field("Subject"); f["Message"] = r.field("Message")
        case .phone: f["Number"] = r.field("Number")
        case .sms: f["Number"] = r.field("Number"); f["Message"] = r.field("Message")
        default: f["Text"] = start
        }
    }

    private func save() {
        guard let img = current() else { saved = "Fill in the fields first"; return }
        UIImageWriteToSavedPhotosAlbum(img, nil, nil, nil)
        history.add(payload(), made: true)
        saved = "Saved to Photos"
    }
}
