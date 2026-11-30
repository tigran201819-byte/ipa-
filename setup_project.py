import sys
import os
import json
import glob

app_name = sys.argv[1]
bundle_id = sys.argv[2]

os.makedirs("Sources", exist_ok=True)
os.makedirs("Assets.xcassets/AppIcon.appiconset", exist_ok=True)

icon_contents = {
    "images": [
        {
            "filename": "icon-1024.png",
            "idiom": "universal",
            "platform": "ios",
            "size": "1024x1024"
        }
    ],
    "info": {"author": "xcode", "version": 1}
}

found_icons = glob.glob("app_code/icon.*") + glob.glob("app_code/icon/AppIcon.*")
has_root_icons = False
if found_icons:
    src = found_icons[0]
    os.makedirs("Resources", exist_ok=True)
    os.system(f'sips -s format png -z 1024 1024 "{src}" --out Assets.xcassets/AppIcon.appiconset/icon-1024.png')
    os.system(f'sips -s format png -z 120 120 "{src}" --out Resources/AppIcon60x60@2x.png')
    os.system(f'sips -s format png -z 180 180 "{src}" --out Resources/AppIcon60x60@3x.png')
    has_root_icons = True

with open("Assets.xcassets/AppIcon.appiconset/Contents.json", "w") as f:
    json.dump(icon_contents, f, indent=2)

with open("Assets.xcassets/Contents.json", "w") as f:
    json.dump({"info": {"author": "xcode", "version": 1}}, f, indent=2)

swift_code = r'''import UIKit
import WebKit
import Compression
import UniformTypeIdentifiers
import Network
import CryptoKit

@main
class AppDelegate: UIResponder, UIApplicationDelegate {
    var window: UIWindow?

    func application(_ application: UIApplication, didFinishLaunchingWithOptions launchOptions: [UIApplication.LaunchOptionsKey: Any]?) -> Bool {
        window = UIWindow(frame: UIScreen.main.bounds)
        window?.rootViewController = MainViewController()
        window?.makeKeyAndVisible()
        return true
    }
}

class LocalPreviewServer {
    private var listener: NWListener?
    private let queue = DispatchQueue(label: "ipa.studio.http")
    var rootDir: URL?
    var port: UInt16 = 0

    func start(rootDir: URL, completion: @escaping (UInt16) -> Void) {
        self.rootDir = rootDir
        if self.listener != nil && self.port > 0 {
            completion(self.port)
            return
        }
        do {
            let l = try NWListener(using: .tcp, on: .any)
            self.listener = l
            var done = false
            l.stateUpdateHandler = { state in
                if case .ready = state, !done {
                    done = true
                    self.port = l.port?.rawValue ?? 0
                    completion(self.port)
                }
            }
            l.newConnectionHandler = { [weak self] conn in
                self?.handle(conn)
            }
            l.start(queue: queue)
        } catch {
            completion(0)
        }
    }

    private func handle(_ conn: NWConnection) {
        conn.start(queue: queue)
        conn.receive(minimumIncompleteLength: 1, maximumLength: 65536) { [weak self] data, _, _, _ in
            guard let self = self, let root = self.rootDir else {
                conn.cancel()
                return
            }
            var reqPath = "/index.html"
            if let d = data, let str = String(data: d, encoding: .utf8),
               let firstLine = str.components(separatedBy: "\r\n").first {
                let parts = firstLine.components(separatedBy: " ")
                if parts.count >= 2 { reqPath = parts[1] }
            }
            if let qIdx = reqPath.firstIndex(of: "?") {
                reqPath = String(reqPath[..<qIdx])
            }
            reqPath = reqPath.removingPercentEncoding ?? reqPath
            if reqPath == "/" || reqPath.isEmpty { reqPath = "/index.html" }
            let cleanRel = reqPath.trimmingCharacters(in: CharacterSet(charactersIn: "/")).replacingOccurrences(of: "..", with: "")
            let fileURL = root.appendingPathComponent(cleanRel)

            var body = Data()
            var status = "200 OK"
            var mime = self.mimeType(for: cleanRel)

            if let fileData = try? Data(contentsOf: fileURL) {
                body = fileData
            } else {
                status = "404 Not Found"
                mime = "text/plain; charset=utf-8"
                body = Data("Not Found: \(cleanRel)".utf8)
            }

            let header = "HTTP/1.1 \(status)\r\nContent-Type: \(mime)\r\nContent-Length: \(body.count)\r\nCache-Control: no-store\r\nAccess-Control-Allow-Origin: *\r\nConnection: close\r\n\r\n"
            var resp = Data(header.utf8)
            resp.append(body)
            conn.send(content: resp, completion: .contentProcessed { _ in
                conn.cancel()
            })
        }
    }

    private func mimeType(for path: String) -> String {
        switch (path as NSString).pathExtension.lowercased() {
        case "html", "htm": return "text/html; charset=utf-8"
        case "js", "mjs": return "application/javascript; charset=utf-8"
        case "css": return "text/css; charset=utf-8"
        case "json": return "application/json; charset=utf-8"
        case "png": return "image/png"
        case "jpg", "jpeg": return "image/jpeg"
        case "svg": return "image/svg+xml"
        case "gif": return "image/gif"
        case "webp": return "image/webp"
        default: return "text/plain; charset=utf-8"
        }
    }
}

class MainViewController: UIViewController, WKScriptMessageHandler, UIDocumentPickerDelegate {
    var webView: WKWebView!
    let previewServer = LocalPreviewServer()
    var pickerMode = "ipa"
    var bgTask: UIBackgroundTaskIdentifier = .invalid
    var isLightTheme = UserDefaults.standard.bool(forKey: "ipa_studio_light_theme")

    override var preferredStatusBarStyle: UIStatusBarStyle {
        return is
