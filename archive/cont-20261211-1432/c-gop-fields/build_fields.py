import csv,pathlib
R=[
# id,status,line_or_source,consumer,criterion,hard_stop
("gop_present","collected-conflated","GOP WxH... | GOP absent","DarwinBoot ReadBootVideo;XNU console;D1","present=LocateProtocol成功且Gop/Mode/Info非空;absent不可区分NOT_FOUND/其它错误/空指针","真NOT_FOUND:Video全零,启动可继续但控制台+显示停;其它错误:DarwinBoot Fail整次启动停;探针absent只能判UNKNOWN"),
("width","collected","GOP %ux%u (Info.H)","BootVideo Video[3];D1 startHardware","大于0;D1另须<=16384;2880只是候选几何不是合格门","0=COMPROMISED_DATA整次Fail;>16384过BootVideo但D1 startHardware停"),
("height","collected","GOP %ux%u (Info.V)","BootVideo Video[4];D1;splash回收","大于0;rowBytes*height不溢出;D1<=16384","0/溢出=整次Fail;>16384 D1停"),
("stride_px","collected","stride_px=%u PixelsPerScanLine","BootVideo rowBytes=stride*4;D1精确映射","stride>=width(可有填充,不得假设=width)","<width=COMPROMISED_DATA整次Fail"),
("pixel_format","collected","format=%u[ BltOnly]","BootVideo硬门;D1假定BGRX8888不自查","恰1=PixelBlueGreenRedReserved8BitPerColor(0 RGB/2 BitMask/3 BltOnly/>=4非法枚举)","非1=EFI_UNSUPPORTED,调用方goto Fail整次启动停(不是降级无显示)"),
("fb_base","collected","GOP fb_base=0x%X(小写hex)","BootVideo Video[0];DarwinEnter;D1 provider物理址","非0;4字节对齐;base+fb_bytes不溢出;不预设0xB8000000","0/不对齐/溢出=整次Fail"),
("fb_bytes","collected","fb_bytes=%U FrameBufferSize","BootVideo容量门;E3/E6 framebuffer","fb_bytes>=stride*4*height(可更大;D1 provider须裁到精确rowBytes*height,不得给整个splash)","不足=整次Fail;provider给大区=D1映射精确相等门停"),
("memory_map_cover","adjacent-collected","M type/start/pages/attr 全图","splash尾回收;FB复用保护对账","离线查含[base,base+rowBytes*height)的描述符type/attr;回收只认EfiReservedMemoryType","缺/不含:尾回收return 0(不挡启动);FB落可回收区则复用保护未证,不得宣称安全"),
("fdt_reserved_splash","adjacent-collected","FDT rsv-node/rsv reg/label/flag","DarwinReleaseOutsideSplashTail","splash名或label=cont_splash_region且reg全含FB;保留max(FB,24MiB)","不含/无FDT:只停尾回收,不挡BootVideo/D1"),
("firmware_rev","adjacent-collected","firmware_rev+config_tables","证据分账","只作固件标识线索,不证原厂/自制FD","单靠它不能定账,须配external_meta"),
("collection_meta","adjacent-external","解析器--collection-environment/--image-sha256/--time","F9证据门","明标原厂ABL/自制FD(SimpleFbDxe)/QEMU+探针镜像哈希+时间;两GOP不是同一对象","缺=证据不可入正式账(值再齐也不算真机定案)"),
("gop_selection","missing-hard","探针只LocateProtocol第一例","DarwinBoot先ConsoleOutHandle HandleProtocol,失败才Locate","证探针例=启动链所选例(句柄数1,或两路字段/实例一致)","未证:多GOP时探针全绿也可能测错对象,启动层不得判过"),
("locate_status_reason","missing-hard","absent吞status与空指针","ReadBootVideo错误分流","分别记Handle/Locate status原值+Gop/Mode/Info空否","absent时分不清无显示继续 vs 整次Fail,停在定性"),
("size_of_info","missing-hard","Mode.SizeOfInfo探针结构有/不打印","BootVideo首门","SizeOfInfo>=36(sizeof EFI_GRAPHICS_OUTPUT_MODE_INFORMATION)","<36=COMPROMISED_DATA整次Fail;探针现状此格永远UNKNOWN"),
("panel_lit_backlight","missing-hard-non-gop","GOP无此字段;外部观测/另批","D1 announcePoweredByFirmware假定固件点亮,PM仅逻辑两态","ABL已点亮且背光/面板供电在交接后保持(观测实据,不猜轨/总线)","软件全绿仍黑屏;停在可见桌面"),
("fb_write_visible","missing-hard-write","探针只读不写FB","XNU console;D1 CPU拷贝","另批批准的最小FB写确有上屏(格式/stride与实屏一致)","未验:基址可能是影子/未扫出缓冲,停在可见性;本清单不授权写"),
("persistence_exitbs","missing-hard-runtime","探针时点之外","DarwinEnter;XNU;D1每次swap重读PE_console复核","ExitBootServices后FB仍扫出/不被回收复用/几何不变","停在内核控制台与D1;探针快照不证"),
("arm_io_node","missing-hard-non-gop","ADT侧,非探针GOP","D1 late probe nub挂/arm-io","yudi ADT有/arm-io","缺=late probe fail-closed,桌面驱动停(不挡BootVideo)"),
("pixel_masks","missing-conditional","Info.Masks[4]结构有/不打印","现行BootVideo无消费(格式2直接拒);裁定诊断","仅format=2时记R/G/B/Reserved原值;不得据此自行放宽BGR门","format=2已整次Fail;缺masks停在是否另案改消费方的裁定材料"),
("mode_index_max","missing-conditional","Mode.Mode/MaxMode不打印","现行链只用当前模式,无SetMode","当前模式不合格时才需;MaxMode为最大下标语义须原值","当前合格则不挡;不合格且缺=不知有无替代模式"),
("querymode_inventory","missing-conditional","QueryMode未调(函数指针在结构)","替代模式裁定","逐模式宽高/stride/格式/masks/SizeOfInfo;QueryMode是协议调用须批文列明,SetMode是改状态另批","当前合格不挡;不合格缺=停在替代路线;有BGR模式也不自动授权SetMode"),
("info_version","missing-conditional","Info.Version不打印","无消费方查它","诊断原值(规范0);不设合格门","不挡任何步;只影响固件异常诊断"),
("visible_orientation","missing-conditional","GOP无rotate字段;外部观测","D1要v_rotate=0(loader Video[6]不带rotate)","实屏方向与宽高一致、无需旋转","不挡启动/驱动启动;方向错停在可用性,首版无旋转消费方"),
("refresh_hz","no-hard-consumer","GOP无刷新率","D1 vsync boot-arg/派生timing","缺=timing默认60且vsync tick关(render server自有1/60);给值须真面板实据且<=240,不借他机","不挡进桌面;只影响vsync节律/流畅度"),
("real_edid","no-hard-consumer","UEFI EDID协议未探","D1自合成256B EDID(派生timing+容器UUID)","首版不需真EDID;合成件不得冒充面板实测","不挡;触控容器ID走合成UUID"),
("dot_pitch_physical","no-hard-consumer","无","D1 DisplayAttributes/EDID物理尺寸","无则不发布物理尺寸;不借sheng 294","不挡;默认缩放可能非2x"),
("panel_model","no-hard-consumer","无(m80/m11a候选未证)","首版GOP CPU路径无消费","原生DPU/背光另案才需","不挡GOP首版;挡原生显示/背光驱动定案"),
("color_gamma","no-hard-consumer","无","D1合成sRGB/8bit SDR","首版不需实测色域","不挡;颜色准确度未验证"),
("vblank_doublebuffer","no-hard-consumer","GOP无vblank","D1单层全屏CPU拷贝+定时tick","首版不需","不挡;撕裂/流畅度未预判"),
]
p=pathlib.Path.home()/"workspace/yudi-prep/cont-20261211-1432/c-gop-fields/fields.tsv"
with p.open("w",newline="") as f:
 w=csv.writer(f,delimiter="\t"); w.writerow(["id","status","line_or_source","consumer","criterion","hard_stop"]); w.writerows(R)
print(len(R))
