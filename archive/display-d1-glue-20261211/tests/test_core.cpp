// Self-written host tests for YudiD1Core only. No upstream test or script run.
#include "../src/YudiD1Core.h"
#include <cstdio>
using namespace yudi_d1;
static int ran, passed;
#define T(name, expr) do { ++ran; if (expr) ++passed; \
    else std::printf("FAIL %s\n", name); } while (0)
int main() {
    Video v; v.base=0x1000000; v.width=2880; v.height=1800; v.depth=32;
    v.rowBytes=2880*4; v.display=1; uint64_t bytes=0;
    T("yudi geometry ok", validateVideo(v,&bytes)==VideoError::Ok);
    T("exact bytes", bytes==uint64_t(2880)*4*1800);
    Video x=v; x.base=0; T("no base", validateVideo(x,nullptr)==VideoError::NoBase);
    x=v; x.width=0; T("bad dims", validateVideo(x,nullptr)==VideoError::BadDimensions);
    x=v; x.depth=24; T("depth", validateVideo(x,nullptr)==VideoError::BadDepth);
    x=v; x.rotate=1; T("rotated", validateVideo(x,nullptr)==VideoError::Rotated);
    x=v; x.width=16385; x.rowBytes=16385ull*4;
    T("too large", validateVideo(x,nullptr)==VideoError::TooLarge);
    x=v; x.rowBytes=2880*4-1; T("short row", validateVideo(x,nullptr)==VideoError::ShortRow);
    x=v; x.rowBytes=UINT64_MAX/2; T("overflow", validateVideo(x,nullptr)==VideoError::Overflow);
    x=v; x.rowBytes=12000; T("padded row ok", validateVideo(x,&bytes)==VideoError::Ok && bytes==12000ull*1800);
    T("mapping exact", mappingMatches(v,v.base,2880ull*4*1800,0xdead000,2880,1800));
    T("larger splash refused", !mappingMatches(v,v.base,45ull<<20,0xdead000,2880,1800));
    T("wrong phys refused", !mappingMatches(v,v.base+4096,2880ull*4*1800,0xdead000,2880,1800));
    T("null virt refused", !mappingMatches(v,v.base,2880ull*4*1800,0,2880,1800));
    T("wrong dims refused", !mappingMatches(v,v.base,2880ull*4*1800,1,1920,1800));

    CpuConfig c; c.phase=4;c.gop=c.reg=c.pm=c.validate=c.transfer=c.cpuPresent=1;
    T("cpu config ok", cpuOnlyConfigValid(c));
    CpuConfig d=c; d.cpuPresent=0; d.retire=1; T("retire alt ok", cpuOnlyConfigValid(d));
    d=c; d.fbGpu=1; T("gpu refused", !cpuOnlyConfigValid(d));
    d=c; d.dpuScanout=2; T("dpu refused", !cpuOnlyConfigValid(d));
    d=c; d.pm=0; T("missing pm refused", !cpuOnlyConfigValid(d));
    d=c; d.phase=3; T("phase3 refused", !cpuOnlyConfigValid(d));
    d=c; d.vsyncHz=241; T("vsync>240 refused", !cpuOnlyConfigValid(d));
    d=c; d.cpuPresent=0; T("no retire/cpu refused", !cpuOnlyConfigValid(d));

    SurfaceGeometry g;
    T("surface geom", defaultSurfaceGeometry(2880,1800,&g) && g.stride==11520 &&
      g.bytes==((11520ull*1800+4095)&~4095ull));
    T("surface align128", defaultSurfaceGeometry(100,10,&g) && g.stride==512);
    T("surface zero refused", !defaultSurfaceGeometry(0,10,&g));
    T("surface huge refused", !defaultSurfaceGeometry(16385,10,&g));

    Observations o;
    T("prepare fail-closed", !prepareScanout(o) && o.prepareRefusals==1);
    T("arm exact", armScanout(o,v,v.base,2880ull*4*1800,0xdead000,2880,1800));
    T("prepare after arm", prepareScanout(o));
    T("bad rearm disarms", !armScanout(o,v,v.base,1,1,2880,1800) && !o.scanoutArmed);
    observePm(o,3,0,1); observePm(o,1,-1,0);
    T("pm counters", o.pmCalls==2 && o.pmCallbacks==1 && o.pmStatus==-1);
    observeValidation(o,true,0); observeValidation(o,false,7);
    T("validation counters", o.accepted==1 && o.rejected==1 && o.swapStage[0]==1 && o.lastValidationReason==7);
    observeSwapStage(o,9); T("swap stage oob ignored", o.swapStage[0]+o.swapStage[1]+o.swapStage[2]==1);
    observeRejectedSurface(o,1,2,3,4,5,6,7);
    T("rejected surface", o.rejectedSurface[6]==7 && o.rejectedSurface[2]==3);
    observeFrame(o,1,42); T("frame", o.frameKind[1]==1 && o.frameLitLast==42);
    uint32_t col[4]={1,2,3,4}; uint64_t cnt[4]={5,6,7,8};
    observeFrameColors(o,col,cnt,9); observeFrameColors(o,nullptr,cnt,9);
    T("colors+null", o.frameColorCalls==1 && o.frameCountsLast[3]==8);
    observeTransfer(o,0,100); observeTransfer(o,-1,0);
    T("transfer", o.transferCalls==2 && o.swapStage[2]==1 && o.transferBytesSum==100);
    observeCopyTiming(o,50,10); observeCopyTiming(o,30,10);
    T("copy timing", o.copyTicksMax==50 && o.copyTicksSum==80);
    observeVsync(o,1,60); observeVsync(o,99,60);
    T("vsync", o.vsyncEvents[1]==1 && o.vsyncOutOfRange==1);
    T("saturating", saturatingAdd(UINT64_MAX-1,5)==UINT64_MAX);
    std::printf("core: ran %d passed %d\n", ran, passed);
    return ran==passed?0:1;
}
