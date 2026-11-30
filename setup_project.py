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

swift_code = '''import UIKit
import WebKit
import Compression
import UniformTypeIdentifiers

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

class MainViewController: UIViewController, WKScriptMessageHandler, UIDocumentPickerDelegate {
    var webView: WKWebView!

    override var preferredStatusBarStyle: UIStatusBarStyle {
        return .lightContent
    }

    override func viewDidLoad() {
        super.viewDidLoad()
        view.backgroundColor = .black

        let config = WKWebViewConfiguration()
        config.preferences.setValue(true, forKey: "allowFileAccessFromFileURLs")
        config.userContentController.add(self, name: "nativeBuilder")

        webView = WKWebView(frame: view.bounds, configuration: config)
        webView.autoresizingMask = [.flexibleWidth, .flexibleHeight]
        webView.backgroundColor = .black
        webView.isOpaque = false
        view.addSubview(webView)

        if let htmlPath = Bundle.main.path(forResource: "index", ofType: "html", inDirectory: "app_code") {
            let url = URL(fileURLWithPath: htmlPath)
            webView.loadFileURL(url, allowingReadAccessTo: url.deletingLastPathComponent())
        }
    }

    func userContentController(_ userContentController: WKUserContentController, didReceive message: WKScriptMessage) {
        guard message.name == "nativeBuilder",
              let payload = message.body as? [String: Any],
              let action = payload["action"] as? String else { return }

        if action == "buildIPA" {
            let appName = (payload["appName"] as? String) ?? "CustomApp"
            let bundleId = (payload["bundleId"] as? String) ?? "com.custom.app"
            let files = (payload["files"] as? [[String: Any]]) ?? []
            let iconB64 = payload["iconBase64"] as? String

            DispatchQueue.global(qos: .userInitiated).async {
                do {
                    let ipaURL = try self.assembleIPAOnDevice(appName: appName, bundleId: bundleId, files: files, iconB64: iconB64)
                    DispatchQueue.main.async {
                        self.webView.evaluateJavaScript("onNativeBuildSuccess('\\(ipaURL.lastPathComponent)')")
                        self.shareFile(url: ipaURL)
                    }
                } catch {
                    let msg = error.localizedDescription.replacingOccurrences(of: "'", with: "")
                    DispatchQueue.main.async {
                        self.webView.evaluateJavaScript("onNativeBuildError('\\(msg)')")
                    }
                }
            }
        } else if action == "exportProject" {
            let filename = (payload["filename"] as? String) ?? "project.ipaproj"
            let jsonString = (payload["data"] as? String) ?? "{}"
            let docsDir = FileManager.default.urls(for: .documentDirectory, in: .userDomainMask)[0]
            let fileURL = docsDir.appendingPathComponent(filename)
            try? jsonString.write(to: fileURL, atomically: true, encoding: .utf8)
            DispatchQueue.main.async {
                self.shareFile(url: fileURL)
            }
        } else if action == "pickIPA" {
            DispatchQueue.main.async {
                let picker = UIDocumentPickerViewController(forOpeningContentTypes: [.data, .archive, .item], asCopy: true)
                picker.delegate = self
                picker.allowsMultipleSelection = false
                self.present(picker, animated: true)
            }
        } else if action == "parseIPA" {
            guard let b64 = payload["data"] as? String,
                  let ipaData = Data(base64Encoded: b64) else {
                self.sendExtractResult(["error": "Не удалось декодировать файл .ipa."])
                return
            }
            DispatchQueue.global(qos: .userInitiated).async {
                let result = self.extractIPA(data: ipaData)
                self.sendExtractResult(result)
            }
        }
    }

    func documentPicker(_ controller: UIDocumentPickerViewController, didPickDocumentsAt urls: [URL]) {
        guard let fileURL = urls.first else { return }
        DispatchQueue.global(qos: .userInitiated).async {
            if let ipaData = try? Data(contentsOf: fileURL) {
                let result = self.extractIPA(data: ipaData)
                self.sendExtractResult(result)
            } else {
                self.sendExtractResult(["error": "Нет доступа к файлу. Включи Fix File Picker в настройках LiveContainer."])
            }
        }
    }

    func sendExtractResult(_ result: [String: Any]) {
        if let jsonData = try? JSONSerialization.data(withJSONObject: result, options: []) {
            let b64 = jsonData.base64EncodedString()
            DispatchQueue.main.async {
                self.webView.evaluateJavaScript("onIPAExtractedB64('\\(b64)')")
            }
        }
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
        if entries.isEmpty {
            return ["error": "Не удалось распаковать архив IPA. Возможно, это не ZIP/IPA или файл повреждён."]
        }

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
                    if let dName = plistDict["CFBundleDisplayName"] as? String ?? plistDict["CFBundleName"] as? String {
                        foundAppName = dName
                    }
                    if let bId = plistDict["CFBundleIdentifier"] as? String {
                        foundBundleId = bId + ".copy"
                    }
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
                    if let png = resized.pngData() {
                        foundIconB64 = png.base64EncodedString()
                    }
                }
                continue
            }

            if name.contains("_CodeSignature/") || name.contains("Frameworks/") || name.hasSuffix(".mobileprovision") || name.hasSuffix("Assets.car") || name.hasSuffix(".nib") {
                continue
            }

            if textExts.contains(ext) && extractedFiles.count < 25 && entry.data.count <= 262144 {
                if let text = String(data: entry.data, encoding: .utf8) {
                    var cleanPath = fileName
                    if let range = name.range(of: "app_code/") {
                        cleanPath = String(name[range.upperBound...])
                    } else if let range = name.range(of: ".app/") {
                        cleanPath = String(name[range.upperBound...])
                    }
                    extractedFiles.append(["path": cleanPath, "lang": ext, "content": text])
                } else {
                    warnings.append("Не удалось загрузить код \\(fileName). Ошибка: расшифровка")
                }
            }
        }

        if hasDRM {
            warnings.insert("Обнаружена защита FairPlay DRM (из App Store): бинарный код зашифрован.", at: 0)
        }

        if extractedFiles.isEmpty {
            warnings.append("Открытый код (HTML/JS/Python) в этом IPA не найден — приложение скомпилировано в бинарный код.")
            extractedFiles.append([
                "path": "index.html",
                "lang": "html",
                "content": "<!DOCTYPE html>\\n<html lang=\\"ru\\"><head><meta charset=\\"UTF-8\\"></head><body style=\\"background:#000;color:#fff;font-family:-apple-system,sans-serif;padding:24px\\"><h2>\\(foundAppName)</h2><p>Открытый код внутри IPA не найден.</p></body></html>"
            ])
        }

        return [
            "appName": foundAppName,
            "bundleId": foundBundleId,
            "iconBase64": foundIconB64,
            "files": extractedFiles,
            "warnings": warnings
        ]
    }

    func assembleIPAOnDevice(appName: String, bundleId: String, files: [[String: Any]], iconB64: String?) throws -> URL {
        let fm = FileManager.default
        let workDir = fm.temporaryDirectory.appendingPathComponent("ipa_work_\\(UUID().uuidString)")
        try fm.createDirectory(at: workDir, withIntermediateDirectories: true)
        defer { try? fm.removeItem(at: workDir) }

        let currentAppURL = Bundle.main.bundleURL
        let payloadDir = workDir.appendingPathComponent("Payload")
        let cleanFolderName = appName.components(separatedBy: CharacterSet.alphanumerics.inverted).joined()
        let finalAppName = cleanFolderName.isEmpty ? "CustomApp" : cleanFolderName
        let targetAppURL = payloadDir.appendingPathComponent("\\(finalAppName).app")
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

        let projectIconURL = codeDir.appendingPathComponent("icon/AppIcon.png")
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
                if fileName == "Icon.png" {
                    try? pngData.write(to: projectIconURL)
                }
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
        let outIPA = docsDir.appendingPathComponent("\\(finalAppName).ipa")
        try? fm.removeItem(at: outIPA)

        let execRelPath = "Payload/\\(finalAppName).app/\\(finalAppName)"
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
            if data.readUInt32(at: i) == 0x06054b50 {
                eocdOffset = i
                break
            }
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
            if decodedCount > 0 && decodedCount < outSize {
                return Data(destBuffer.prefix(decodedCount))
            }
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
            let perms: UInt32 = (relPath == execRelPath) ? 0x81ed0000 : 0x81a40000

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
    <key>UIUserInterfaceStyle</key>
    <string>Dark</string>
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
