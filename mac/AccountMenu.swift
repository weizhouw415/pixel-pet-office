import Foundation

// Keep the selection and interaction policy independently testable. Only the
// native adapter in SeatLabels can actually invoke an accessibility action.
protocol AccountNode: Hashable {
    var role: String { get }
    var children: [Self] { get }
    var parent: Self? { get }
    func string(_ key: String) -> String?
    func flag(_ key: String) -> Bool
    func press() -> Bool
}

extension AccountNode {
    func named(_ name: String) -> Bool {
        ["AXTitle", "AXDescription", "AXValue"].contains { string($0) == name }
    }
}

struct AccountMenu<Node: AccountNode> {
    let seat: Int
    let windows: () -> [Node]
    let background: () -> Bool
    var pause: (TimeInterval) -> Void = Thread.sleep(forTimeInterval:)

    private struct View {
        var toggles = [Node]()
        var busy = false
        var amount: String?
        var refresh: Node?
    }

    private func profile(_ node: Node) -> Bool {
        guard node.role == "AXPopUpButton" ||
              (node.role == "AXButton" && node.string("AXHasPopup") == "menu") else { return false }
        if seat == 9 { return node.named("账号菜单") }
        // WorkBuddy uses the user's nickname. Match the avatar and adjacent
        // notifications control instead of depending on a particular name.
        guard seat == 6, let group = node.parent, group.role == "AXGroup" else { return false }
        let icons = node.children.map { $0.role }
        let siblings = group.children
        return icons.contains("AXImage") && icons.contains("AXStaticText") &&
            siblings.count <= 12 && siblings.contains { $0.role == "AXButton" && $0.named("消息中心") }
    }

    private func scan() -> View {
        var view = View()
        var queue = windows()
        var seen = Set<Node>()
        var index = 0
        while index < queue.count && index < 750 {
            let item = queue[index]
            index += 1
            guard seen.insert(item).inserted else { continue }
            let role = item.role
            switch role {
            case "AXApplication", "AXMenuBar", "AXTextArea", "AXTextField", "AXDocument",
                 "AXTable", "AXList", "AXOutline", "AXStaticText", "AXImage", "AXLink":
                continue
            case "AXSheet", "AXDialog":
                view.busy = true
                continue
            case "AXWindow":
                if item.flag("AXModal") { view.busy = true }
            case "AXMenu":
                view.busy = true
                for row in item.children where ["AXButton","AXMenuItem","AXGroup"].contains(row.role) {
                    let fields = row.children
                    if fields.count >= 2 && fields[0].named("积分余额"),
                       let amount = fields[1].string("AXValue"),
                       amount.range(of: #"^[0-9,.]{1,20}$"#, options: .regularExpression) != nil {
                        view.amount = amount
                    } else {
                        for key in ["AXTitle","AXDescription","AXValue"] {
                            guard let text = row.string(key), text.count < 64,
                                  text.range(of: #"^积分余额\s*[0-9,.]+(\s*刷新\s*购买积分)?$"#,
                                             options: .regularExpression) != nil else { continue }
                            view.amount = String(text.filter { "0123456789,.".contains($0) })
                        }
                    }
                    if view.amount != nil {
                        view.refresh = fields.first { $0.role == "AXButton" && $0.named("刷新") }
                        return view
                    }
                }
                continue
            case "AXButton", "AXPopUpButton":
                if profile(item) {
                    view.toggles.append(item)
                    if item.flag("AXExpanded") { view.busy = true }
                }
            default: break
            }
            queue.append(contentsOf: item.children.prefix(80))
        }
        if index < queue.count { view.busy = true }
        return view
    }

    func read(automatic: Bool) -> String? {
        let view = scan()
        guard view.amount == nil, automatic, !view.busy, view.toggles.count == 1,
              let button = view.toggles.first, !button.flag("AXExpanded"),
              profile(button), background(), button.press() else { return view.amount }
        // Only toggle a menu we opened, while it is still displayed. Never
        // synthesize Escape or click outside the target application.
        defer {
            if background(), profile(button), button.flag("AXExpanded") || scan().amount != nil,
               background() { _ = button.press() }
        }
        for _ in 0..<5 {
            pause(0.25)
            guard background() else { return nil }
            let menu = scan()
            guard menu.amount != nil else { continue }
            if seat == 6, let refresh = menu.refresh {
                guard background(), refresh.press() else { return nil }
            }
            pause(1)
            return scan().amount
        }
        return nil
    }
}
