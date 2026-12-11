// Host syntax-check stubs ONLY. These are not XNU/IOKit headers, prove
// nothing about real signatures, and must never be used in a kernel build.
#pragma once
#include <stdint.h>
#include <stddef.h>
using IOReturn=int32_t; using kern_return_t=int; using task_t=void*;
using SInt32=int32_t; static const IOReturn kIOReturnSuccess=0;
struct OSObject{void release() const {} OSObject* metaCast(const char*){return this;}};
struct OSArray:OSObject{static OSArray* withCapacity(unsigned){return nullptr;}
 static OSArray* withObjects(const OSObject**,unsigned){return nullptr;}
 bool setObject(OSObject*){return true;}};
struct OSDictionary:OSObject{static OSDictionary* withCapacity(unsigned){return nullptr;}
 bool setObject(const char*,OSObject*){return true;}};
struct OSString:OSObject{static OSString* withCString(const char*){return nullptr;}};
struct OSData:OSObject{static OSData* withBytes(const void*,unsigned){return nullptr;}};
struct OSNumber:OSObject{static OSNumber* withNumber(uint64_t,unsigned){return nullptr;}};
struct IOMemoryDescriptor:OSObject{uint64_t getLength(){return 0;}};
struct IOMemoryMap:OSObject{uint64_t getPhysicalAddress(){return 0;}
 uint64_t getLength(){return 0;} uint64_t getVirtualAddress(){return 0;}};
struct IODeviceMemory:OSObject{static IODeviceMemory* withRange(uint64_t,uint64_t){return nullptr;}};
struct Plane{}; static Plane* gIODTPlane=nullptr;
static const char* gIONameMatchKey="IONameMatch";
struct IORegistryEntry:OSObject{bool setProperty(const char*,OSObject*){return true;}
 void setName(const char*,Plane*){} bool attachToParent(IORegistryEntry*,Plane*){return true;}
 void detachFromParent(IORegistryEntry*,Plane*){}
 static IORegistryEntry* fromPath(const char*,Plane*){return nullptr;}};
struct IOService:IORegistryEntry{bool init(){return true;} void setDeviceMemory(OSArray*){}
 void setName(const char*){} using IORegistryEntry::setName;
 bool attach(IOService*){return true;} bool start(IOService*){return true;}
 void stop(IOService*){} void detach(IOService*){}
 IOService* probe(IOService*,SInt32*){return this;}
 static IOService* getResourceService(){return nullptr;}
 static IOService* waitForMatchingService(OSDictionary*,uint64_t){return nullptr;}};
struct IOUserClient:IOService{};
struct OSMetaClass{static void* preModLoad(const char*){return nullptr;}
 static int postModLoad(void*){return 0;}};
template<class T> void OSSafeReleaseNULL(T*&p){if(p)p->release();p=nullptr;}
struct PE_Video{uint64_t v_baseAddr=0; uint64_t v_rowBytes=0;
 unsigned v_width=0,v_height=0,v_depth=0,v_rotate=0,v_display=0;};
static inline int PE_current_console(PE_Video*){return 1;}
static inline bool PE_parse_boot_argn(const char*,void*,int){return false;}
__attribute__((noreturn,format(printf,1,2))) void panic(const char*,...);
struct kmod_info_t{char name[64];};
