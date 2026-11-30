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
import Darwin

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

class NativePreviewController: UIViewController, WKScriptMessageHandler {
    let url: URL
    var webView: WKWebView!

    init(url: URL) {
        self.url = url
        super.init(nibName: nil, bundle: nil)
        self.modalPresentationStyle = .fullScreen
    }

    required init?(coder: NSCoder) { fatalError() }

    override func viewDidLoad() {
        super.viewDidLoad()
        view.backgroundColor = .black

        let config = WKWebViewConfiguration()
        config.allowsInlineMediaPlayback = true
        config.userContentController.add(self, name: "nativeBuilder")

        webView = WKWebView(frame: view.bounds, configuration: config)
        webView.autoresizingMask = [.flexibleWidth, .flexibleHeight]
        webView.backgroundColor = .black
        webView.isOpaque = false
        view.addSubview(webView)
        webView.load(URLRequest(url: url, cachePolicy: .reloadIgnoringLocalAndRemoteCacheData, timeoutInterval: 15))

        let closeBtn = UIButton(type: .system)
        closeBtn.setTitle("✕ Закрыть", for: .normal)
        closeBtn.setTitleColor(.white, for: .normal)
        closeBtn.titleLabel?.font = .systemFont(ofSize: 13, weight: .semibold)
        closeBtn.backgroundColor = UIColor(white: 0.12, alpha: 0.85)
        closeBtn.layer.cornerRadius = 16
        closeBtn.layer.borderWidth = 1
        closeBtn.layer.borderColor = UIColor(white: 1, alpha: 0.18).cgColor
        closeBtn.translatesAutoresizingMaskIntoConstraints = false
        closeBtn.addTarget(self, action: #selector(closeSelf), for: .touchUpInside)
        view.addSubview(closeBtn)

        NSLayoutConstraint.activate([
            closeBtn.topAnchor.constraint(equalTo: view.safeAreaLayoutGuide.topAnchor, constant: 10),
            closeBtn.trailingAnchor.constraint(equalTo: view.trailingAnchor, constant: -14),
            closeBtn.heightAnchor.constraint(equalToConstant: 32),
            closeBtn.widthAnchor.constraint(equalToConstant: 96)
        ])
    }

    @objc func closeSelf() {
        dismiss(animated: true)
    }

    func userContentController(_ userContentController: WKUserContentController, didReceive message: WKScriptMessage) {
        if let body = message.body as? [String: Any], (body["action"] as? String) == "haptic" {
            DispatchQueue.main.async {
                UIImpactFeedbackGenerator(style: .medium).impactOccurred()
            }
        }
    }
}

class LocalPreviewServer {
    private var listener: NWListener?
    private let queue = DispatchQueue(label: "ipa.studio.ramhttp", qos: .userInteractive)
    private var ramFiles: [String: (data: Data, mime: String)] = [:]
    var port: UInt16 = 0

    func ensureStarted(completion: @escaping (UInt16) -> Void) {
        queue.async {
            if self.listener != nil && self.port > 0 {
                completion(self.port)
                return
            }
            do {
                let l = try NWListener(using: .tcp, on: .any)
                self.listener = l
                var fired = false
                l.stateUpdateHandler = { state in
                    if case .ready = state, !fired {
                        fired = true
                        self.port = l.port?.rawValue ?? 0
                        completion(self.port)
                    }
                }
                l.newConnectionHandler = { [weak self] conn in
                    self?.handle(conn)
                }
                l.start(queue: self.queue)
            } catch {
                completion(0)
            }
        }
    }

    func updateRAM(files: [String: (data: Data, mime: String)], completion: @escaping (UInt16) -> Void) {
        queue.async {
            self.ramFiles = files
            if self.listener != nil && self.port > 0 {
                completion(self.port)
            } else {
                self.ensureStarted(completion: completion)
            }
        }
    }

    private func handle(_ conn: NWConnection) {
        conn.start(queue: queue)
        conn.receive(minimumIncompleteLength: 1, maximumLength: 32768) { [weak self] data, _, _, _ in
            guard let self = self else {
                conn.cancel()
                return
            }
            var reqPath = "index.html"
            if let d = data, let str = String(data: d, encoding: .utf8),
               let firstLine = str.components(separatedBy: "\r\n").first {
                let parts = firstLine.components(separatedBy: " ")
                if parts.count >= 2 { reqPath = parts[1] }
            }
            if let qIdx = reqPath.firstIndex(of: "?") {
                reqPath = String(reqPath[..<qIdx])
            }
            reqPath = reqPath.removingPercentEncoding ?? reqPath
            let cleanRel = reqPath.trimmingCharacters(in: CharacterSet(charactersIn: "/"))
            let key = cleanRel.isEmpty ? "index.html" : cleanRel

            let body: Data
            let status: String
            let mime: String

            if let entry = self.ramFiles[key] ?? self.ramFiles[key.lowercased()] {
                body = entry.data
                mime = entry.mime
                status = "200 OK"
            } else {
                body = Data("Not Found: \(key)".utf8)
                mime = "text/plain; charset=utf-8"
                status = "404 Not Found"
            }

            let header = "HTTP/1.1 \(status)\r\nContent-Type: \(mime)\r\nContent-Length: \(body.count)\r\nCache-Control: no-store\r\nAccess-Control-Allow-Origin: *\r\nConnection: close\r\n\r\n"
            var resp = Data(header.utf8)
            resp.append(body)
            conn.send(content: resp, completion: .contentProcessed { _ in
                conn.cancel()
            })
        }
    }

    static func mimeType(for path: String) -> String {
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

    static func getWiFiIP() -> String? {
        var address: String?
        var ifaddr: UnsafeMutablePointer<ifaddrs>?
        guard getifaddrs(&ifaddr) == 0, let firstAddr = ifaddr else { return nil }
        defer { freeifaddrs(ifaddr) }
        for ptr in sequence(first: firstAddr, next: { $0.pointee.ifa_next }) {
            let flags = Int32(ptr.pointee.ifa_flags)
            let addr = ptr.pointee.ifa_addr.pointee
            if (flags & (IFF_UP | IFF_RUNNING | IFF_LOOPBACK)) == (IFF_UP | IFF_RUNNING),
               addr.sa_family == UInt8(AF_INET) {
                let name = String(cString: ptr.pointee.ifa_name)
                if name == "en0" {
                    var hostname = [CChar](repeating: 0, count: Int(NI_MAXHOST))
                    if getnameinfo(ptr.pointee.ifa_addr, socklen_t(addr.sa_len), &hostname, socklen_t(hostname.count), nil, 0, NI_NUMERICHOST) == 0 {
                        address = String(cString: hostname)
                        break
                    }
                }
            }
        }
        return address
    }
}

class MainViewController: UIViewController, WKScriptMessageHandler, UIDocumentPickerDelegate {
    var webView: WKWebView!
    let previewServer = LocalPreviewServer()
    var pickerMode = "ipa"
    var bgTask: UIBackgroundTaskIdentifier = .invalid
    var isLightTheme = UserDefaults.standard.bool(forKey: "ipa_studio_light_theme")

    override var preferredStatusBarStyle: UIStatusBarStyle {
        return isLightTheme ? .darkContent : .lightContent
    }

    override func viewDidLoad() {
        super.viewDidLoad()
        previewServer.ensureStarted { _ in }

        let bg = isLightTheme ? UIColor(red: 0.96, green: 0.96, blue: 0.97, alpha: 1.0) : .black
        view.backgroundColor = bg

        let config = WKWebViewConfiguration()
        config.preferences.setValue(true, forKey: "allowFileAccessFromFileURLs")
        config.allowsInlineMediaPlayback = true
        config.userContentController.add(self, name: "nativeBuilder")

        webView = WKWebView(frame: view.bounds, configuration: config)
        webView.autoresizingMask = [.flexibleWidth, .flexibleHeight]
        webView.backgroundColor = bg
        webView.isOpaque = false
        view.addSubview(webView)

        if let htmlPath = Bundle.main.path(forResource: "index", ofType: "html", inDirectory: "app_code") {
            let url = URL(fileURLWithPath: htmlPath)
            webView.loadFileURL(url, allowingReadAccessTo: url.deletingLastPathComponent())
        }
    }

    func callJS(_ fn: String, b64Obj: [String: Any]) {
        guard let data = try? JSONSerialization.data(withJSONObject: b64Obj, options: []) else { return }
        let b64 = data.base64EncodedString()
        DispatchQueue.main.async {
            self.webView.evaluateJavaScript("\(fn)('\(b64)')")
        }
    }

    func buildPreviewRAM(files: [[String: Any]]) -> [String: (data: Data, mime: String)] {
        var ram: [String: (data: Data, mime: String)] = [:]
        var indexHTML = ""
        var extraCSS: [String] = []
        var extraJS: [String] = []

        for f in files {
            guard let relPath = f["path"] as? String, let content = f["content"] as? String else { continue }
            if content.hasPrefix("data:image/"), let comma = content.range(of: ",") {
                let rawB64 = String(content[comma.upperBound...])
                if let imgData = Data(base64Encoded: rawB64) {
                    ram[relPath] = (imgData, LocalPreviewServer.mimeType(for: relPath))
                }
                continue
            }
            if relPath.lowercased() == "index.html" {
                indexHTML = content
            } else {
                ram[relPath] = (Data(content.utf8), LocalPreviewServer.mimeType(for: relPath))
                if relPath.lowercased().hasSuffix(".css") { extraCSS.append(relPath) }
                if relPath.lowercased().hasSuffix(".js") { extraJS.append(relPath) }
            }
        }

        let hook = """
        <script>(function(){
          window.iOS={vibrate:function(){try{window.webkit.messageHandlers.nativeBuilder.postMessage({action:'haptic'});}catch(e){}}};
          const l=console.log;
          console.log=function(...a){l.apply(console,a);try{if(window.parent!==window)parent.postMessage({type:'previewLog',level:'log',text:a.map(String).join(' ')},'*');}catch(e){}};
          window.onerror=function(m,u,ln){try{if(window.parent!==window)parent.postMessage({type:'previewLog',level:'error',text:m+' (стр. '+ln+')'},'*');}catch(e){}};
        })();</script>
        """

        var autoCSS = ""
        for c in extraCSS where !indexHTML.contains(c) {
            autoCSS += "<link rel=\"stylesheet\" href=\"\(c)\">"
        }
        var autoJS = ""
        for j in extraJS where !indexHTML.contains(j) {
            autoJS += "<script src=\"\(j)\"></script>"
        }

        if indexHTML.contains("<head>") {
            indexHTML = indexHTML.replacingOccurrences(of: "<head>", with: "<head>" + hook + autoCSS)
        } else {
            indexHTML = hook + autoCSS + indexHTML
        }
        if indexHTML.contains("</body>") {
            indexHTML = indexHTML.replacingOccurrences(of: "</body>", with: autoJS + "</body>")
        } else {
            indexHTML += autoJS
        }

        ram["index.html"] = (Data(indexHTML.utf8), "text/html; charset=utf-8")
        return ram
    }

    func userContentController(_ userContentController: WKUserContentController, didReceive message: WKScriptMessage) {
        guard message.name == "nativeBuilder",
              let payload = message.body as? [String: Any],
              let action = payload["action"] as? String else { return }

        switch action {
        case "haptic":
            DispatchQueue.main.async {
                UIImpactFeedbackGenerator(style: .medium).impactOccurred()
            }

        case "setTheme":
            let light = (payload["theme"] as? String) == "light"
            UserDefaults.standard.set(light, forKey: "ipa_studio_light_theme")
            DispatchQueue.main.async {
                self.isLightTheme = light
                let bg = light ? UIColor(red: 0.96, green: 0.96, blue: 0.97, alpha: 1.0) : .black
                UIView.animate(withDuration: 0.35) {
                    self.view.backgroundColor = bg
                    self.webView.backgroundColor = bg
                }
                self.setNeedsStatusBarAppearanceUpdate()
            }

        case "getInitState":
            let theme = UserDefaults.standard.bool(forKey: "ipa_studio_light_theme") ? "light" : "dark"
            let autoSync = UserDefaults.standard.bool(forKey: "ipa_icloud_auto")
            let hasCloud = self.resolveCloudSyncURL() != nil
            self.callJS("onNativeInitState", b64Obj: [
                "theme": theme,
                "autoSync": autoSync,
                "cloudConnected": hasCloud
            ])

        case "startPreview":
            let files = (payload["files"] as? [[String: Any]]) ?? []
            let mode = (payload["mode"] as? String) ?? "inline"
            DispatchQueue.global(qos: .userInteractive).async {
                let ram = self.buildPreviewRAM(files: files)
                self.previewServer.updateRAM(files: ram) { port in
                    let ts = Int(Date().timeIntervalSince1970 * 1000)
                    let localUrl = "http://127.0.0.1:\(port)/index.html?t=\(ts)"
                    let wifiIp = LocalPreviewServer.getWiFiIP()
                    let wifiUrl = wifiIp != nil ? "http://\(wifiIp!):\(port)/index.html" : ""
                    DispatchQueue.main.async {
                        if mode == "browser" {
                            self.openDefaultBrowser(urlStr: localUrl)
                        } else if mode == "native", let u = URL(string: localUrl) {
                            let vc = NativePreviewController(url: u)
                            self.present(vc, animated: true)
                        } else {
                            self.callJS("onPreviewReady", b64Obj: ["url": localUrl, "wifiUrl": wifiUrl])
                        }
                    }
                }
            }

        case "buildIPA":
            let appName = (payload["appName"] as? String) ?? "CustomApp"
            let bundleId = (payload["bundleId"] as? String) ?? "com.custom.app"
            let files = (payload["files"] as? [[String: Any]]) ?? []
            let iconB64 = payload["iconBase64"] as? String
            let iconPath = (payload["iconPath"] as? String) ?? "icon/AppIcon.png"

            DispatchQueue.global(qos: .userInitiated).async {
                do {
                    let ipaURL = try self.assembleIPAOnDevice(appName: appName, bundleId: bundleId, files: files, iconB64: iconB64, iconPath: iconPath)
                    DispatchQueue.main.async {
                        self.webView.evaluateJavaScript("onNativeBuildSuccess('\(ipaURL.lastPathComponent)')")
                        self.shareFile(url: ipaURL)
                    }
                } catch {
                    let msg = error.localizedDescription.replacingOccurrences(of: "'", with: "")
                    DispatchQueue.main.async {
                        self.webView.evaluateJavaScript("onNativeBuildError('\(msg)')")
                    }
                }
            }

        case "pickIPA":
            self.pickerMode = "ipa"
            DispatchQueue.main.async {
                let picker = UIDocumentPickerViewController(forOpeningContentTypes: [.data, .archive, .item], asCopy: true)
                picker.delegate = self
                self.present(picker, animated: true)
            }

        case "pickSiteZip":
            self.pickerMode = "siteZip"
            DispatchQueue.main.async {
                let picker = UIDocumentPickerViewController(forOpeningContentTypes: [.zip, .archive, .data, .item], asCopy: true)
                picker.delegate = self
                self.present(picker, animated: true)
            }

        case "exportAllZip":
            let jsonStr = (payload["data"] as? String) ?? "[]"
            DispatchQueue.global(qos: .userInitiated).async {
                do {
                    let zipURL = try self.createAllProjectsBackupZip(projectsJSON: jsonStr)
                    DispatchQueue.main.async {
                        self.callJS("onBackupExportDone", b64Obj: ["filename": zipURL.lastPathComponent])
                        self.shareFile(url: zipURL)
                    }
                } catch {
                    self.callJS("onBackupExportDone", b64Obj: ["error": error.localizedDescription])
                }
            }

        case "importAllZip":
            self.pickerMode = "backupZip"
            DispatchQueue.main.async {
                let picker = UIDocumentPickerViewController(forOpeningContentTypes: [.zip, .archive, .data, .item], asCopy: true)
                picker.delegate = self
                self.present(picker, animated: true)
            }

        case "connectICloudFolder":
            self.pickerMode = "icloudFolder"
            DispatchQueue.main.async {
                let picker = UIDocumentPickerViewController(forOpeningContentTypes: [.folder])
                picker.delegate = self
                self.present(picker, animated: true)
            }

        case "setICloudAuto":
            let enabled = (payload["enabled"] as? Bool) ?? false
            UserDefaults.standard.set(enabled, forKey: "ipa_icloud_auto")

        case "cloudSyncNow":
            let localJSON = (payload["data"] as? String) ?? "[]"
            let pushOnly = (payload["pushOnly"] as? Bool) ?? false
            DispatchQueue.global(qos: .userInitiated).async {
                let res = self.performCloudSync(localJSON: localJSON, pushOnly: pushOnly)
                self.callJS("onCloudSyncResult", b64Obj: res)
            }

        case "encryptCode":
            let text = (payload["text"] as? String) ?? ""
            let password = (payload["password"] as? String) ?? "ipa_key"
            let mode = (payload["mode"] as? String) ?? "bits"
            if let out = self.encryptAES(text: text, password: password.isEmpty ? "ipa_key" : password, binaryBits: mode == "bits") {
                self.callJS("onCryptoResult", b64Obj: ["ok": true, "mode": "encrypt", "text": out])
            } else {
                self.callJS("onCryptoResult", b64Obj: ["ok": false, "error": "Не удалось зашифровать код."])
            }

        case "decryptCode":
            let text = (payload["text"] as? String) ?? ""
            let password = (payload["password"] as? String) ?? "ipa_key"
            if let out = self.decryptAES(text: text, password: password.isEmpty ? "ipa_key" : password) {
                self.callJS("onCryptoResult", b64Obj: ["ok": true, "mode": "decrypt", "text": out])
            } else {
                self.callJS("onCryptoResult", b64Obj: ["ok": false, "error": "Неверный пароль или файл не зашифрован."])
            }

        default:
            break
        }
    }

    func openDefaultBrowser(urlStr: String) {
        if bgTask != .invalid {
            UIApplication.shared.endBackgroundTask(bgTask)
        }
        bgTask = UIApplication.shared.beginBackgroundTask(withName: "LocalPreview") {
            UIApplication.shared.endBackgroundTask(self.bgTask)
            self.bgTask = .invalid
        }
        if let u = URL(string: urlStr) {
            UIApplication.shared.open(u, options: [:], completionHandler: nil)
        }
    }

    func documentPicker(_ controller: UIDocumentPickerViewController, didPickDocumentsAt urls: [URL]) {
        guard let fileURL = urls.first else { return }

        if pickerMode == "icloudFolder" {
            let accessed = fileURL.startAccessingSecurityScopedResource()
            defer { if accessed { fileURL.stopAccessingSecurityScopedResource() } }
            if let bookmark = try? fileURL.bookmarkData(options: [], includingResourceValuesForKeys: nil, relativeTo: nil) {
                UserDefaults.standard.set(bookmark, forKey: "ipa_icloud_folder_bm")
                UserDefaults.standard.set(true, forKey: "ipa_icloud_auto")
                self.callJS("onCloudConnected", b64Obj: ["ok": true, "folder": fileURL.lastPathComponent])
            } else {
                self.callJS("onCloudConnected", b64Obj: ["ok": false, "error": "Не удалось сохранить доступ к папке."])
            }
            return
        }

        if pickerMode == "backupZip" {
            DispatchQueue.global(qos: .userInitiated).async {
                let accessed = fileURL.startAccessingSecurityScopedResource()
                defer { if accessed { fileURL.stopAccessingSecurityScopedResource() } }
                guard let zipData = try? Data(contentsOf: fileURL) else {
                    self.callJS("onBackupImportDone", b64Obj: ["error": "Нет доступа к ZIP-файлу."])
                    return
                }
                let entries = PureSwiftZip.unzipEntries(data: zipData)
                if let manifest = entries.first(where: { $0.name.hasSuffix("backup_manifest.json") }),
                   let jsonStr = String(data: manifest.data, encoding: .utf8) {
                    self.callJS("onBackupImportDone", b64Obj: ["ok": true, "data": jsonStr])
                } else {
                    self.callJS("onBackupImportDone", b64Obj: ["error": "Это не бэкап IPA Студии (нет backup_manifest.json)."])
                }
            }
            return
        }

        if pickerMode == "siteZip" {
            DispatchQueue.global(qos: .userInitiated).async {
                let accessed = fileURL.startAccessingSecurityScopedResource()
                defer { if accessed { fileURL.stopAccessingSecurityScopedResource() } }
                guard let zipData = try? Data(contentsOf: fileURL) else {
                    self.callJS("onSiteZipExtractedB64", b64Obj: ["error": "Нет доступа к ZIP. Включи Fix File Picker в настройках LiveContainer."])
                    return
                }
                let baseName = fileURL.deletingPathExtension().lastPathComponent
                let res = self.extractSiteZip(data: zipData, defaultName: baseName)
                self.callJS("onSiteZipExtractedB64", b64Obj: res)
            }
            return
        }

        DispatchQueue.global(qos: .userInitiated).async {
            let accessed = fileURL.startAccessingSecurityScopedResource()
            defer { if accessed { fileURL.stopAccessingSecurityScopedResource() } }
            if let ipaData = try? Data(contentsOf: fileURL) {
                let result = self.extractIPA(data: ipaData)
                self.callJS("onIPAExtractedB64", b64Obj: result)
            } else {
                self.callJS("onIPAExtractedB64", b64Obj: ["error": "Нет доступа к файлу. Включи Fix File Picker в настройках LiveContainer."])
            }
        }
    }

    func extractSiteZip(data: Data, defaultName: String) -> [String: Any] {
        let rawEntries = PureSwiftZip.unzipEntries(data: data)
        let validEntries = rawEntries.filter { entry in
            let n = entry.name
            if n.hasSuffix("/") { return false }
            if n.contains("__MACOSX/") || n.hasSuffix(".DS_Store") || n.hasPrefix(".git/") || n.contains("/.git/") { return false }
            return true
        }
        if validEntries.isEmpty {
            return ["error": "ZIP-архив пустой или повреждён."]
        }

        var commonPrefix = ""
        let firstComponents = validEntries.map { $0.name.components(separatedBy: "/").first ?? "" }
        if let first = firstComponents.first, !first.isEmpty,
           validEntries.allSatisfy({ $0.name.hasPrefix(first + "/") }) {
            commonPrefix = first + "/"
        }

        let textExts = ["html", "htm", "js", "mjs", "css", "py", "json", "txt", "svg", "xml", "md", "lua", "ts", "jsx", "tsx", "yml", "yaml"]
        let imgExts = ["png", "jpg", "jpeg", "webp", "gif"]

        var files: [[String: Any]] = []
        var foldersSet = Set<String>()
        var foundIconB64 = ""
        var foundIconPath = ""
        var skipped = 0
        var imgCount = 0

        for entry in validEntries {
            var relPath = entry.name
            if !commonPrefix.isEmpty && relPath.hasPrefix(commonPrefix) {
                relPath = String(relPath.dropFirst(commonPrefix.count))
            }
            relPath = relPath.trimmingCharacters(in: CharacterSet(charactersIn: "/"))
            if relPath.isEmpty { continue }

            let parts = relPath.components(separatedBy: "/")
            if parts.count > 1 {
                var acc = ""
                for i in 0..<(parts.count - 1) {
                    acc = acc.isEmpty ? parts[i] : "\(acc)/\(parts[i])"
                    foldersSet.insert(acc)
                }
            }

            let fileName = (relPath as NSString).lastPathComponent
            let ext = (fileName as NSString).pathExtension.lowercased()

            if textExts.contains(ext) {
                if files.count >= 80 || entry.data.count > 524288 { skipped += 1; continue }
                if let text = String(data: entry.data, encoding: .utf8) {
                    files.append(["path": relPath, "lang": ext, "content": text])
                }
            } else if imgExts.contains(ext) {
                if imgCount >= 25 || entry.data.count > 1048576 { skipped += 1; continue }
                imgCount += 1
                let mime = (ext == "jpg" || ext == "jpeg") ? "image/jpeg" : "image/\(ext)"
                let dataUrl = "data:\(mime);base64,\(entry.data.base64EncodedString())"
                let lowerName = fileName.lowercased()
                var isIcon = false
                if foundIconB64.isEmpty && (lowerName.contains("icon") || lowerName.contains("favicon") || lowerName.contains("logo")) {
                    if let uiImg = UIImage(data: entry.data) {
                        let format = UIGraphicsImageRendererFormat()
                        format.opaque = true
                        format.scale = 1.0
                        let resized = UIGraphicsImageRenderer(size: CGSize(width: 512, height: 512), format: format).image { _ in
                            uiImg.draw(in: CGRect(x: 0, y: 0, width: 512, height: 512))
                        }
                        if let png = resized.pngData() {
                            foundIconB64 = png.base64EncodedString()
                            foundIconPath = relPath
                            isIcon = true
                        }
                    }
                }
                files.append(["path": relPath, "lang": ext, "isIcon": isIcon, "content": dataUrl])
            } else {
                skipped += 1
            }
        }

        if files.isEmpty {
            return ["error": "В архиве не найдено веб-файлов."]
        }

        let cleanName = defaultName.components(separatedBy: CharacterSet.alphanumerics.inverted).joined()
        let appName = cleanName.isEmpty ? "ZipProject" : String(cleanName.prefix(24))
        let randId = Int.random(in: 100...999)

        return [
            "ok": true,
            "appName": appName,
            "bundleId": "com.tigran.\(appName.lowercased()).\(randId)",
            "iconBase64": foundIconB64,
            "iconPath": foundIconPath.isEmpty ? "icon/AppIcon.png" : foundIconPath,
            "folders": Array(foldersSet).sorted(),
            "files": files,
            "skipped": skipped
        ]
    }

    func resolveCloudSyncURL() -> (url: URL, scoped: Bool)? {
        if let ubiquity = FileManager.default.url(forUbiquityContainerIdentifier: nil) {
            let docs = ubiquity.appendingPathComponent("Documents")
            try? FileManager.default.createDirectory(at: docs, withIntermediateDirectories: true)
            return (docs.appendingPathComponent("ipa_studio_cloud.json"), false)
        }
        if let bm = UserDefaults.standard.data(forKey: "ipa_icloud_folder_bm") {
            var stale = false
            if let folder = try? URL(resolvingBookmarkData: bm, options: [], relativeTo: nil, bookmarkDataIsStale: &stale) {
                return (folder.appendingPathComponent("ipa_studio_cloud.json"), true)
            }
        }
        return nil
    }

    func performCloudSync(localJSON: String, pushOnly: Bool) -> [String: Any] {
        guard let target = resolveCloudSyncURL() else {
            return ["ok": false, "needConnect": true, "error": "Папка iCloud не подключена. Нажми «Подключить iCloud» в Настройках."]
        }
        let parentDir = target.url.deletingLastPathComponent()
        let accessed = target.scoped ? parentDir.startAccessingSecurityScopedResource() : false
        defer { if accessed { parentDir.stopAccessingSecurityScopedResource() } }

        let localArr = (try? JSONSerialization.jsonObject(with: Data(localJSON.utf8))) as? [[String: Any]] ?? []
        var mergedMap: [String: [String: Any]] = [:]

        if !pushOnly, let cloudData = try? Data(contentsOf: target.url),
           let cloudArr = (try? JSONSerialization.jsonObject(with: cloudData)) as? [[String: Any]] {
            for p in cloudArr {
                if let id = p["id"] as? String { mergedMap[id] = p }
            }
        }

        for p in localArr {
            if let id = p["id"] as? String {
                if let existing = mergedMap[id] {
                    let tNew = (p["updatedAt"] as? Double) ?? 0
                    let tOld = (existing["updatedAt"] as? Double) ?? 0
                    if tNew >= tOld { mergedMap[id] = p }
                } else {
                    mergedMap[id] = p
                }
            }
        }

        let mergedArr = Array(mergedMap.values).sorted {
            (($0["updatedAt"] as? Double) ?? 0) > (($1["updatedAt"] as? Double) ?? 0)
        }

        guard let outData = try? JSONSerialization.data(withJSONObject: mergedArr, options: []) else {
            return ["ok": false, "error": "Ошибка сериализации данных."]
        }

        do {
            try outData.write(to: target.url, options: .atomic)
            return ["ok": true, "count": mergedArr.count, "data": String(data: outData, encoding: .utf8) ?? "[]"]
        } catch {
            return ["ok": false, "error": "Ошибка записи в iCloud: \(error.localizedDescription)"]
        }
    }

    func createAllProjectsBackupZip(projectsJSON: String) throws -> URL {
        let fm = FileManager.default
        let workDir = fm.temporaryDirectory.appendingPathComponent("ipa_backup_\(UUID().uuidString)")
        try fm.createDirectory(at: workDir, withIntermediateDirectories: true)
        defer { try? fm.removeItem(at: workDir) }

        try projectsJSON.write(to: workDir.appendingPathComponent("backup_manifest.json"), atomically: true, encoding: .utf8)

        if let arr = (try? JSONSerialization.jsonObject(with: Data(projectsJSON.utf8))) as? [[String: Any]] {
            for p in arr {
                let rawName = (p["appName"] as? String) ?? "Project"
                let safeName = rawName.components(separatedBy: CharacterSet.alphanumerics.inverted).joined()
                let projDir = workDir.appendingPathComponent("projects/\(safeName.isEmpty ? "App" : safeName)")
                try? fm.createDirectory(at: projDir, withIntermediateDirectories: true)
                if let files = p["files"] as? [[String: Any]] {
                    for f in files {
                        guard let rel = f["path"] as? String, let content = f["content"] as? String else { continue }
                        let fURL = projDir.appendingPathComponent(rel)
                        try? fm.createDirectory(at: fURL.deletingLastPathComponent(), withIntermediateDirectories: true)
                        if content.hasPrefix("data:image/"), let comma = content.range(of: ",") {
                            if let d = Data(base64Encoded: String(content[comma.upperBound...])) {
                                try? d.write(to: fURL)
                                continue
                            }
                        }
                        try? content.write(to: fURL, atomically: true, encoding: .utf8)
                    }
                }
            }
        }

        let df = DateFormatter()
        df.dateFormat = "dd.MM.yyyy"
        let zipName = "\(df.string(from: Date())).zip"
        let docsDir = fm.urls(for: .documentDirectory, in: .userDomainMask)[0]
        let outZip = docsDir.appendingPathComponent(zipName)
        try? fm.removeItem(at: outZip)
        try PureSwiftZip.zipDirectory(sourceDir: workDir, destZip: outZip, execRelPath: "")
        return outZip
    }

    func encryptAES(text: String, password: String, binaryBits: Bool) -> String? {
        let key = SymmetricKey(data: SHA256.hash(data: Data(password.utf8)))
        guard let sealed = try? AES.GCM.seal(Data(text.utf8), using: key),
              let combined = sealed.combined else { return nil }
        if binaryBits {
            let bits = combined.map { byte -> String in
                let s = String(byte, radix: 2)
                return String(repeating: "0", count: max(0, 8 - s.count)) + s
            }.joined(separator: " ")
            return "/*IPABIN-BITS-AES256*/\n" + bits
        } else {
            return "/*IPABIN-AES256*/\n" + combined.base64EncodedString()
        }
    }

    func decryptAES(text: String, password: String) -> String? {
        let trimmed = text.trimmingCharacters(in: .whitespacesAndNewlines)
        var rawData: Data?
        if trimmed.hasPrefix("/*IPABIN-BITS-AES256*/") {
            let body = trimmed.replacingOccurrences(of: "/*IPABIN-BITS-AES256*/", with: "")
            let bitsOnly = body.filter { $0 == "0" || $0 == "1" }
            guard bitsOnly.count >= 8 && bitsOnly.count % 8 == 0 else { return nil }
            var bytes: [UInt8] = []
            var idx = bitsOnly.startIndex
            while idx < bitsOnly.endIndex {
                let next = bitsOnly.index(idx, offsetBy: 8)
                if let b = UInt8(bitsOnly[idx..<next], radix: 2) { bytes.append(b) }
                idx = next
            }
            rawData = Data(bytes)
        } else if trimmed.hasPrefix("/*IPABIN-AES256*/") {
            let body = trimmed.replacingOccurrences(of: "/*IPABIN-AES256*/", with: "").replacingOccurrences(of: "\n", with: "").trimmingCharacters(in: .whitespaces)
            rawData = Data(base64Encoded: body)
        }
        guard let d = rawData else { return nil }
        let key = SymmetricKey(data: SHA256.hash(data: Data(password.utf8)))
        guard let box = try? AES.GCM.SealedBox(combined: d),
              let opened = try? AES.GCM.open(box, using: key) else { return nil }
        return String(data: opened, encoding: .utf8)
    }

    func shareFile(url: URL) {
        let activityVC = UIActivityViewController(activityItems: [url], applicationActivities: nil)
        if let popover = activityVC.popoverPresentationController {
            popover.sourceView = self.view
            popover.sourceRect = CGRect(x: self.view.bounds.midX, y: self.view.bounds.midY, width: 0, height: 0)
        }
        self.present(activityVC, animated: true)
    }

    func generateFallbackIcon(appName: String) -> UIImage {
        let size = CGSize(width: 512, height: 512)
        let format = UIGraphicsImageRendererFormat()
        format.opaque = true
        format.scale = 1.0
        return UIGraphicsImageRenderer(size: size, format: format).image { ctx in
            UIColor(white: 0.08, alpha: 1.0).setFill()
            ctx.fill(CGRect(origin: .zero, size: size))
            let letter = String(appName.prefix(1)).uppercased()
            let attrs: [NSAttributedString.Key: Any] = [
                .font: UIFont.systemFont(ofSize: 240, weight: .bold),
                .foregroundColor: UIColor.white
            ]
            let textSize = letter.size(withAttributes: attrs)
            let rect = CGRect(x: (512 - textSize.width) / 2, y: (512 - textSize.height) / 2, width: textSize.width, height: textSize.height)
            letter.draw(in: rect, withAttributes: attrs)
        }
    }

    func extractIPA(data: Data) -> [String: Any] {
        var extractedFiles: [[String: String]] = []
        var warnings: [String] = []
        var foundAppName = "ExtractedApp"
        var foundBundleId = "com.extracted.app"
        var foundIconB64 = ""
        var hasDRM = false

        let entries = PureSwiftZip.unzipEntries(data: data)
        if entries.isEmpty { return ["error": "Не удалось распаковать архив IPA."] }

        let textExts = ["html", "htm", "js", "css", "py", "json", "txt", "lua", "swift", "c", "cpp", "h"]

        for entry in entries {
            let name = entry.name
            if name.hasSuffix("/") { continue }
            if name.contains("SC_Info/") || name.hasSuffix(".sinf") || name.hasSuffix(".supf") {
                hasDRM = true
                continue
            }
            let fileName = (name as NSString).lastPathComponent
            let ext = (fileName as NSString).pathExtension.lowercased()

            if name.hasSuffix(".app/Info.plist") {
                if let plistDict = try? PropertyListSerialization.propertyList(from: entry.data, options: [], format: nil) as? [String: Any] {
                    if let dName = plistDict["CFBundleDisplayName"] as? String ?? plistDict["CFBundleName"] as? String { foundAppName = dName }
                    if let bId = plistDict["CFBundleIdentifier"] as? String { foundBundleId = bId + ".copy" }
                }
                continue
            }

            if (fileName.contains("AppIcon") || fileName.lowercased().contains("icon")) && ext == "png" && foundIconB64.isEmpty {
                if let img = UIImage(data: entry.data) {
                    let format = UIGraphicsImageRendererFormat()
                    format.opaque = true
                    format.scale = 1.0
                    let resized = UIGraphicsImageRenderer(size: CGSize(width: 256, height: 256), format: format).image { _ in
                        img.draw(in: CGRect(x: 0, y: 0, width: 256, height: 256))
                    }
                    if let png = resized.pngData() { foundIconB64 = png.base64EncodedString() }
                }
                continue
            }

            if name.contains("_CodeSignature/") || name.contains("Frameworks/") || name.hasSuffix(".mobileprovision") || name.hasSuffix("Assets.car") || name.hasSuffix(".nib") { continue }

            if textExts.contains(ext) && extractedFiles.count < 30 && entry.data.count <= 262144 {
                if let text = String(data: entry.data, encoding: .utf8) {
                    var cleanPath = fileName
                    if let range = name.range(of: "app_code/") { cleanPath = String(name[range.upperBound...]) }
                    else if let range = name.range(of: ".app/") { cleanPath = String(name[range.upperBound...]) }
                    extractedFiles.append(["path": cleanPath, "lang": ext, "content": text])
                }
            }
        }

        if hasDRM { warnings.insert("Обнаружена защита FairPlay DRM (из App Store).", at: 0) }
        if extractedFiles.isEmpty {
            warnings.append("Открытый код (HTML/JS/Python) в этом IPA не найден.")
            extractedFiles.append([
                "path": "index.html",
                "lang": "html",
                "content": "<!DOCTYPE html>\n<html lang=\"ru\"><head><meta charset=\"UTF-8\"></head><body style=\"background:#000;color:#fff;font-family:-apple-system,sans-serif;padding:24px\"><h2>\(foundAppName)</h2><p>Открытый код внутри IPA не найден.</p></body></html>"
            ])
        }

        return ["appName": foundAppName, "bundleId": foundBundleId, "iconBase64": foundIconB64, "files": extractedFiles, "warnings": warnings]
    }

    func assembleIPAOnDevice(appName: String, bundleId: String, files: [[String: Any]], iconB64: String?, iconPath: String) throws -> URL {
        let fm = FileManager.default
        let workDir = fm.temporaryDirectory.appendingPathComponent("ipa_work_\(UUID().uuidString)")
        try fm.createDirectory(at: workDir, withIntermediateDirectories: true)
        defer { try? fm.removeItem(at: workDir) }

        let currentAppURL = Bundle.main.bundleURL
        let payloadDir = workDir.appendingPathComponent("Payload")
        let cleanFolderName = appName.components(separatedBy: CharacterSet.alphanumerics.inverted).joined()
        let finalAppName = cleanFolderName.isEmpty ? "CustomApp" : cleanFolderName
        let targetAppURL = payloadDir.appendingPathComponent("\(finalAppName).app")
        try fm.createDirectory(at: targetAppURL, withIntermediateDirectories: true)

        var oldExecName = ""
        let oldPlistURL = currentAppURL.appendingPathComponent("Info.plist")
        if let oldData = try? Data(contentsOf: oldPlistURL),
           let oldDict = try? PropertyListSerialization.propertyList(from: oldData, options: [], format: nil) as? [String: Any],
           let exec = oldDict["CFBundleExecutable"] as? String {
            oldExecName = exec
        }
        if oldExecName.isEmpty {
            oldExecName = (Bundle.main.infoDictionary?["CFBundleExecutable"] as? String) ?? currentAppURL.deletingPathExtension().lastPathComponent
        }
        let oldExecURL = currentAppURL.appendingPathComponent(oldExecName)
        let newExecURL = targetAppURL.appendingPathComponent(finalAppName)
        try fm.copyItem(at: oldExecURL, to: newExecURL)

        let oldFrameworks = currentAppURL.appendingPathComponent("Frameworks")
        if fm.fileExists(atPath: oldFrameworks.path) {
            try? fm.copyItem(at: oldFrameworks, to: targetAppURL.appendingPathComponent("Frameworks"))
        }

        let codeDir = targetAppURL.appendingPathComponent("app_code")
        try fm.createDirectory(at: codeDir, withIntermediateDirectories: true)

        for f in files {
            guard let relPath = f["path"] as? String, let content = f["content"] as? String else { continue }
            let fileURL = codeDir.appendingPathComponent(relPath)
            try fm.createDirectory(at: fileURL.deletingLastPathComponent(), withIntermediateDirectories: true)
            if content.hasPrefix("data:image/"), let comma = content.range(of: ",") {
                let rawB64 = String(content[comma.upperBound...])
                if let imgData = Data(base64Encoded: rawB64) {
                    try imgData.write(to: fileURL)
                    continue
                }
            }
            try content.write(to: fileURL, atomically: true, encoding: .utf8)
        }

        let projectIconURL = codeDir.appendingPathComponent(iconPath)
        let sourceImg: UIImage
        if let fileData = try? Data(contentsOf: projectIconURL), let img = UIImage(data: fileData) {
            sourceImg = img
        } else if let b64 = iconB64, !b64.isEmpty, let rawData = Data(base64Encoded: b64), let img = UIImage(data: rawData) {
            sourceImg = img
        } else {
            sourceImg = generateFallbackIcon(appName: appName)
        }

        let format = UIGraphicsImageRendererFormat()
        format.opaque = true
        format.scale = 1.0

        let iconVariants: [(String, CGFloat)] = [
            ("AppIcon60x60.png", 180),
            ("AppIcon60x60@2x.png", 120),
            ("AppIcon60x60@3x.png", 180),
            ("Icon.png", 1024)
        ]

        try fm.createDirectory(at: projectIconURL.deletingLastPathComponent(), withIntermediateDirectories: true)

        for (fileName, dim) in iconVariants {
            let renderer = UIGraphicsImageRenderer(size: CGSize(width: dim, height: dim), format: format)
            if let pngData = renderer.image(actions: { _ in
                sourceImg.draw(in: CGRect(x: 0, y: 0, width: dim, height: dim))
            }).pngData() {
                try? pngData.write(to: targetAppURL.appendingPathComponent(fileName))
                if fileName == "Icon.png" { try? pngData.write(to: projectIconURL) }
            }
        }

        let newPlistDict: [String: Any] = [
            "CFBundleDevelopmentRegion": "ru",
            "CFBundleDisplayName": appName,
            "CFBundleExecutable": finalAppName,
            "CFBundleIdentifier": bundleId,
            "CFBundleInfoDictionaryVersion": "6.0",
            "CFBundleName": appName,
            "CFBundlePackageType": "APPL",
            "CFBundleShortVersionString": "1.0",
            "CFBundleVersion": "1",
            "CFBundleSupportedPlatforms": ["iPhoneOS"],
            "MinimumOSVersion": "15.0",
            "UIDeviceFamily": [1, 2],
            "LSRequiresIPhoneOS": true,
            "UIFileSharingEnabled": true,
            "LSSupportsOpeningDocumentsInPlace": true,
            "NSAppTransportSecurity": [
                "NSAllowsArbitraryLoads": true,
                "NSAllowsLocalNetworking": true
            ],
            "UIUserInterfaceStyle": "Dark",
            "UILaunchScreen": [String: Any](),
            "CFBundleIconFile": "AppIcon60x60",
            "CFBundleIconFiles": ["AppIcon60x60"],
            "CFBundleIcons": [
                "CFBundlePrimaryIcon": [
                    "CFBundleIconFiles": ["AppIcon60x60"],
                    "UIPrerenderedIcon": true
                ]
            ]
        ]

        let plistURL = targetAppURL.appendingPathComponent("Info.plist")
        let newPlistData = try PropertyListSerialization.data(fromPropertyList: newPlistDict, format: .xml, options: 0)
        try newPlistData.write(to: plistURL)

        let docsDir = fm.urls(for: .documentDirectory, in: .userDomainMask)[0]
        let outIPA = docsDir.appendingPathComponent("\(finalAppName).ipa")
        try? fm.removeItem(at: outIPA)

        let execRelPath = "Payload/\(finalAppName).app/\(finalAppName)"
        try PureSwiftZip.zipDirectory(sourceDir: workDir, destZip: outIPA, execRelPath: execRelPath)
        return outIPA
    }
}

struct ZipEntry {
    let name: String
    let data: Data
}

class PureSwiftZip {
    static func unzipEntries(data: Data) -> [ZipEntry] {
        var results: [ZipEntry] = []
        let count = data.count
        if count < 22 { return results }

        var eocdOffset = -1
        for i in stride(from: count - 22, through: max(0, count - 65557), by: -1) {
            if data.readUInt32(at: i) == 0x06054b50 { eocdOffset = i; break }
        }
        if eocdOffset == -1 { return results }

        let totalEntries = Int(data.readUInt16(at: eocdOffset + 10))
        var cdOffset = Int(data.readUInt32(at: eocdOffset + 16))

        for _ in 0..<totalEntries {
            if cdOffset + 46 > count || data.readUInt32(at: cdOffset) != 0x02014b50 { break }
            let compMethod = data.readUInt16(at: cdOffset + 10)
            let compSize = Int(data.readUInt32(at: cdOffset + 20))
            let uncompSize = Int(data.readUInt32(at: cdOffset + 24))
            let nameLen = Int(data.readUInt16(at: cdOffset + 28))
            let extraLen = Int(data.readUInt16(at: cdOffset + 30))
            let commentLen = Int(data.readUInt16(at: cdOffset + 32))
            let localHeaderOffset = Int(data.readUInt32(at: cdOffset + 42))

            if cdOffset + 46 + nameLen > count { break }
            let nameData = data.subdata(in: (cdOffset + 46)..<(cdOffset + 46 + nameLen))
            let name = String(data: nameData, encoding: .utf8) ?? ""

            if localHeaderOffset + 30 <= count {
                let lNameLen = Int(data.readUInt16(at: localHeaderOffset + 26))
                let lExtraLen = Int(data.readUInt16(at: localHeaderOffset + 28))
                let dataStart = localHeaderOffset + 30 + lNameLen + lExtraLen
                if dataStart >= 0 && compSize >= 0 && dataStart + compSize <= count {
                    let compData = data.subdata(in: dataStart..<(dataStart + compSize))
                    if compMethod == 0 {
                        results.append(ZipEntry(name: name, data: compData))
                    } else if compMethod == 8 {
                        if uncompSize == 0 {
                            results.append(ZipEntry(name: name, data: Data()))
                        } else if let decompressed = inflateRaw(data: compData, expectedSize: uncompSize) {
                            results.append(ZipEntry(name: name, data: decompressed))
                        }
                    }
                }
            }
            cdOffset += 46 + nameLen + extraLen + commentLen
        }
        return results
    }

    static func inflateRaw(data: Data, expectedSize: Int) -> Data? {
        var outSize = max(expectedSize + 1024, 65536)
        for _ in 0..<4 {
            var destBuffer = [UInt8](repeating: 0, count: outSize)
            let decodedCount = data.withUnsafeBytes { rawBuf -> Int in
                guard let srcPtr = rawBuf.baseAddress?.assumingMemoryBound(to: UInt8.self) else { return 0 }
                return compression_decode_buffer(&destBuffer, outSize, srcPtr, data.count, nil, COMPRESSION_ZLIB)
            }
            if decodedCount > 0 && decodedCount < outSize { return Data(destBuffer.prefix(decodedCount)) }
            outSize *= 4
        }
        return nil
    }

    static func zipDirectory(sourceDir: URL, destZip: URL, execRelPath: String) throws {
        let fm = FileManager.default
        var archiveData = Data()
        var centralDirectory = Data()
        var entryCount: UInt16 = 0
        let basePath = sourceDir.resolvingSymlinksInPath().path

        let enumerator = fm.enumerator(at: sourceDir, includingPropertiesForKeys: [.isDirectoryKey], options: [])!
        for case let fileURL as URL in enumerator {
            let resourceValues = try fileURL.resourceValues(forKeys: [.isDirectoryKey])
            if resourceValues.isDirectory == true { continue }

            let fullPath = fileURL.resolvingSymlinksInPath().path
            let relPath = fullPath.hasPrefix(basePath + "/") ? String(fullPath.dropFirst(basePath.count + 1)) : fileURL.lastPathComponent
            let nameData = relPath.data(using: .utf8)!
            let fileData = try Data(contentsOf: fileURL)
            let crc = crc32(data: fileData)
            let localOffset = UInt32(archiveData.count)
            let perms: UInt32 = (relPath == execRelPath && !execRelPath.isEmpty) ? 0x81ed0000 : 0x81a40000

            var localHeader = Data()
            localHeader.appendUInt32(0x04034b50)
            localHeader.appendUInt16(20)
            localHeader.appendUInt16(0)
            localHeader.appendUInt16(0)
            localHeader.appendUInt16(0)
            localHeader.appendUInt16(0)
            localHeader.appendUInt32(crc)
            localHeader.appendUInt32(UInt32(fileData.count))
            localHeader.appendUInt32(UInt32(fileData.count))
            localHeader.appendUInt16(UInt16(nameData.count))
            localHeader.appendUInt16(0)
            localHeader.append(nameData)

            archiveData.append(localHeader)
            archiveData.append(fileData)

            var cdHeader = Data()
            cdHeader.appendUInt32(0x02014b50)
            cdHeader.appendUInt16(0x0314)
            cdHeader.appendUInt16(20)
            cdHeader.appendUInt16(0)
            cdHeader.appendUInt16(0)
            cdHeader.appendUInt16(0)
            cdHeader.appendUInt16(0)
            cdHeader.appendUInt32(crc)
            cdHeader.appendUInt32(UInt32(fileData.count))
            cdHeader.appendUInt32(UInt32(fileData.count))
            cdHeader.appendUInt16(UInt16(nameData.count))
            cdHeader.appendUInt16(0)
            cdHeader.appendUInt16(0)
            cdHeader.appendUInt16(0)
            cdHeader.appendUInt16(0)
            cdHeader.appendUInt32(perms)
            cdHeader.appendUInt32(localOffset)
            cdHeader.append(nameData)

            centralDirectory.append(cdHeader)
            entryCount += 1
        }

        let cdOffset = UInt32(archiveData.count)
        let cdSize = UInt32(centralDirectory.count)
        archiveData.append(centralDirectory)

        var eocd = Data()
        eocd.appendUInt32(0x06054b50)
        eocd.appendUInt16(0)
        eocd.appendUInt16(0)
        eocd.appendUInt16(entryCount)
        eocd.appendUInt16(entryCount)
        eocd.appendUInt32(cdSize)
        eocd.appendUInt32(cdOffset)
        eocd.appendUInt16(0)

        archiveData.append(eocd)
        try archiveData.write(to: destZip)
    }

    static func crc32(data: Data) -> UInt32 {
        var crc: UInt32 = 0xffffffff
        for byte in data {
            var b = UInt32(byte)
            for _ in 0..<8 {
                let mix = (crc ^ b) & 1
                crc >>= 1
                if mix != 0 { crc ^= 0xedb88320 }
                b >>= 1
            }
        }
        return ~crc
    }
}

extension Data {
    mutating func appendUInt16(_ value: UInt16) {
        var v = value.littleEndian
        append(Data(bytes: &v, count: 2))
    }
    mutating func appendUInt32(_ value: UInt32) {
        var v = value.littleEndian
        append(Data(bytes: &v, count: 4))
    }
    func readUInt16(at offset: Int) -> UInt16 {
        guard offset >= 0, offset + 2 <= count else { return 0 }
        return self.subdata(in: offset..<(offset + 2)).withUnsafeBytes { $0.load(as: UInt16.self).littleEndian }
    }
    func readUInt32(at offset: Int) -> UInt32 {
        guard offset >= 0, offset + 4 <= count else { return 0 }
        return self.subdata(in: offset..<(offset + 4)).withUnsafeBytes { $0.load(as: UInt32.self).littleEndian }
    }
}
'''

info_plist = f'''<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN" "http://www.apple.com/DTDs/PropertyList-1.0.dtd">
<plist version="1.0">
<dict>
    <key>CFBundleDevelopmentRegion</key>
    <string>ru</string>
    <key>CFBundleDisplayName</key>
    <string>{app_name}</string>
    <key>CFBundleExecutable</key>
    <string>$(EXECUTABLE_NAME)</string>
    <key>CFBundleIdentifier</key>
    <string>$(PRODUCT_BUNDLE_IDENTIFIER)</string>
    <key>CFBundleIconFile</key>
    <string>AppIcon60x60</string>
    <key>CFBundleIconFiles</key>
    <array>
        <string>AppIcon60x60</string>
    </array>
    <key>CFBundleIcons</key>
    <dict>
        <key>CFBundlePrimaryIcon</key>
        <dict>
            <key>CFBundleIconFiles</key>
            <array>
                <string>AppIcon60x60</string>
            </array>
            <key>UIPrerenderedIcon</key>
            <true/>
        </dict>
    </dict>
    <key>CFBundleInfoDictionaryVersion</key>
    <string>6.0</string>
    <key>CFBundleName</key>
    <string>$(PRODUCT_NAME)</string>
    <key>CFBundlePackageType</key>
    <string>APPL</string>
    <key>CFBundleShortVersionString</key>
    <string>1.0</string>
    <key>CFBundleVersion</key>
    <string>1</string>
    <key>LSRequiresIPhoneOS</key>
    <true/>
    <key>UIFileSharingEnabled</key>
    <true/>
    <key>LSSupportsOpeningDocumentsInPlace</key>
    <true/>
    <key>NSAppTransportSecurity</key>
    <dict>
        <key>NSAllowsArbitraryLoads</key>
        <true/>
        <key>NSAllowsLocalNetworking</key>
        <true/>
    </dict>
    <key>NSLocalNetworkUsageDescription</key>
    <string>Локальный сервер для быстрого предпросмотра и Wi-Fi Live доступа.</string>
    <key>UILaunchScreen</key>
    <dict/>
</dict>
</plist>
'''

with open("Sources/App.swift", "w", encoding="utf-8") as f:
    f.write(swift_code)

with open("Sources/Info.plist", "w", encoding="utf-8") as f:
    f.write(info_plist)

res_block = "      - path: Resources\n" if has_root_icons else ""

project_yml = f'''name: {app_name}
options:
  bundleIdPrefix: com.custom
targets:
  {app_name}:
    type: application
    platform: iOS
    deploymentTarget: "15.0"
    sources:
      - path: Sources
        excludes:
          - Info.plist
      - path: Assets.xcassets
{res_block}      - path: app_code
        type: folder
    settings:
      base:
        PRODUCT_BUNDLE_IDENTIFIER: {bundle_id}
        INFOPLIST_FILE: Sources/Info.plist
        ASSETCATALOG_COMPILER_APPICON_NAME: AppIcon
        GENERATE_INFOPLIST_FILE: NO
        ENABLE_BITCODE: NO
        CODE_SIGNING_ALLOWED: NO
'''

with open("project.yml", "w", encoding="utf-8") as f:
    f.write(project_yml)
