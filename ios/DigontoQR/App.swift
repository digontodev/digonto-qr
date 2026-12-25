import SwiftUI
import UIKit
import AVFoundation
import PhotosUI
import CoreImage.CIFilterBuiltins

// Digonto QR for iPhone and iPad: scan QR and bar codes with the camera or from a picture, make codes
// (link, text, Wi-Fi, contact, email, phone, SMS) with colours, round dots and a logo. No internet.

enum Dg {
    /// cards and bars: white in light mode, dark plum in dark mode
    static let card = dyn(0xFFFFFF, 0x221A36)
    static let wineFixed = Color(red: 0x8A / 255, green: 0x21 / 255, blue: 0x50 / 255)
    /// a colour that follows the device: light-mode value, dark-mode value
    static func dyn(_ light: UInt32, _ dark: UInt32) -> Color {
        func c(_ v: UInt32) -> UIColor { UIColor(red: CGFloat((v >> 16) & 255) / 255, green: CGFloat((v >> 8) & 255) / 255, blue: CGFloat(v & 255) / 255, alpha: 1) }
        return Color(UIColor { $0.userInterfaceStyle == .dark ? c(dark) : c(light) })
    }
    static let night = Color(red: 0x1D / 255, green: 0x15 / 255, blue: 0x48 / 255)
    static let plum = Color(red: 0x4A / 255, green: 0x1F / 255, blue: 0x6E / 255)
    static let wine = dyn(0x8A2150, 0xFF8FA8)      // text/icons: wine in light, soft rose in dark
    static let ink = dyn(0x1B1040, 0xF3EEFA)
    static let soft = dyn(0x8A7FA6, 0xA99FC4)
    static let paper = dyn(0xF6F2FA, 0x2B2240)
    static let rose = Color(red: 1, green: 0x6F / 255, blue: 0x8E / 255)
    static let amber = Color(red: 1, green: 0xB0 / 255, blue: 0x5A / 255)
    static let deep = dyn(0x2A1241, 0xFFFFFF)
    static let accent = Color(red: 0xC2 / 255, green: 0x39 / 255, blue: 0x5C / 255)
    static let dusk = LinearGradient(colors: [night, plum, wineFixed], startPoint: .topLeading, endPoint: .bottomTrailing)
    static let main = LinearGradient(colors: [rose, amber], startPoint: .leading, endPoint: .trailing)
}

@main
struct DigontoQRApp: App {
    @StateObject private var history = HistoryStore()
    var body: some Scene {
        WindowGroup {
            OpeningHost(title: "Digonto QR") {
                HomeView().environmentObject(history).tint(Dg.wine)
        
            }
        }
    }
}

// MARK: history (kept only on this phone)
struct Entry: Codable, Identifiable, Hashable {
    var id = UUID()
    let text: String
    let made: Bool
    let time: Date
}

final class HistoryStore: ObservableObject {
    @Published var items: [Entry] = []
    private let key = "history"
    init() {
        if let d = UserDefaults.standard.data(forKey: key), let l = try? JSONDecoder().decode([Entry].self, from: d) { items = l }
    }
    func add(_ text: String, made: Bool) {
        items.removeAll { $0.text == text && $0.made == made }
        items.insert(Entry(text: text, made: made, time: Date()), at: 0)
        if items.count > 200 { items.removeLast(items.count - 200) }
        save()
    }
    func remove(_ e: Entry) { items.removeAll { $0.id == e.id }; save() }
    func clear() { items = []; save() }
    private func save() { if let d = try? JSONEncoder().encode(items) { UserDefaults.standard.set(d, forKey: key) } }
}

// MARK: home
struct HomeView: View {
    @EnvironmentObject var history: HistoryStore
    @State private var scanning = false
    @State private var making = false
    @State private var shown: Read?
    @State private var showIntro = true

    var body: some View {
        NavigationStack {
            ZStack {
                VStack(spacing: 0) {
                    HeaderBar(title: "Digonto QR", subtitle: "Scan and make QR codes - offline")
                    ScrollView {
                        VStack(alignment: .leading, spacing: 12) {
                            MainButton(title: "Scan a code") { scanning = true }
                            Text("QR codes, bar codes, Wi-Fi, contacts, links - the camera finds them by itself.")
                                .font(.footnote).foregroundStyle(Dg.soft)
                            PlainButton(title: "Make a QR code") { making = true }
                            Text("Recent").font(.headline).foregroundStyle(Dg.ink).padding(.top, 14)
                            if history.items.isEmpty {
                                Text("Codes you scan or make show up here.").foregroundStyle(Dg.soft)
                            }
                            ForEach(history.items) { e in
                                EntryRow(entry: e).onTapGesture { shown = Codes.parse(e.text) }
                                    .contextMenu { Button("Remove", role: .destructive) { history.remove(e) } }
                            }
                            if !history.items.isEmpty {
                                Button("Clear history", role: .destructive) { history.clear() }.font(.footnote).padding(.top, 6)
                            }
                            Text("Digonto QR works without internet - nothing you scan leaves your phone.\ndigonto.dev")
                                .font(.caption).foregroundStyle(Dg.soft).frame(maxWidth: .infinity).multilineTextAlignment(.center).padding(.top, 20)
                        }.padding(18)
                    }
                }
                .background(Dg.paper)
                if showIntro { SplashView { showIntro = false } }
            }
            .fullScreenCover(isPresented: $scanning) { ScanView().environmentObject(history) }
            .sheet(isPresented: $making) { CreateView(start: nil).environmentObject(history) }
            .sheet(item: Binding(get: { shown.map { Shown(read: $0) } }, set: { shown = $0?.read })) { s in
                ScrollView { ResultCard(read: s.read, again: nil).padding() }.background(Dg.paper).presentationDetents([.medium, .large])
            }
        }
    }
}

struct Shown: Identifiable { let id = UUID(); let read: Read }

struct EntryRow: View {
    let entry: Entry
    var body: some View {
        let r = Codes.parse(entry.text)
        VStack(alignment: .leading, spacing: 2) {
            Text(r.title.isEmpty ? r.kind.rawValue : r.title).foregroundStyle(Dg.ink).lineLimit(1)
            Text("\(r.kind.rawValue) · \(entry.made ? "made" : "scanned") · \(entry.time.formatted(.relative(presentation: .named)))")
                .font(.caption).foregroundStyle(Dg.soft)
        }
        .frame(maxWidth: .infinity, alignment: .leading)
        .padding(12)
        .background(RoundedRectangle(cornerRadius: 14).fill(Dg.card))
        .overlay(RoundedRectangle(cornerRadius: 14).stroke(Dg.dyn(0xD1C4E0, 0x4A3D63)))
    }
}

// MARK: the look
struct HeaderBar: View {
    let title: String
    var subtitle: String? = nil
    var onBack: (() -> Void)? = nil
    var body: some View {
        HStack(spacing: 12) {
            if let onBack { Button(action: onBack) { Image(systemName: "chevron.left").font(.title3.bold()) }.foregroundStyle(.white) }
            VStack(alignment: .leading, spacing: 1) {
                Text(title).font(.title3.bold()).foregroundStyle(.white)
                if let subtitle { Text(subtitle).font(.footnote).foregroundStyle(.white.opacity(0.85)) }
            }
            Spacer()
        }
        .padding(.horizontal, 16).padding(.vertical, 14)
        .background(Dg.dusk.ignoresSafeArea(edges: .top))
    }
}

struct MainButton: View {
    let title: String
    let action: () -> Void
    var body: some View {
        Button(action: action) {
            Text(title).font(.headline).foregroundStyle(.white).frame(maxWidth: .infinity).padding(.vertical, 14)
                .background(RoundedRectangle(cornerRadius: 14).fill(Dg.main))
        }
    }
}

struct PlainButton: View {
    let title: String
    let action: () -> Void
    var body: some View {
        Button(action: action) {
            Text(title).foregroundStyle(Dg.ink).frame(maxWidth: .infinity).padding(.vertical, 12)
                .background(RoundedRectangle(cornerRadius: 14).fill(Dg.card))
                .overlay(RoundedRectangle(cornerRadius: 14).stroke(Dg.dyn(0xD1C4E0, 0x4A3D63)))
        }
    }
}

/** the Digonto opening: the banner rises with the sun, then slides away (about 1.25 s) */
struct SplashView: View {
    let done: () -> Void
    @State private var up = false
    @State private var gone = false
    var body: some View {
        ZStack {
            LinearGradient(colors: [Dg.night, Dg.plum, Color(red: 0.54, green: 0.13, blue: 0.31)], startPoint: .top, endPoint: .bottom)
            Circle().fill(LinearGradient(colors: [Dg.amber, Dg.rose], startPoint: .top, endPoint: .bottom))
                .frame(width: 120, height: 120).offset(y: up ? 70 : 160).blur(radius: 1)
            Rectangle().fill(Color(red: 0.43, green: 0.12, blue: 0.35)).frame(height: 260).offset(y: 260)
            VStack(spacing: 8) {
                Text("Digonto").font(.system(size: 40, weight: .bold, design: .rounded)).foregroundStyle(.white)
                Text("দিগন্ত").font(.system(size: 30, weight: .semibold)).foregroundStyle(Dg.amber)
                Text("Digonto QR").font(.headline).foregroundStyle(.white.opacity(0.9)).padding(.top, 20)
            }.opacity(up ? 1 : 0).offset(y: up ? -40 : -20)
        }
        .ignoresSafeArea()
        .opacity(gone ? 0 : 1)
        .offset(y: gone ? 200 : 0)
        .onAppear {
            withAnimation(.easeOut(duration: 0.9)) { up = true }
            DispatchQueue.main.asyncAfter(deadline: .now() + 0.9) {
                withAnimation(.easeIn(duration: 0.35)) { gone = true }
                DispatchQueue.main.asyncAfter(deadline: .now() + 0.36) { done() }
            }
        }
        .onTapGesture { done() }
    }
}

// MARK: what a code holds
struct ResultCard: View {
    let read: Read
    let again: (() -> Void)?
    @EnvironmentObject var history: HistoryStore
    @Environment(\.openURL) private var openURL
    @State private var making = false
    @State private var copied: String?

    var body: some View {
        VStack(alignment: .leading, spacing: 8) {
            Text(read.kind.rawValue.uppercased()).font(.caption.bold()).kerning(1).foregroundStyle(Dg.accent)
            Text(read.title).font(.title2.bold()).foregroundStyle(Dg.ink).lineLimit(2)
            ForEach(Array(read.fields.enumerated()), id: \.offset) { _, f in
                if !(read.fields.count == 1 && f.1 == read.title) {
                    VStack(alignment: .leading, spacing: 2) {
                        Text(f.0).font(.caption).foregroundStyle(Dg.soft)
                        Text(f.1).foregroundStyle(Dg.ink).textSelection(.enabled)
                    }
                    .frame(maxWidth: .infinity, alignment: .leading).padding(10)
                    .background(RoundedRectangle(cornerRadius: 12).fill(Dg.paper))
                    .onTapGesture { UIPasteboard.general.string = f.1; copied = "\(f.0) copied" }
                }
            }
            if let a = mainAction() { MainButton(title: a.0, action: a.1).padding(.top, 4) }
            HStack(spacing: 8) {
                PlainButton(title: "Copy") { UIPasteboard.general.string = read.text; copied = "Copied" }
                ShareLink(item: read.text) {
                    Text("Share").foregroundStyle(Dg.ink).frame(maxWidth: .infinity).padding(.vertical, 12)
                        .background(RoundedRectangle(cornerRadius: 14).fill(Dg.card))
                        .overlay(RoundedRectangle(cornerRadius: 14).stroke(Dg.dyn(0xD1C4E0, 0x4A3D63)))
                }
                PlainButton(title: "Make QR") { making = true }
            }
            if let copied { Text(copied).font(.footnote).foregroundStyle(Dg.soft) }
            if let again { Button("Scan another", action: again).frame(maxWidth: .infinity).padding(.top, 8).foregroundStyle(Dg.accent) }
        }
        .padding(18)
        .background(RoundedRectangle(cornerRadius: 22).fill(Dg.card))
        .sheet(isPresented: $making) { CreateView(start: read.text).environmentObject(history) }
    }

    private func mainAction() -> (String, () -> Void)? {
        switch read.kind {
        case .link: return ("Open link", { if let u = URL(string: read.field("Link") ?? read.text) { openURL(u) } })
        case .email: return ("Write email", { if let u = URL(string: read.text.lowercased().hasPrefix("mailto:") ? read.text : Codes.email(to: read.field("To") ?? "")) { openURL(u) } })
        case .phone: return ("Call", { if let u = URL(string: "tel:" + (read.field("Number") ?? "")) { openURL(u) } })
        case .sms: return ("Write SMS", { if let u = URL(string: "sms:" + (read.field("Number") ?? "")) { openURL(u) } })
        case .geo: return ("Show on map", {
            let c = read.field("Coordinates") ?? ""
            if let u = URL(string: "maps://?ll=" + c) { openURL(u) } })
        case .wifi: return ("Copy password", { UIPasteboard.general.string = read.field("Password") ?? ""; copied = "Password copied - choose \"\(read.field("Network") ?? "")\" in Settings > Wi-Fi" })
        case .contact, .product, .text: return nil
        }
    }
}

// MARK: the camera
struct ScanView: View {
    @EnvironmentObject var history: HistoryStore
    @Environment(\.dismiss) private var dismiss
    @State private var found: Read?
    @State private var torch = false
    @State private var pick: PhotosPickerItem?
    @State private var note: String?

    var body: some View {
        ZStack {
            CameraView(paused: found != nil, torch: torch) { text in
                UIImpactFeedbackGenerator(style: .medium).impactOccurred()
                history.add(text, made: false)
                found = Codes.parse(text)
            }.ignoresSafeArea()
            RoundedRectangle(cornerRadius: 22).stroke(Dg.rose, lineWidth: 3).frame(width: 250, height: 250).offset(y: -40)
            VStack {
                HStack {
                    Button("‹  Back") { dismiss() }.buttonStyle(GlassButton())
                    Spacer()
                    Button(torch ? "Light off" : "Light") { torch.toggle() }.buttonStyle(GlassButton())
                    PhotosPicker(selection: $pick, matching: .images) { Text("Picture") }.buttonStyle(GlassButton())
                }.padding()
                Spacer()
                if let found {
                    ScrollView { ResultCard(read: found, again: { self.found = nil }).padding() }.frame(maxHeight: 460)
                } else {
                    Text(note ?? "Point the camera at a QR code or bar code").foregroundStyle(.white).padding(.bottom, 40)
                }
            }
        }
        .background(.black)
        .onChange(of: pick) { _, item in
            guard let item else { return }
            Task {
                if let data = try? await item.loadTransferable(type: Data.self), let img = UIImage(data: data), let text = Reader.read(img) {
                    history.add(text, made: false)
                    found = Codes.parse(text)
                } else { note = "No code found in this picture" }
                pick = nil
            }
        }
    }
}

struct GlassButton: ButtonStyle {
    func makeBody(configuration: Configuration) -> some View {
        configuration.label.font(.subheadline).foregroundStyle(.white).padding(.horizontal, 14).padding(.vertical, 8)
            .background(Capsule().fill(.white.opacity(configuration.isPressed ? 0.35 : 0.2)))
            .overlay(Capsule().stroke(.white.opacity(0.35)))
    }
}

enum Reader {
    /** a code in a picture (CoreImage's on-device QR detector) */
    static func read(_ img: UIImage) -> String? {
        guard let ci = CIImage(image: img) else { return nil }
        let det = CIDetector(ofType: CIDetectorTypeQRCode, context: nil, options: [CIDetectorAccuracy: CIDetectorAccuracyHigh])
        let f = det?.features(in: ci).compactMap { ($0 as? CIQRCodeFeature)?.messageString }
        return f?.first
    }
}

struct CameraView: UIViewRepresentable {
    let paused: Bool
    let torch: Bool
    let onCode: (String) -> Void

    func makeCoordinator() -> Coord { Coord(onCode: onCode) }

    func makeUIView(context: Context) -> PreviewUIView {
        let v = PreviewUIView()
        let s = context.coordinator.session
        v.layer0.session = s
        v.layer0.videoGravity = .resizeAspectFill
        AVCaptureDevice.requestAccess(for: .video) { ok in
            guard ok, let dev = AVCaptureDevice.default(for: .video), let input = try? AVCaptureDeviceInput(device: dev) else { return }
            s.beginConfiguration()
            if s.canAddInput(input) { s.addInput(input) }
            let out = AVCaptureMetadataOutput()
            if s.canAddOutput(out) {
                s.addOutput(out)
                out.setMetadataObjectsDelegate(context.coordinator, queue: .main)
                let want: [AVMetadataObject.ObjectType] = [.qr, .ean13, .ean8, .upce, .code128, .code39, .dataMatrix, .aztec, .pdf417, .itf14]
                out.metadataObjectTypes = want.filter { out.availableMetadataObjectTypes.contains($0) }
            }
            s.commitConfiguration()
            context.coordinator.device = dev
            DispatchQueue.global(qos: .userInitiated).async { s.startRunning() }
        }
        return v
    }

    func updateUIView(_ v: PreviewUIView, context: Context) {
        context.coordinator.paused = paused
        context.coordinator.onCode = onCode
        if let d = context.coordinator.device, d.hasTorch, (d.torchMode == .on) != torch {
            try? d.lockForConfiguration(); d.torchMode = torch ? .on : .off; d.unlockForConfiguration()
        }
    }

    static func dismantleUIView(_ v: PreviewUIView, coordinator: Coord) { coordinator.session.stopRunning() }

    final class Coord: NSObject, AVCaptureMetadataOutputObjectsDelegate {
        let session = AVCaptureSession()
        var device: AVCaptureDevice?
        var paused = false
        var onCode: (String) -> Void
        init(onCode: @escaping (String) -> Void) { self.onCode = onCode }
        func metadataOutput(_ output: AVCaptureMetadataOutput, didOutput objs: [AVMetadataObject], from connection: AVCaptureConnection) {
            guard !paused, let o = objs.first as? AVMetadataMachineReadableCodeObject, let s = o.stringValue else { return }
            paused = true
            onCode(s)
        }
    }

    final class PreviewUIView: UIView {
        override class var layerClass: AnyClass { AVCaptureVideoPreviewLayer.self }
        var layer0: AVCaptureVideoPreviewLayer { layer as! AVCaptureVideoPreviewLayer }
    }
}
