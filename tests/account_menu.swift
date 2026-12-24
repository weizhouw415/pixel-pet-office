// swiftc mac/AccountMenu.swift tests/account_menu.swift -o /tmp/menu-test && /tmp/menu-test
import Foundation

private final class Fixture: AccountNode {
    let role: String
    var children: [Fixture]
    weak var parent: Fixture?
    let text: String
    var expanded = false
    var presses = 0
    var action: () -> Void = {}
    init(_ role: String, _ text: String = "", _ children: [Fixture] = []) {
        self.role = "AX" + role
        self.text = text
        self.children = children
        for child in children { child.parent = self }
    }
    func press() -> Bool { presses += 1; action(); return true }
    func flag(_ key: String) -> Bool { key == "AXExpanded" && expanded }
    func string(_ key: String) -> String? { key == "AXValue" ? text : nil }
    func hash(into hasher: inout Hasher) { hasher.combine(ObjectIdentifier(self)) }
    static func == (a: Fixture, b: Fixture) -> Bool { a === b }
}

@main
struct Tests {
    static func main() {
        let refresh = Fixture("Button","刷新"), buy = Fixture("Button","购买积分")
        let number = Fixture("StaticText","25.50")
        let row = Fixture("Button","",[Fixture("StaticText","积分余额"),number,refresh,buy])
        let panel = Fixture("Menu","",[row])
        let user = Fixture("PopUpButton","",[Fixture("Image"),Fixture("StaticText","昵称")])
        let sidebar = Fixture("Group","",[user,Fixture("Button","消息中心")])
        let window = Fixture("Window","",[sidebar])
        var background = true
        let wb = AccountMenu(seat:6,windows:{[window]},background:{background},pause:{_ in})
        user.action = {
            user.expanded.toggle()
            window.children = user.expanded ? [sidebar,panel] : [sidebar]
        }
        refresh.action = { row.children[1] = Fixture("StaticText","10.00") }
        precondition(wb.read(automatic:false) == nil && user.presses == 0)
        background = false
        precondition(wb.read(automatic:true) == nil && user.presses == 0)
        background = true
        precondition(wb.read(automatic:true) == "10.00" && user.presses == 2 && !user.expanded)
        precondition(refresh.presses == 1 && row.presses == 0 && buy.presses == 0)
        window.children = [sidebar,panel]
        precondition(wb.read(automatic:true) == "10.00" && user.presses == 2 && refresh.presses == 1)
        window.children = [sidebar,Fixture("Menu")]
        precondition(wb.read(automatic:true) == nil && user.presses == 2)
        window.children = [sidebar]
        sidebar.children.removeLast()
        precondition(wb.read(automatic:true) == nil && user.presses == 2)
        let profile = Fixture("PopUpButton","账号菜单")
        let qPanel = Fixture("Menu","",[Fixture("MenuItem","积分余额 2,100.00")])
        let qWindow = Fixture("Window","",[profile])
        profile.action = {
            profile.expanded.toggle()
            qWindow.children = profile.expanded ? [profile,qPanel] : [profile]
        }
        var qwen = AccountMenu(seat:9,windows:{[qWindow]},background:{background},pause:{_ in})
        precondition(qwen.read(automatic:true) == "2,100.00" && profile.presses == 2 && !profile.expanded)
        qWindow.children.append(Fixture("PopUpButton","账号菜单"))
        precondition(qwen.read(automatic:true) == nil && profile.presses == 2)
        qWindow.children = [Fixture("TextArea","",[profile])]
        precondition(qwen.read(automatic:true) == nil && profile.presses == 2)
        qWindow.children = [profile]
        qwen.pause = {_ in background = false}
        precondition(qwen.read(automatic:true) == nil && profile.presses == 3)
        print("Account menu fixtures passed")
    }
}
