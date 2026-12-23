import AppKit
import ApplicationServices

// Only emit short, explicit account labels. Skip editors, documents and message lists.
func value(_ item: AXUIElement,_ key: String) -> CFTypeRef? {
    var v: CFTypeRef?
    return AXUIElementCopyAttributeValue(item,key as CFString,&v) == .success ? v : nil
}
let seats = ["WorkBuddy":6,"Gemini":7,"Kimi":8,"QwenWorkCN":9,"DoubaoWork":10,"Claude":1]
if !AXIsProcessTrusted() {exit(0)}
for app in NSWorkspace.shared.runningApplications {
    guard let file=app.bundleURL?.deletingPathExtension().lastPathComponent,let seat=seats[file] else {continue}
    let root=AXUIElementCreateApplication(app.processIdentifier)
    AXUIElementSetMessagingTimeout(root,0.12)
    var queue = (value(root,"AXWindows") as? [AXUIElement]) ?? []
    var count=0
    while let element=queue.popLast(), count<550 {
        count+=1
        guard let role=value(element,"AXRole") as? String else {continue}
        if ["AXTextArea","AXTextField","AXDocument","AXTable","AXList","AXOutline"].contains(role){continue}
        if ["AXButton","AXStaticText","AXMenuButton","AXProgressIndicator"].contains(role){
            for key in (role=="AXStaticText" ? ["AXValue"] : ["AXTitle","AXDescription"]) {
                guard let s=value(element,key) as? String,s.count<64,
                      s.range(of:#"^(可用积分|剩余积分|积分余额|积分|可用额度|剩余额度|5\s*小时|本周|周额度|当前周期|Credits|Weekly|5h|Pro|Flash)\s*[:：]?\s*(剩余|可用|Remaining)?\s*[\d,.]+\s*(%|积分|分|点|credits)?$"#,options:[.regularExpression,.caseInsensitive]) != nil else {continue}
                print("\(seat) \(s)")
            }
        }
        if let children=value(element,"AXChildren") as? [AXUIElement] {queue.append(contentsOf:children.prefix(100))}
    }
}
