// macOS offline archive tool. The key never crosses the process boundary.
import Foundation
import CryptoKit
import Security

func stop(_ msg: String) -> Never {
    FileHandle.standardError.write(Data((msg + "\n").utf8))
    exit(1)
}
let args = CommandLine.arguments
guard args.count == 2 && ["seal", "open"].contains(args[1]) else { stop("Expected seal or open") }
let identity: [String: Any] = [
    kSecClass as String: kSecClassGenericPassword,
    kSecAttrService as String: "com.mparanza.orbita.factory.archive",
    kSecAttrAccount as String: "archive-v1"
]
func loadKey(create: Bool) -> SymmetricKey {
    var lookup = identity
    lookup[kSecReturnData as String] = true
    var value: CFTypeRef?
    let result = SecItemCopyMatching(lookup as CFDictionary, &value)
    if result == errSecItemNotFound && create {
        let key = SymmetricKey(size: .bits256)
        var item = identity
        item[kSecValueData as String] = key.withUnsafeBytes { Data($0) }
        item[kSecAttrLabel as String] = "Orbita Factory archive v1"
        let status = SecItemAdd(item as CFDictionary, nil)
        guard status == errSecSuccess else { stop("Keychain save failed: \(status)") }
        return key
    }
    guard result == errSecSuccess, let data = value as? Data, data.count == 32 else {
        stop("Keychain unavailable: \(result)")
    }
    return SymmetricKey(data: data)
}
let data = FileHandle.standardInput.readDataToEndOfFile()
guard !data.isEmpty else { stop("No input") }
let seal = args[1] == "seal"
let key = loadKey(create: seal)
do {
    let context = Data("orbita-factory-archive-v1".utf8)
    if seal {
        let box = try AES.GCM.seal(data, using: key, authenticating: context)
        guard let combined = box.combined else { stop("Encryption failed") }
        FileHandle.standardOutput.write(combined)
    } else {
        let box = try AES.GCM.SealedBox(combined: data)
        FileHandle.standardOutput.write(try AES.GCM.open(box, using: key, authenticating: context))
    }
} catch { stop("Archive authentication failed") }
