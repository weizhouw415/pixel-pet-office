import AppKit
import ApplicationServices

// Only emit short, explicit account labels. Skip editors, documents and message lists.
func value(_ item: AXUIElement,_ key: String) -> CFTypeRef? {
    var v: CFTypeRef?
    return AXUIElementCopyAttributeValue(item,key as CFString,&v) == .success ? v : nil
}
let seats = ["WorkBuddy":6,"Gemini":7,"Kimi":8,"QwenWorkCN":9,"DoubaoWork":10,"Claude":1,"Claude Workbench":1]
let bundled=Bundle.main.bundleIdentifier=="local.pixel-office.usage"
let output=FileManager.default.homeDirectoryForCurrentUser.appendingPathComponent("Library/Application Support/PixelPetStation/runtime/label-result")
var lines=[String]()
func emit(_ line:String) {if bundled {lines.append(line)} else {print(line)}}
func finish(_ status:String) {
    if bundled {
        umask(0o077)
        try? ([status]+lines).joined(separator:"\n").write(to:output,atomically:true,encoding:.utf8)
    }
}
if !AXIsProcessTrusted() {finish("permission");exit(77)}
for app in NSWorkspace.shared.runningApplications {
    guard let file=app.bundleURL?.deletingPathExtension().lastPathComponent,let seat=seats[file] else {continue}
    let root=AXUIElementCreateApplication(app.processIdentifier)
    AXUIElementSetMessagingTimeout(root,0.12)
    var queue = (value(root,"AXWindows") as? [AXUIElement]) ?? []
    if seat==8 {
        var nodes=queue
        var budget=600
        while let node=nodes.popLast(),budget>0 {
            budget-=1
            guard let role=value(node,"AXRole") as? String else {continue}
            if ["AXTextArea","AXTextField","AXDocument","AXTable","AXList","AXOutline"].contains(role){continue}
            let kids=value(node,"AXChildren") as? [AXUIElement] ?? []
            if role=="AXGroup" && (3...10).contains(kids.count) {
                var parts=[String]()
                for kid in kids {
                    for key in ["AXValue","AXDescription","AXTitle"] {
                        guard let s=value(kid,key) as? String,s.count<48 else {continue}
                        if s.contains("用量进度") || s.contains("总使用量") || s=="查看明细" || s.hasSuffix("后重置") || s.hasSuffix("%") {
                            parts.append(s);break
                        }
                    }
                }
                let row=parts.joined(separator:" ")
                if row.contains("总使用量") && row.contains("查看明细") && row.contains("后重置") {
                    emit("8 KimiLimits "+row);break
                }
            }
            nodes.append(contentsOf:kids.prefix(100))
        }
        continue
    }
    if seat==7 {
        // Restrict usage parsing to Settings > Usage limits, ignoring chat windows.
        for window in queue where (value(window,"AXTitle") as? String) == "用量限额" {
            var fields=[String]()
            var nodes=[window]
            var limit=200
            while let node=nodes.popLast(),limit>0 {
                limit-=1
                if let role=value(node,"AXRole") as? String,["AXList","AXTextField","AXTextArea"].contains(role) {continue}
                for key in ["AXValue","AXDescription","AXTitle"] {
                    if let s=value(node,key) as? String,s.count<240,
                        ["已使用","重置时间","每周限额","更新时间","当前用量","剩余点数"].contains(where:s.contains) {
                        if fields.last != s {fields.append(s)}
                        break
                    }
                }
                if let children=value(node,"AXChildren") as? [AXUIElement] {nodes.append(contentsOf:children.reversed())}
            }
            let summary=fields.joined(separator:" ").components(separatedBy:.whitespacesAndNewlines).joined(separator:" ")
            if summary.contains("每周限额") {emit("7 GeminiLimits "+summary)}
        }
        continue
    }
    if let focus=value(root,"AXFocusedUIElement"), CFGetTypeID(focus)==AXUIElementGetTypeID() {
        let item=focus as! AXUIElement
        if value(item,"AXRole") as? String == "AXMenu" { queue.append(item) }
    }
    var count=0
    while let element=queue.popLast(), count<550 {
        count+=1
        guard let role=value(element,"AXRole") as? String else {continue}
        if ["AXTextArea","AXTextField","AXDocument","AXTable","AXList","AXOutline"].contains(role){continue}
        if (seat==6 || seat==9) && role=="AXMenu" {
            // In WorkBuddy, the label and the number are separate children of the same button.
            for child in (value(element,"AXChildren") as? [AXUIElement]) ?? [] {
                guard ["AXButton","AXMenuItem","AXGroup"].contains(value(child,"AXRole") as? String ?? "") else {continue}
                let parts=((value(child,"AXChildren") as? [AXUIElement]) ?? []).prefix(2)
                let pair=parts.compactMap { value($0,"AXValue") as? String }
                if pair.count==2 && pair[0]=="积分余额" && pair[1].range(of:#"^[0-9,.]+$"#,options:.regularExpression) != nil {
                    emit("\(seat) 积分余额 "+pair[1])
                }
            }
        }
        if ["AXButton","AXMenuItem","AXStaticText","AXMenuButton","AXProgressIndicator"].contains(role){
            for key in (role=="AXStaticText" ? ["AXValue"] : ["AXTitle","AXDescription"]) {
                guard let s=value(element,key) as? String,s.count<64 else {continue}
                if seat==6 && role != "AXButton" {continue}
                guard
                      s.range(of:#"^(可用积分|剩余积分|积分余额|积分|可用额度|剩余额度|5\s*小时|本周|周额度|当前周期|Credits|Weekly|5h|Pro|Flash)\s*[:：]?\s*(剩余|可用|Remaining)?\s*[\d,.]+\s*(%|积分|分|点|credits)?(\s*刷新\s*购买积分)?$"#,options:[.regularExpression,.caseInsensitive]) != nil else {continue}
                emit("\(seat) \(s)")
            }
        }
        if let children=value(element,"AXChildren") as? [AXUIElement] {queue.append(contentsOf:children.prefix(100))}
    }
}

finish("ok")
