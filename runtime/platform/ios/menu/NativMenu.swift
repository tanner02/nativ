import SwiftUI
import UIKit

private struct MenuChoice: Decodable, Identifiable {
    let value: String
    let title: String
    var id: String { value }
}
private struct MenuRow: Decodable, Identifiable {
    let key: String
    let title: String
    let kind: String
    let value: String
    let help: String
    let enabled: Bool
    let minimum: Double
    let maximum: Double
    let step: Double
    let limit: Int
    let choices: [MenuChoice]
    var id: String { key }
}
private struct MenuSection: Decodable, Identifiable {
    let id: String
    let title: String
    let footer: String
    let rows: [MenuRow]
}
private struct MenuSnapshot: Decodable {
    let version: Int
    let game: String
    let capturing: String
    let message: String
    let sections: [MenuSection]
    static func decode(_ text: UnsafePointer<CChar>?) -> MenuSnapshot? {
        guard let text = text, let data = String(cString: text).data(using: .utf8),
              let snapshot = try? JSONDecoder().decode(Self.self, from: data), snapshot.version == 2 else { return nil }
        return snapshot
    }
}
private final class MenuModel: ObservableObject {
    @Published var snapshot: MenuSnapshot
    @Published var values: [String: String] = [:]
    private var editing: Set<String> = []
    private var pendingUntil: [String: Date] = [:]
    let callback: NativMenuCallback
    let context: UnsafeMutableRawPointer?
    init(_ snapshot: MenuSnapshot, _ callback: @escaping NativMenuCallback, _ context: UnsafeMutableRawPointer?) {
        self.snapshot = snapshot; self.callback = callback; self.context = context
        for row in snapshot.sections.flatMap(\.rows) { values[row.key] = row.value }
    }
    func emit(_ key: String, _ value: String = "") {
        guard !value.utf8.contains(0) else { return }
        key.withCString { k in value.withCString { v in callback(k, v, context) } }
    }
    func commit(_ key: String, _ value: String) {
        values[key] = value; pendingUntil[key] = Date().addingTimeInterval(1); emit(key, value)
    }
    func begin(_ key: String, _ on: Bool) {
        if on { editing.insert(key) }
        else { editing.remove(key); commit(key, values[key] ?? "") }
    }
    private func finishEditing() {
        for key in editing { emit(key, values[key] ?? "") }
        editing.removeAll()
    }
    func resume() { finishEditing(); emit("resume") }
    func quit() { finishEditing(); emit("quit") }
    func update(_ next: MenuSnapshot) {
        for row in next.sections.flatMap(\.rows) {
            if editing.contains(row.key) { continue }
            if let until = pendingUntil[row.key], until > Date() {
                let same = values[row.key] == row.value
                let a = Double(values[row.key] ?? ""), b = Double(row.value)
                if !same && !(a != nil && b != nil && abs(a! - b!) < 0.00001) { continue }
            }
            pendingUntil.removeValue(forKey: row.key); values[row.key] = row.value
        }
        snapshot = next
    }
    func section(_ id: String) -> MenuSection? { snapshot.sections.first { $0.id == id } }
    func row(_ key: String) -> MenuRow? { snapshot.sections.flatMap(\.rows).first { $0.key == key } }
    func string(_ row: MenuRow) -> String { values[row.key] ?? row.value }
    func picker(_ row: MenuRow) -> Binding<String> {
        Binding(get: { let value = self.string(row); return row.choices.contains { $0.value == value } ? value : row.choices.first?.value ?? value }, set: { self.commit(row.key, $0) })
    }
    func toggle(_ row: MenuRow) -> Binding<Bool> {
        Binding(get: { self.string(row) == "1" }, set: { self.commit(row.key, $0 ? "1" : "0") })
    }
    func number(_ row: MenuRow) -> Double {
        let n = Double(string(row)) ?? row.minimum
        return n.isFinite ? min(row.maximum, max(row.minimum, n)) : row.minimum
    }
    func slider(_ row: MenuRow) -> Binding<Double> {
        Binding(get: { self.number(row) }, set: {
            self.values[row.key] = String($0)
            if !self.editing.contains(row.key) { self.commit(row.key, String($0)) }
        })
    }
    func text(_ row: MenuRow) -> Binding<String> {
        Binding(get: { self.string(row) }, set: { var text = String($0.prefix(row.limit)); while text.utf8.count > row.limit { text.removeLast() }; self.values[row.key] = text })
    }
}
private struct SettingRow: View {
    @ObservedObject var model: MenuModel
    let row: MenuRow
    private var formatted: String {
        let value = model.number(row)
        if ["volume", "sharpen", "ssao_strength", "stick_deadzone"].contains(row.key) {
            return String(format: "%.0f%%", value * 100)
        }
        return String(format: "%.2f×", value)
    }
    var body: some View {
        VStack(alignment: .leading, spacing: 7) {
            switch row.kind {
            case "picker":
                Picker(row.title, selection: model.picker(row)) {
                    ForEach(row.choices) { Text($0.title).tag($0.value) }
                }
            case "toggle":
                Toggle(row.title, isOn: model.toggle(row))
            case "slider":
                HStack { Text(row.title); Spacer(); Text(formatted).foregroundColor(.secondary).monospacedDigit() }
                if row.key == "mouse_sens" {
                    Slider(value: Binding(get: { log(model.number(row)) }, set: { model.slider(row).wrappedValue = exp($0) }),
                           in: log(row.minimum)...log(row.maximum), onEditingChanged: { model.begin(row.key, $0) }).accessibilityLabel(row.title)
                } else {
                    Slider(value: model.slider(row), in: row.minimum...row.maximum,
                           onEditingChanged: { model.begin(row.key, $0) }).accessibilityLabel(row.title)
                }
            case "text":
                Text(row.title)
                TextField(row.title, text: model.text(row), onEditingChanged: { model.begin(row.key, $0) },
                          onCommit: { model.commit(row.key, model.string(row)) })
                    .textInputAutocapitalization(.never).disableAutocorrection(true).submitLabel(.done)
            case "binding":
                HStack {
                    Text(row.title); Spacer()
                    Button { model.emit(row.key) } label: {
                        HStack { Text(row.value.isEmpty ? "Unbound" : row.value); Image(systemName: "pencil") }
                    }.buttonStyle(.bordered)
                }
            case "button":
                Button(row.title) { model.emit(row.key) }
            default:
                Text(row.title)
                if !row.value.isEmpty { Text(row.value).foregroundColor(.secondary).textSelection(.enabled) }
            }
            if !row.help.isEmpty { Text(row.help).font(.caption).foregroundColor(.secondary).fixedSize(horizontal: false, vertical: true) }
        }.disabled(!row.enabled || (!model.snapshot.capturing.isEmpty && row.kind != "info"))
    }
}
private struct MenuNotice: View {
    @ObservedObject var model: MenuModel
    var body: some View {
        if !model.snapshot.message.isEmpty {
            Section { Text(model.snapshot.message).foregroundColor(.red) }
        }
        if !model.snapshot.capturing.isEmpty {
            Section {
                Text(model.snapshot.capturing == "keyboard" ? "Press a key…" : "Press a controller button or trigger…")
                Button("Cancel binding") { model.emit("bindings.cancel") }
            }
        }
    }
}
private struct MenuPage: View {
    @ObservedObject var model: MenuModel
    let id: String
    var body: some View {
        Form {
            MenuNotice(model: model)
            if let section = model.section(id) {
                Section {
                    ForEach(section.rows) { SettingRow(model: model, row: $0) }
                } footer: { if !section.footer.isEmpty { Text(section.footer) } }
            }
            if id == "controls" {
                Section("Buttons and reference") {
                    ForEach(["keys", "pad", "reference"], id: \.self) { key in
                        if let section = model.section(key) {
                            NavigationLink(section.title) { MenuPage(model: model, id: key) }
                        }
                    }
                }
            }
        }
        .navigationTitle(model.section(id)?.title ?? "Settings")
        .toolbar { ToolbarItem(placement: .navigationBarTrailing) { Button("Done") { model.resume() } } }
    }
}
private struct NativMenu: View {
    @ObservedObject var model: MenuModel
    @State private var confirmQuit = false
    var body: some View {
        NavigationView {
            Form {
                MenuNotice(model: model)
                Section {
                    Button { model.resume() } label: { Label("Resume game", systemImage: "play.fill").font(.headline) }
                } footer: { Text("Your game is paused while this menu is open.") }
                Section("Quick settings") {
                    ForEach(["render_scale", "frame_gen", "volume"], id: \.self) { key in
                        if let row = model.row(key) { SettingRow(model: model, row: row) }
                    }
                }
                Section("All settings") {
                    ForEach(["display", "game", "controls", "performance", "help"], id: \.self) { key in
                        if let section = model.section(key) {
                            NavigationLink { MenuPage(model: model, id: key) } label: {
                                VStack(alignment: .leading, spacing: 3) {
                                    Text(section.title)
                                    if !section.footer.isEmpty { Text(section.footer).font(.caption).foregroundColor(.secondary) }
                                }
                            }
                        }
                    }
                }
                Section { Button("Quit game", role: .destructive) { confirmQuit = true } }
            }
            .navigationTitle("Nativ")
            .navigationBarTitleDisplayMode(.inline)
            .toolbar { ToolbarItem(placement: .navigationBarTrailing) { Button("Done") { model.resume() } } }
            .confirmationDialog("Quit the game? Unsaved progress will be lost.", isPresented: $confirmQuit, titleVisibility: .visible) {
                Button("Quit game", role: .destructive) { model.quit() }
                Button("Keep playing", role: .cancel) { }
            }
        }.navigationViewStyle(.stack)
        .tint(Color(red: 0.941, green: 0.706, blue: 0.298))
        .interactiveDismissDisabled()
    }
}
private final class MenuHostingController: UIHostingController<NativMenu> {
    let model: MenuModel
    init(model: MenuModel) { self.model = model; super.init(rootView: NativMenu(model: model)) }
    @objc required dynamic init?(coder aDecoder: NSCoder) { fatalError("Not used") }
    override var canBecomeFirstResponder: Bool { model.snapshot.capturing == "keyboard" }
    override func pressesBegan(_ presses: Set<UIPress>, with event: UIPressesEvent?) {
        var handled = false
        for press in presses {
            guard let key = press.key else { continue }
            if model.snapshot.capturing == "keyboard" {
                model.emit("capture.key", String(key.keyCode.rawValue)); handled = true
            } else if key.keyCode == .keyboardEscape {
                if model.snapshot.capturing.isEmpty { model.resume() } else { model.emit("bindings.cancel") }
                handled = true
            } else if key.keyCode == .keyboardF10 { model.resume(); handled = true }
        }
        if !handled { super.pressesBegan(presses, with: event) }
    }
}
private var menuController: MenuHostingController?
@_cdecl("nativ_menu_present")
public func presentMenu(_ controller: UnsafeMutableRawPointer?, _ snapshot: UnsafePointer<CChar>?,
                        _ callback: NativMenuCallback?, _ context: UnsafeMutableRawPointer?) -> Int32 {
    guard Thread.isMainThread, menuController == nil, let controller = controller,
          let state = MenuSnapshot.decode(snapshot), let callback = callback else { return 0 }
    let host = Unmanaged<UIViewController>.fromOpaque(controller).takeUnretainedValue()
    guard host.viewIfLoaded?.window != nil, host.presentedViewController == nil else { return 0 }
    let menu = MenuHostingController(model: MenuModel(state, callback, context))
    menu.modalPresentationStyle = .formSheet; menu.isModalInPresentation = true
    menuController = menu; host.present(menu, animated: true); return 1
}
@_cdecl("nativ_menu_update")
public func updateMenu(_ text: UnsafePointer<CChar>?) {
    guard Thread.isMainThread, let controller = menuController, let next = MenuSnapshot.decode(text) else { return }
    let wasCapturing = controller.model.snapshot.capturing
    controller.model.update(next)
    if next.capturing == "keyboard" && wasCapturing != "keyboard" { controller.becomeFirstResponder() }
    if next.capturing != "keyboard" && wasCapturing == "keyboard" { controller.resignFirstResponder() }
}
@_cdecl("nativ_menu_dismiss")
public func dismissMenu() {
    guard Thread.isMainThread else { return }
    let menu = menuController; menuController = nil; menu?.dismiss(animated: true)
}
