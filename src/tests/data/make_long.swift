// make_long.swift - test videos from Apple's own encoder, on a Mac:  swiftc -O make_long.swift -o make_long && ./make_long out.h264 car|map pictures answers bits whole refresh
// With "low latency" and "long-term references" on, its pictures have the same heads as an iPhone's in CarPlay (car logs, December 2026): some are kept for long, under a place.
// answers: after so many pictures the encoder hears that they have arrived, 0: never; only then does it take them as those that later ones need. whole: each so many pictures a whole one; refresh: each so many a
// picture that needs only one that has arrived. The clips are tests/data/long*.h264; the pictures are drawn here.
import Foundation
import VideoToolbox
import CoreMedia
import CoreVideo
let a = CommandLine.arguments
let W: Int32 = 748, H: Int32 = 856, n = Int(a[3])!, isMap = a[2] == "map", answers = Int(a[4])!, bits = Int(a[5])!, keyAt = Int(a[6])!, refreshAt = Int(a[7])!
var out = Data()
var tokens: [NSNumber] = []
var session: VTCompressionSession?
let spec = [kVTVideoEncoderSpecification_EnableLowLatencyRateControl: true] as CFDictionary
var err = VTCompressionSessionCreate(allocator: nil, width: W, height: H, codecType: kCMVideoCodecType_H264, encoderSpecification: spec, imageBufferAttributes: nil, compressedDataAllocator: nil, outputCallback: nil, refcon: nil, compressionSessionOut: &session)
guard err == 0, let s = session else { print("no session \(err)"); exit(1) }
func set(_ k: CFString, _ v: CFTypeRef) { let e = VTSessionSetProperty(s, key: k, value: v); if e != 0 { FileHandle.standardError.write("\(k): \(e)\n".data(using: .utf8)!) } }
set(kVTCompressionPropertyKey_RealTime, kCFBooleanTrue)
set(kVTCompressionPropertyKey_ProfileLevel, kVTProfileLevel_H264_High_AutoLevel)
set(kVTCompressionPropertyKey_AllowFrameReordering, kCFBooleanFalse)
set(kVTCompressionPropertyKey_H264EntropyMode, kVTH264EntropyMode_CABAC)
set(kVTCompressionPropertyKey_MaxKeyFrameInterval, 100000 as CFNumber)
set(kVTCompressionPropertyKey_AverageBitRate, bits as CFNumber)
set(kVTCompressionPropertyKey_ExpectedFrameRate, 60 as CFNumber)
set(kVTCompressionPropertyKey_EnableLTR, kCFBooleanTrue)
set(kVTCompressionPropertyKey_ReferenceBufferCount, 4 as CFNumber)
VTCompressionSessionPrepareToEncodeFrames(s)
func picture(_ i: Int) -> CVPixelBuffer {
  var b: CVPixelBuffer?
  CVPixelBufferCreate(nil, Int(W), Int(H), kCVPixelFormatType_420YpCbCr8BiPlanarFullRange, [kCVPixelBufferIOSurfacePropertiesKey: [:]] as CFDictionary, &b)
  let p = b!; CVPixelBufferLockBaseAddress(p, [])
  let y = CVPixelBufferGetBaseAddressOfPlane(p, 0)!.assumingMemoryBound(to: UInt8.self), ys = CVPixelBufferGetBytesPerRowOfPlane(p, 0)
  let c = CVPixelBufferGetBaseAddressOfPlane(p, 1)!.assumingMemoryBound(to: UInt8.self), cs = CVPixelBufferGetBytesPerRowOfPlane(p, 1)
  let w = Int(W), h = Int(H)
  for r in 0..<h { for x in 0..<w {
    let v: Int
    if isMap { let inside = x >= 54 && x < 694 && r >= 236 && r < 620; v = !inside ? 0 : ((x + i * 2) / 96 + (r + i) / 96) & 1 == 0 ? 90 + ((x + r) >> 5) : 200 - ((x + i) >> 5) }
    else { v = (((x + 3 * i) / 120) ^ ((r + 2 * i) / 140)) & 1 == 0 ? 60 + ((x + r) >> 5) : 190 - ((r + i) >> 5) }
    y[r * ys + x] = UInt8(v & 255) } }
  for r in 0..<h / 2 { for x in 0..<w / 2 { c[r * cs + 2 * x] = UInt8((128 + ((x + i) / 16 & 3) * 20 - 30) & 255); c[r * cs + 2 * x + 1] = UInt8((128 + ((r + 2 * i) / 16 & 3) * 20 - 30) & 255) } }
  CVPixelBufferUnlockBaseAddress(p, []); return p
}
var came = 0, i = -1
while came < n {
  i += 1
  if i > 20 * n { print("too many are left out"); exit(1) }
  var f: [CFString: Any] = [:]
  if answers > 0 && came % answers == 0 && !tokens.isEmpty { f[kVTEncodeFrameOptionKey_AcknowledgedLTRTokens] = tokens; tokens = [] }
  if keyAt > 0 && came > 0 && came % keyAt == 0 { f[kVTEncodeFrameOptionKey_ForceKeyFrame] = true }
  if refreshAt > 0 && came > 0 && came % refreshAt == 0 { f[kVTEncodeFrameOptionKey_ForceLTRRefresh] = true }
  let done = DispatchSemaphore(value: 0)
  err = VTCompressionSessionEncodeFrame(s, imageBuffer: picture(i), presentationTimeStamp: CMTime(value: CMTimeValue(i), timescale: 60), duration: .invalid, frameProperties: f as CFDictionary, infoFlagsOut: nil) { st, _, sb in
    defer { done.signal() }
    guard st == 0, let sb = sb else { if st != 0 { print("picture \(i): \(st)") }; return }      // left out by the encoder, to keep to its rate: the next one follows the last that came
    came += 1
    if let at = (CMSampleBufferGetSampleAttachmentsArray(sb, createIfNecessary: false) as? [[CFString: Any]])?.first {
      if let t = at[kVTSampleAttachmentKey_RequireLTRAcknowledgementToken] as? NSNumber { tokens.append(t) }
      if at[kCMSampleAttachmentKey_NotSync] == nil, let d = CMSampleBufferGetFormatDescription(sb) {
        for k in 0..<2 { var q: UnsafePointer<UInt8>?, z = 0; CMVideoFormatDescriptionGetH264ParameterSetAtIndex(d, parameterSetIndex: k, parameterSetPointerOut: &q, parameterSetSizeOut: &z, parameterSetCountOut: nil, nalUnitHeaderLengthOut: nil); out.append(contentsOf: [0, 0, 0, 1]); out.append(q!, count: z) }
      }
    }
    var l = 0, q: UnsafeMutablePointer<CChar>?
    let bb = CMSampleBufferGetDataBuffer(sb)!; CMBlockBufferGetDataPointer(bb, atOffset: 0, lengthAtOffsetOut: nil, totalLengthOut: &l, dataPointerOut: &q)
    let d = Data(bytes: q!, count: l); var o = 0
    while o + 4 < l { let k = Int(d[o]) << 24 | Int(d[o+1]) << 16 | Int(d[o+2]) << 8 | Int(d[o+3]); out.append(contentsOf: [0, 0, 0, 1]); out.append(d.subdata(in: o+4..<o+4+k)); o += 4 + k }
  }
  if err != 0 { print("encode \(err)"); exit(1) }
  VTCompressionSessionCompleteFrames(s, untilPresentationTimeStamp: .invalid); done.wait()
}
try! out.write(to: URL(fileURLWithPath: a[1]))
print("\(n) pictures, \(out.count) bytes")
