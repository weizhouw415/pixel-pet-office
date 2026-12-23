import AppKit

// Read only the extra graphemes needed by this page. A 16 x 16, 2 bpp tile
// fits in a single authenticated BLE frame. No font files leave the Mac.
func raster(_ text: String) -> String? {
    guard text.count == 1, text.utf8.count <= 64,
          let rep = NSBitmapImageRep(bitmapDataPlanes:nil, pixelsWide:16, pixelsHigh:16,
            bitsPerSample:8, samplesPerPixel:4, hasAlpha:true, isPlanar:false,
            colorSpaceName:.deviceRGB, bytesPerRow:64, bitsPerPixel:32),
          let context = NSGraphicsContext(bitmapImageRep:rep) else {return nil}
    NSGraphicsContext.saveGraphicsState()
    defer { NSGraphicsContext.restoreGraphicsState() }
    NSGraphicsContext.current = context
    context.cgContext.clear(CGRect(x:0,y:0,width:16,height:16))
    let emoji = text.unicodeScalars.contains { $0.properties.isEmojiPresentation || $0.value == 0xfe0f }
    let attrs:[NSAttributedString.Key:Any] = [.font:NSFont.systemFont(ofSize:emoji ? 12 : 14),.foregroundColor:NSColor.white]
    let glyph = text as NSString
    let size = glyph.size(withAttributes:attrs)
    glyph.draw(at:NSPoint(x:0,y:floor((16-size.height)/2)),withAttributes:attrs)
    context.flushGraphics()
    var bytes = [UInt8(min(16,max(4,ceil(size.width))))] + [UInt8](repeating:0,count:64)
    guard let pixels=rep.bitmapData else {return nil}
    for i in 0..<256 {
        let alpha = Int(pixels[4*i+3])
        var level = (alpha*3+127)/255
        if emoji && alpha>80 {
            // Preserve contrast inside a colour emoji when reduced to one ink.
            let light=(Int(pixels[4*i])*3+Int(pixels[4*i+1])*6+Int(pixels[4*i+2]))/10
            level = min(3,(light+38)/75)
        }
        bytes[1+i/4] |= UInt8(level << (6-2*(i%4)))
    }
    return bytes.dropFirst().contains(where:{$0 != 0}) ? Data(bytes).base64EncodedString() : nil
}
if let input=try? JSONDecoder().decode([String].self,from:FileHandle.standardInput.readDataToEndOfFile()) {
    var result = [String:String]()
    for s in input.prefix(48) {
        if let data = raster(s) {result[s]=data}
    }
    FileHandle.standardOutput.write(try JSONEncoder().encode(result))
}
