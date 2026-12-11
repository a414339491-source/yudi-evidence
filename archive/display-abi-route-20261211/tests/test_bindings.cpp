#include "../src/YudiDisplayBindings.h"
#include <type_traits>
#include <cstdio>
int main(){
 int n=0,f=0; auto ck=[&](bool c){n++; if(!c)f++;};
 using namespace yudi_display_abi;
 ck(kBindingsTotal==20); ck(kBindingsDeclared==16); ck(kLegacyBodyDeclared==0);
 ck(kBindingsSupplied==0); ck(kOffsetsSupplied==0); ck(kKernelTargetsSupplied==0);
 ck(!kAbiGateOpen);
 ck(std::is_same_v<decltype(&native_legacy_surface_width), uint64_t(*)(OSObject*)>);
 ck(std::is_same_v<decltype(&native_legacy_surface_format), uint32_t(*)(OSObject*)>);
 ck(std::is_same_v<decltype(&native_legacy_set_refresh_properties), bool(*)(void*)>);
 ck(std::is_same_v<decltype(&native_legacy_hotplug_notify), void(*)(void*,uint64_t)>);
 ck(std::is_same_v<decltype(&native_legacy_ioav_timing), OSObject*(*)(const void*,uint32_t,uint32_t)>);
 ck(sizeof(YudiIOReturn)==4); ck(sizeof(uint64_t)==8);
 std::printf("bindings host tests %d/%d\n", n-f, n); return f?1:0;
}
