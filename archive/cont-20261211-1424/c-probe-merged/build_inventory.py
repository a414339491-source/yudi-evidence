#!/usr/bin/env python3
"""Build merged keyboard/USB device-probe inventory. Offline text only.

No MMIO/I2C/RPMh/SPMI access, no device, nothing compiled into a probe.
All batches UNAPPROVED; each needs Tom's separate approval.
Sources are in-case reports only (see report.txt); no address/voltage guessed.
"""
import json, pathlib
HERE = pathlib.Path(__file__).parent
items = []
def add(**k):
    k.setdefault("approval", "UNAPPROVED")
    k.setdefault("addr", None); k.setdefault("window", None)
    k.setdefault("depends_on", []); k.setdefault("conflicts", [])
    items.append(k)

TRY = ("读前刷 try 行;挂死=停、不重试、不扩大,try 行点名定位,保留已读部分,"
       "解析器报 incomplete+hung_at")
MMIO_GATE = "映射属性/EL/XPU/try真刷屏在批准文逐项定(在案未证);一窗一跑"

# --- B P0 VBUS: 3 conditions, <=8 observation lines total (usb-probe 2e) ---
for cond, note in [("no-peripheral","基线"),
                   ("peripheral","已知低功耗外设;插外设本身改状态/充电协商"),
                   ("charger","充电协商态")]:
    add(id=f"usb_vbus_{cond.replace('-','_')}", device="USB VBUS(外部)",
        field=f"vbus cond={cond} mV/mA/online", read="外部表/USB测试器观测,无SoC事务;三条件合计<=8行",
        level="纯观测", batch="p0-vbus",
        prereq=f"usb-gates⑤负结果(AP DT无VBUS脚,ADSP候选);{note};force-host不作条件",
        hang="无SoC事务不挂机;读数异常照记(anomaly不丢),不重试插拔扩大",
        parser="USBP vbus",
        conflicts=([] if cond=="no-peripheral" else
          ["C9:外设/充电可能改变USB钟/GDSC态;批准文须定GCC基线在插外设前采,或明标条件一致,不许把污染快照当ABL基线"]))

# --- GCC merged: USB 28 (usb_probe_design GCC_FIELDS, order kept) + SE13 6 ---
GCC_USB = [
 ("gdscr",0x49004,"S","USB GDSC ABL电源域态;窗内唯一S直证地址,打头"),
 ("gpll0_mode",0,"M","OUTCTRL/LOCK_DET"),("gpll0_opmode",4,"M","RUN否"),
 ("gpll0_l_val",0x10,"M","L[15:0]"),("gpll0_alpha",0x14,"M","alpha16b,高位=anomaly"),
 ("gpll0_user_ctl",0x18,"M","postdiv码[13:10]"),("gpll0_vote",0x62018,"M","GPLL0投票BIT0"),
 ("cbcr_master",0x49018,"M","ABL钟态"),("cbcr_sleep",0x49020,"M","ABL钟态"),
 ("cbcr_mock_utmi",0x49024,"M","ABL钟态"),("cbcr_cfg_noc",0x49084,"M","ABL态+HWCG BIT1"),
 ("cbcr_aggre",0x49088,"M","ABL态+HWCG BIT1"),("clkref_en",0x9C00C,"M","clkref BIT0"),
 ("rcg_master_cmd",0x49028,"M","root off/update"),("rcg_master_cfg",0x4902C,"M","src/hid/mode"),
 ("rcg_master_m",0x49030,"M","M原值"),("rcg_master_n",0x49034,"M","N原值"),
 ("rcg_master_d",0x49038,"M","D原值"),("rcg_mock_cmd",0x49040,"M","mock UTMI root"),
 ("rcg_mock_cfg",0x49044,"M","mock src/hid"),("mock_postdiv",0x49058,"M","原值,解码未证"),
 ("bcr_usb30_prim",0x49000,"M","复位BIT0"),("bcr_qusb2phy",0x22000,"M","PHY复位"),
 ("se5_27610",0x27610,"M","SE5分支态(按偏移命名,CBCR认定仅范式)"),
 ("se5_rcg_cmd",0x27618,"M","SE5 RCG cmd(DFS件;不读DFSR)"),
 ("se5_m_ahb_halt",0x27004,"M","wrap0 m-AHB halt"),("se5_s_ahb_halt",0x27008,"M","wrap0 s-AHB halt"),
 ("qup_vote_shared",0x62008,"M","共享投票:USB SE5 BIT15/AHB BIT6,7 + 键盘SE13 BIT27/AHB BIT20,21"),
]
SE13_GCC = [
 ("se13_branch_cbcr",0x28610,"wrap1 S5 branch CBCR"),
 ("se13_rcg_cmd",0x28618,"SE13 RCG CMD"),("se13_rcg_cfg",0x2861C,"SE13 RCG CFG(CMD+4)"),
 ("se13_rcg_dfsr",0x2862C,"SE13 DFSR(CMD+0x14,BIT0)"),
 ("se13_m_ahb_cbcr",0x28004,"wrap1 M-AHB CBCR"),("se13_s_ahb_cbcr",0x28008,"wrap1 S-AHB CBCR"),
]
for name,off,src,ans in GCC_USB:
    add(id=name, device="GCC 0x100000/0x1f4200", field=f"{name} @{off:#x} ({ans})",
        read="32b普通load一次,原值出,机上不解码过滤", level="普通读", batch="p1a-gcc-merged",
        addr=0x100000+off, window="gcc",
        prereq=f"usb-probe-2e表 src={src}(S原厂/M主线一源);{MMIO_GATE}",
        hang=("GDSCR挂=全停(怪窗口/映射,不怪M偏移),其余批不跑;"+TRY if name=="gdscr" else TRY),
        parser="USBP try + USBP reg (schema须升版:28->34)",
        conflicts=(["C1:与键盘vote同寄存器,只读一次同快照供两线;共享页单主(low_io),探针零RMW",
                    "C2:GCC同窗合并"] if name=="qup_vote_shared" else ["C2:GCC同窗合并"]))
for name,off,ans in SE13_GCC:
    add(id=name, device="GCC 0x100000/0x1f4200", field=f"{name} @{off:#x} ({ans})",
        read="32b普通load一次,原值出", level="普通读", batch="p1a-gcc-merged",
        addr=0x100000+off, window="gcc",
        prereq=f"keyboard-se13:原厂时钟ID 0x72/0x88/0x89=公开gcc-sm8450同表(非真机实测);{MMIO_GATE}",
        hang=TRY, parser="USBP try + USBP reg (schema须升版:28->34)",
        conflicts=["C2:GCC同窗合并"]+(["C3:USB排除DFSR只辖USB无DFS路径的RCG;SE13是DFS件且偏移在案,不冲突,SE5 DFSR仍不加"] if "dfsr" in name else []))

# --- SE13 GENI: separate window, conditional on GCC clocks-on ---
for name,off,ans in [("se13_geni_ser_m_clk_cfg",0x48,"SER_M_CLK_CFG"),
                     ("se13_geni_if_disable_ro",0x64,"IF_DISABLE_RO bit0"),
                     ("se13_geni_fw_revision_ro",0x68,"FW_REVISION_RO proto[15:8]=3门"),
                     ("se13_geni_scl_counters",0x278,"SCL_COUNTERS")]:
    add(id=name, device="SE13 GENI i2c@a94000/0x4000", field=f"{ans} @{off:#x}",
        read="32b普通load一次,原值出;在案语义无clear-on-read(未真机证)",
        level="普通读", batch="k1b-se13-geni", addr=0xA94000+off, window="se13",
        prereq="原厂SE13基址/SPI358/gpio48,49;公开GENI偏移(se13_clock.h);"
               "硬前置:p1a快照证SE13 branch+M/S AHB钟开着,否则整批不跑(承SE5 GENI无钟读无意义也不安全);"+MMIO_GATE,
        hang=TRY+";本窗挂不回头重试GCC", parser="KBP try + KBP reg (新行型,须与探针同批并入解析器)",
        depends_on=["p1a-gcc-merged:se13 clocks on"],
        conflicts=["C5:SE5 GENI偏移不在案,不借SE13偏移平移;CLK_SEL 0x7c不在原快照清单,不擅加"])

# --- SMMU ---
for name,off,ans in [("smmu_idr0",0x20,"stream matching/EXIDS/几何"),
                     ("smmu_idr1",0x24,"banks/groups")]:
    add(id=name, device="apps SMMU 0x15000000/0x100000", field=f"{name} @{off:#x} ({ans})",
        read="32b普通load一次,原值出,机上不盲解位", level="普通读", batch="p1b1-smmu-idr",
        addr=0x15000000+off, window="smmu",
        prereq="usb-probe-2e④/ufs-smmu v1;DT groups=120不是硬件证明;"+MMIO_GATE,
        hang=TRY, parser="USBP try + USBP reg",
        conflicts=["C8:SMMU三线共享 USB SID0/UFS 0xe0/键盘qupv3_1 0x43,同一快照"])
for name,base in [("smmu_smr_n",0x800),("smmu_s2cr_n",0xC00)]:
    add(id=name, device="apps SMMU 0x15000000/0x100000",
        field=f"{name} @{base:#x}+n*4, n<N<=120 全组原值",
        read="逐组32b load;N由IDR离线定,机上不做valid过滤(过滤=猜解码)",
        level="普通读", batch="p1b2-smmu-smr", addr=0x15000000+base, window="smmu",
        prereq="p1b1 IDR原值+离线定N(上限120,SMR不重叠S2CR);转录上限242行11页须预算;"+MMIO_GATE,
        hang=TRY+"(try到组号)", parser="USBP try + USBP smmu-grp",
        depends_on=["p1b1-smmu-idr","offline N"],
        conflicts=["C8:同一快照答USB SID0/UFS 0xe0/键盘0x43;TCU/TBU/CB不加窗"])

# --- CMD DB merged union: USB10 + QUP1 + SN3(presence) = 12 names ---
add(id="cmddb_head", device="CMD DB 0x80860000/0x20000", field="head version/magic/FNV/两遍一致",
    read="整区128KiB读两遍进RAM逐字节比对,不一致即弃;机上有界抽取不倾倒不写存储",
    level="普通读", batch="p1c-cmddb-merged", addr=0x80860000, window="cmddb",
    prereq="原厂aop_cmd_db_region S;映射WC/NC未证+ABL后可达性/EL+两块128KiB RAM,批准文定;复用se13_cmddb界检",
    hang=TRY+";界检失败只出cdb-error停,不出半份猜值", parser="USBP cdb-head / cdb-error (schema须升版:n 10->12)",
    conflicts=["C4:USB/键盘同区同两遍读,只跑一次"])
add(id="cmddb_rsc_8", device="CMD DB 0x80860000/0x20000", field="8个rsc头 slv/hdr_off/data_off/cnt/ver",
    read="同上两遍快照内抽取,全部offset/cnt对0x20000界检", level="普通读",
    batch="p1c-cmddb-merged", addr=0x80860000, window="cmddb",
    prereq="keyboard-cmddb格式(公开P);重名拒/未知slave拒", hang="界检失败cdb-error停,不出半份",
    parser="USBP cdb-rsc", depends_on=["cmddb_head identical"], conflicts=["C4:同区只跑一次"])
NAMES = [("ldob5","USB hsphy轨"),("ldoc10","USB轨"),("smpb10","USB/repeater vdd18"),
         ("ldob2","USB/repeater vdd3"),("QUP1","键盘core(键盘独有,USB原表无)"),
         ("SN2","重叠:USB aggre1+键盘A1 config/DDR"),("SN0","重叠"),("SH0","重叠"),
         ("MC0","重叠"),("ACV","重叠"),("CN0","USB config独有"),
         ("SN3","键盘collect在否核查;A1定案后永不必需/永不入计划,仅证伪A2形")]
for nm,why in NAMES:
    add(id=f"cmddb_{nm}", device="CMD DB 0x80860000/0x20000",
        field=f"{nm} addr/len/aux<=16B+截断旗 ({why})",
        read="两遍一致快照内有界抽取;缺席照记absent不猜;CXO名不在案不加;电压不入件",
        level="普通读", batch="p1c-cmddb-merged", addr=0x80860000, window="cmddb",
        prereq="usb-gates③BCM名/四轨 + keyboard A1六名QUP1/SN2/SN0/SH0/MC0/ACV(31/31);条目!=轨态/电压/票值",
        hang="界检/重名失败cdb-error停", parser="USBP cdb-ent/cdb-absent + cdb-aux",
        depends_on=["cmddb_head identical"],
        conflicts=["C4:五名SN2/SN0/SH0/MC0/ACV去重;n 10->12解析器升版",
                   "C7:CMD DB条目不是运行期轨电压"])

# --- Write-isolated keyboard ROM batch (hard-blocked today) ---
KB_GATES = ("L13C工作电压实据(当前硬缺,init2.7V/2.700-3.544V约束不许冒充=0写)"
            "+L12C/L13C上电确认(共供DSI,不改压不关轨不写RPMh)+QUP core ICC"
            "+gpio48/49 pinctrl固件确认+FW proto=3/IF_DISABLE=0+批文写明100k或400k"
            "+键盘吸附在位记录;只读轮全部落袋后单独跑")
add(id="kb_clock_bringup_writes", device="GCC+SE13 GENI", field="时钟bring-up写序列(se13_clock同序列)",
    read="非读:AHB投票/RCG或DFS选级/branch/CLK_CFG/SCL写;DFS开不重编RCG",
    level="含写", batch="w-kb-rom", prereq=KB_GATES,
    hang="任一硬门缺=KB skipped整项不跑;有界轮询超时即停,不重试不扩大",
    parser="KB skipped <reason> / KB snapshot(原设计行型;bringup专行待批文定)",
    depends_on=["p1a-gcc-merged","k1b-se13-geni","p1c-cmddb-merged"],
    conflicts=["C1:vote RMW碰共享寄存器,写批与USB只读批绝不同跑;须保USB SE5/AHB位",
               "C7:L13C/L12C共供DSI"])
for nm,cmd,ans in [("kb_rom_id","{0x5c,0x04}","id(候选0xc8,803=WN8030未证)"),
                   ("kb_rom_state","{0x5c,0x05}","state")]:
    add(id=nm, device="Nanosic 803 GENI I2C 0x4c", field=f"ROM {ans}",
        read=f"I2C写命令字节{cmd}再读,各一次;不发头/数据/verify0x08/boot0x09/控制0x21,23,25,2e,不上传固件",
        level="含写", batch="w-kb-rom", prereq=KB_GATES+";YUDI_PROBE_KEYBOARD_ROM_ID默认0",
        hang="超时即停报M_IRQ原值;id!=0xc8照实打印不是重试理由,定案回Tom/Dot",
        parser="KB rom_id=.. state=.. m_irq=.. / KB skipped",
        depends_on=["kb_clock_bringup_writes"],
        conflicts=["含写隔离:绝不混入严格只读默认构建/只读批"])

# --- No-batch blocked (no line type by design) ---
BLOCKED = [
 ("i2c_ack_4f_repeater","NXP repeater 0x4f (SE5)","ACK在否","含写",
  "GENI配置+传输命令写,START/地址可能唤醒/锁存未识别料号;料号PTN3222仅候选"),
 ("i2c_ack_42_fsa4480","fsa4480 0x42 (SE5)","ACK在否","含写",
  "同总线;是否在USB2路未证,ACK也不证在路"),
 ("pm8350c_gpio7_level","pm8350c gpio7","repeater reset电平","含写",
  "SPMI仲裁器命令写,不是load"),
 ("adsp_charger_glink","ADSP charger/UCSI glink","服务在否","副作用读",
  "开通道即事务,我方链客户端行为未知;VBUS是唯一可观测后果"),
 ("usb_rail_state_rpmh","USB四轨/CXO RPMh","轨态/投票态","副作用读",
  "TCS/RSC所有权+XPU未证;按副作用读管控(语义未证),别家drv窗不碰"),
 ("se5_geni_status","SE5 GENI i2c@994000","GENI状态","普通读",
  "偏移不在案不猜;且须p1a先证SE5钟开"),
 ("tlmm_gpio206_207","TLMM 0xf000000","gpio206/207脚位","普通读","脚位状态偏移不在案"),
 ("dwc3_phy_qscratch","DWC3/QUSB2PHY/QSCRATCH","控制器/PHY寄存器","副作用读",
  "GDSC/钟/AHB2PHY未知;中断clear-on-read未证,按副作用读管控"),
 ("smmu_tcu_tbu_cb","SMMU TCU/TBU/CB/ACTLR","故障/CB态","副作用读",
  "ufs-smmu v1不加窗;CB几何/故障语义未证"),
 ("kb_reset_gpio_timing","Nanosic reset83/sleep42","reset时序","含写",
  "首轮不reset;sheng低10ms是他机值yudi未证,批文单列才谈"),
 ("kb_raw_frames","Nanosic 803 0x4c","原始68B帧/帧循环","含写",
  "GENI命令写+可能控制命令;原探针项明写不读帧循环,ROM id定案后另案"),
 ("kb_regulator_readback","L13C ldoc13/L12C ldoc12","运行期轨电压/状态回读","副作用读",
  "电压报告:另批只读实据候选,但通道(RPMh/SPMI)与语义未设计未证,不猜地址;与USB轨态同通道冲突C7"),
 ("kb_tlmm_pins","TLMM 0xf000000","gpio48/49/50/83/46/42脚位","普通读",
  "脚位状态偏移不在案;与USB206/207同窗C6,将来一窗一批"),
 ("kb_icc_rpmh_vote_state","QUP core ICC/RPMh","ABL既有投票态","副作用读",
  "TCS所有权/XPU未证;CMD DB只给addr/aux不给票态"),
]
for i,dev,fld,lvl,why in BLOCKED:
    add(id=i, device=dev, field=fld, read="不设计读法(见前置/阻断理由)", level=lvl,
        batch="NO-BATCH-BLOCKED", prereq=why+";须先有协议/料号/偏移/所有权实据再另案",
        hang="不上机,无挂死处置;不得以'只是读一下'偷渡", parser="NONE",
        conflicts=["C6:TLMM同窗"] if "tlmm" in i else (["C7:RPMh同通道/共轨"] if "rpmh" in i or "regulator" in i else []))

doc = {
 "schema":"yudi-probe-merged/1", "status":"UNAPPROVED - every batch needs Tom separate approval",
 "device":"Xiaomi Pad 6 Max 14 (yudi, SM8475) - NOT touched",
 "counts_note":"item=字段/参数化字段族(SMR[n]算1,VBUS按条件3,CMD DB按名12);XHCI ABI无探针字段不计项,见report",
 "batch_order":["p0-vbus","p1a-gcc-merged","k1b-se13-geni(conditional)",
                "p1b1-smmu-idr","offline N","p1b2-smmu-smr","p1c-cmddb-merged",
                "w-kb-rom(write-isolated, hard-blocked today)","NO-BATCH-BLOCKED"],
 "items":items}
(HERE/"inventory.json").write_text(json.dumps(doc,ensure_ascii=False,indent=1)+"\n")

lines=["# yudi 键盘/USB 真机探针总清单 (UNAPPROVED, DO NOT BOOT)","","键盘0/1、USB0/1、可刷0/1。离线合并,未碰Pad,零MMIO/I2C/RPMh/SPMI访问,",
 "默认不编入任何探针,不改在用探针v2.1/解析器路径。**每一批上机均须Tom单独批准,本清单不是批准。**","",
 f"总项 {len(items)};批次序: "+" -> ".join(doc["batch_order"]),"",
 "| id | 设备 | 字段 | 读法 | 等级 | 前置证据 | 批准批次 | 挂死处置 | 解析器行型 |",
 "|---|---|---|---|---|---|---|---|---|"]
for it in items:
    row=[it["id"],it["device"],it["field"],it["read"],it["level"],it["prereq"],
         it["batch"]+" UNAPPROVED",it["hang"],it["parser"]]
    lines.append("| "+" | ".join(x.replace("|","/") for x in row)+" |")
lines += ["","## 去重与冲突 (C1-C9, 逐项 conflicts 字段见 inventory.json)","",
 "- C1 共享投票 0x162008:USB SE5 BIT15/AHB6,7 与键盘 SE13 BIT27/AHB20,21 同寄存器,只读一次;写批 RMW 须保对方位且绝不与只读批同跑。",
 "- C2 GCC 同窗:USB 28+SE13 6=34 一窗一批,GDSCR 打头挂则全停;代价是 USBP schema 必须升版(原解析器硬核 n=28),在用 v2.1 拒未知行,新行型与探针同批并入,本轮不改在用路径。",
 "- C3 DFSR:USB 排除只辖无 DFS 路径的 USB RCG;SE13 DFSR 在案入表;SE5 DFSR 仍不加。",
 "- C4 CMD DB 同区:USB10名 ∪ 键盘QUP1/SN3 =12,五名 SN2/SN0/SH0/MC0/ACV 去重,两遍读只跑一次;n 10->12 升版。SN3 仅在否证伪,永不入 A1 计划。",
 "- C5 GENI 顺序:SE13 GENI 独立窗且条件批——p1a 证钟开才跑;SE5 GENI 偏移不在案,不借 SE13 平移。",
 "- C6 TLMM 同窗 0xf000000:USB 206/207 与键盘 48/49/50/83/46/42 偏移全缺,补齐后一窗一批。",
 "- C7 rail/RPMh:L13C/L12C 共供 DSI(不改压不关轨);USB 四轨与键盘轨不重叠但 RPMh 通道同;CMD DB 条目 != 轨态/电压/票值。",
 "- C8 SMMU 三线共享:同一快照答 USB SID0、UFS 0xe0、键盘 qupv3_1 0x43。",
 "- C9 顺序污染:P0 插外设/充电可能改 USB 钟/GDSC 态,批准文须定 GCC 基线条件;IDR->离线N->SMR;GCC->GENI->(硬门齐才)写批;CMD DB 不解 L13C 电压。",
 "- XHCI ABI(门⑥):无探针字段可答,不计项不凑数。",""]
(HERE/"merged-list.md").write_text("\n".join(lines)+"\n")
print(len(items))
