# Q6 华星型号核对清单

## 202611 本期待办

只按主项目 `rawdata/` 下的 202611 IFIR、RA 两份 CSV 筛选，共 162 个不同 PN。**本期原 27 个待办中 5 个已确认 Touch 排除，现需补全型号的 NB 料号 22 个**。可按编号或 PN 分批回复，例如「01 确认」或「PN = 完整型号」。

- [x] `SD10Q67046` → `MNE007JA1-1`。用户已确认，已按 LTPS、14.0 英寸、WUXGA 归入型号统计。
- [x] 2026-12-17 确认历史编号 21、25 为 Touch 贴合产品。两颗均按 PN 排除，不计入 LTPS 或 LCD，无需补面板型号。

| 本期任务 | 清单编号 | 数量 |
| --- | --- | ---: |
| 补主料型号 | 01–07 | 7 |
| 补 FRU 备件型号 | 10–14 | 4 |
| 补 MECH_ASM 总成对应的面板型号 | 26–40 | 11 |
| 另核版本尾码 | 58–59 | 2 |
| Chromebook 备查，不计入 NB | 63–64 | 2 |

编号 12、29、37、38、39 已按 Touch 排除，无需求型号；剩余 7 + 4 + 11 = 22 个补型号任务。

其余编号仅保留先前记录，本轮暂缓。下方沿用原编号，来源为“本期”或“两期”的行属于 202611。旧表候选仅供人工核实，未用于本期计算。

## 原清单及编号说明

原清单共 55 个待补型号的 NB 料号，其中主料 7 个、FRU 18 个、总成 30 个。本期出现 27 个，另 28 个只在历史出现。按 2026-12-17 规则复核：14 个为 Touch 贴合产品（已排除，不补型号），31 个为 5 开头 PENDING，10 个按旧料号规则暂归 LTPS；后两类共 41 个尚未并入具体型号。

另列 2 个原待查供应商（56 已按 Lab 标识排除，57 仍待查）、5 个缺版本尾码、2 个仅用于 Chromebook 的料号。已标明 HKC 的 `5D11F52371` 不在此清单中。

“本期”对应 202611 原始导出，“历史”对应 Y26 定稿明细，“两期”表示两处均有。候选来自工作区 IFIR 目录的 `PN.xlsx`、`PN对应.xlsx`，按 PN 精确匹配。横线表示未找到完整候选。旧表信息未写入正式规则。

## 主料（7）

可先确认这 7 个主料。

| 编号 | PN | 来源 | 原始描述 | 旧表候选 | 状态 |
| --- | --- | --- | --- | --- | --- |
| 01 | `SD10Q67019` | 两期 | `DISPLAY CSOT 14 UHD 500nit` | `MNE001EA1-1` | 待核 |
| 02 | `SD10Q67023` | 两期 | `DISPLAY CSOT 15.6 UHD IPS AG` | `MNF601EA1-1` | 待核 |
| 03 | `SD10Q67037` | 两期 | `DISPLAY CSOT 13.0 2K 2160x1350` | `MND007ZA1-2` | 待核 |
| 04 | `SD10Q67049` | 两期 | `DISPLAY CSOT 14.0 WQUXGA Glare` | `MNE007ZA1-2` | 待核 |
| 05 | `SD10Z34913` | 两期 | `DISPLAY CSOT 14.0 UHD AG 500nit` | `MNE001EA1-4` | 待核 |
| 06 | `SD11A22510` | 两期 | `DISPLAY CSOT 13.3 QHD bent` | `MND307DA1-4` | 待核 |
| 07 | `SD11C95780` | 两期 | `DISPLAY CSOT 14.0 UHD IPS 2.4t` | `MNE001EA1-5` | 待核 |

## FRU 备件（18）

本期核查 10–14。08、09 仅在历史出现，暂缓核对。

| 编号 | PN | 来源 | 原始描述 | 旧表候选 | 状态 |
| --- | --- | --- | --- | --- | --- |
| 08 | `5D11C95916` | 历史 | `DISPLAY 16WQXGAAGsRGB100% 500nFCC-CSOT` | `MNE007QS5-1` | 待核 |
| 09 | `5D11P79762` | 历史 | `DISPLAY CSOT 13.3 WUXGA AG` | `MND307QS3-1` | 待核 |
| 10 | `5D10V82423` | 两期 | `DISPLAY CSOT 16.0 WQXGA IPS AG` | `MNG007DA1-C` | 待核 |
| 11 | `5D11C95884` | 两期 | `DISPLAY 15.64KIPS600100%HDR400NRFCC-CSOT` | `MNF601EA1-1` | 待核 |
| 12 | `5D10S39795` | 本期 | `DISPLAY LCD MODULE W 82RA LB+CSOT 2.5K` | — | 已按 Touch 排除 |
| 13 | `5D10S39798` | 两期 | `DISPLAY LCD Module  L 82SX  CSOT` | — | 待核 |
| 14 | `5D10S40150` | 两期 | `DISPLAY LCD module L83HM CSOT TCON2` | — | 待核 |
| 15 | `5D10V82415` | 历史 | `DISPLAY CSOT 13.3 WUXGA AG` | `MND307JA1-2` | 待核 |
| 16 | `5D10V82429` | 历史 | `DISPLAY CSOT 15.6 UHD IPS AG` | `MNF601EA1-8` | 待核 |
| 17 | `5D11C95781` | 历史 | `DISPLAY FRU CSOT 14.0 UHD IPS 2.4t` | `MNE001EA1-5` | 待核 |
| 18 | `5D10S39895` | 历史 | `DISPLAY LCDMODULEL82TL T LB+CSOT &GULE` | — | 已按 Touch 排除 |
| 19 | `5D10S39979` | 历史 | `DISPLAY LCD module L83BY touch CSO` | — | 已按 Touch 排除 |
| 20 | `5D10S40055` | 历史 | `DISPLAY LCD Module CSO 8.8 WT 83E1` | — | 待核 |
| 21 | `5D10S40168` | 历史 | `DISPLAY LCD MODULE W 21SG Lab+CSOT` | — | 已确认 Touch，排除 |
| 22 | `5D10V82540` | 历史 | `DISPLAY CSOT 14.0 WUXGA AG` | — | 待核 |
| 23 | `5D11C95907` | 历史 | `DISPLAY FRU 15.6UHD IPSAGNTsRGB FCC-CSOT` | — | 待核 |
| 24 | `5D11C95951` | 历史 | `DISPLAY FRU DISPLAY 14.5WQXGANTFCCCSO` | — | 待核 |
| 25 | `5T51U36693` | 历史 | `TOUCHPANEL FRU SLC CSO 140FT211DF OCA` | — | 已确认 Touch，排除 |

## MECH_ASM 总成（30）

请填写面板型号。如一个总成对应多种面板，请附适用条件。

| 编号 | PN | 来源 | 原始描述 | 旧表候选 | 状态 |
| --- | --- | --- | --- | --- | --- |
| 26 | `SM10U60249` | 两期 | `MECH_ASM 2K_CSOT_IR&HD_HPD_Black` | `MND007ZA1-2` | 待核 |
| 27 | `SM10Y98204` | 两期 | `MECH_ASM WUXGA IR HPD BK CSOT` | `MNE007JA1-1` | 待核 |
| 28 | `5M10V75661` | 两期 | `MECH_ASM 16"WUXGA,AG,HYB,CSOT` | — | 待核 |
| 29 | `5M11C41109` | 两期 | `MECH_ASM 14"WUXGA,AG,MIPI,CV,GY,LBO/CSOT` | — | 已按 Touch 排除 |
| 30 | `5M11C53207` | 两期 | `MECH_ASM 14"WUXGA,IR,BK,CSOT` | — | 待核 |
| 31 | `5M11C53211` | 两期 | `MECH_ASM 14"WUXGA,HD,BK,CSOT` | — | 待核 |
| 32 | `5M11C53222` | 两期 | `MECH_ASM 14"WQUXGA,IR,Woven,HDR,CSOT` | — | 待核 |
| 33 | `5M11H44088` | 两期 | `MECH_ASM 14"WUXGA,Hybrid,BK,CSOT` | — | 待核 |
| 34 | `5M11H44096` | 两期 | `MECH_ASM 14"WUXGA,FHD,RGB,BK,CSOT` | — | 待核 |
| 35 | `5M11H44117` | 两期 | `MECH_ASM 14"WQUXGA,RGB+IR,CV,Wov,CSOT` | — | 待核 |
| 36 | `5M11H95211` | 两期 | `MECH_ASM 13.3WUXGA,FHD,HybIR,GY,CSOT` | — | 待核 |
| 37 | `5M11L17673` | 两期 | `MECH_ASM FRU12.2WU MT 50%NTSC Laibao+CSO` | — | 已按 Touch 排除 |
| 38 | `5M11P35312` | 两期 | `MECH_ASM 14.0WUXGA,AG MT LP,FHD,Lbo+CSOT` | — | 已按 Touch 排除 |
| 39 | `5M11S29872` | 两期 | `MECH_ASM FRU ASM TM 5MIR CSOT+Lab,Abby` | — | 已按 Touch 排除 |
| 40 | `SM11L30552` | 两期 | `MECH_ASM 13.0"2160x1350AGIRHybMICBK,CSOT` | — | 待核 |
| 41 | `5M10V75663` | 历史 | `MECH_ASM 16"WUXGA,AR,TP,HYB,MUT/CSOT` | — | 待核 |
| 42 | `5M11B60020` | 历史 | `MECH_ASM 14"WQUXGA,AR,IR,GY,LBO/CSOT` | — | 已按 Touch 排除 |
| 43 | `5M11H62194` | 历史 | `MECH_ASM 14WUXGA AG MT FHDIR MC LAI/CSOT` | — | 待核 |
| 44 | `5M11H62200` | 历史 | `MECH_ASM 14 WUXGA AG MT FHD MC LAI/CSOT` | — | 待核 |
| 45 | `5M11H62536` | 历史 | `MECH_ASM 14"WUXGA 400n,FHDHybrid,BK CSOT` | — | 待核 |
| 46 | `5M11H95222` | 历史 | `MECH_ASM 13.3WUXGA,TCH,HybIR,VL,Mut+CSOT` | — | 待核 |
| 47 | `5M11L64810` | 历史 | `MECH_ASM WUXGA LP 5MPBIR BK MUT+CSOT` | — | 待核 |
| 48 | `5M11M05717` | 历史 | `MECH_ASM 16,WUXGA,TCH,HybIR,Mutto/CSOT` | — | 待核 |
| 49 | `5M11N61052` | 历史 | `MECH_ASM WUXGA_FHD IR_BK_CSOT` | — | 待核 |
| 50 | `5M11N61079` | 历史 | `MECH_ASM WUXGA_AR_TCH_FHD IR_CSOT+Mt` | — | 待核 |
| 51 | `5M11P35310` | 历史 | `MECH_ASM 14.0WUXGA,AR MT LP,FHD,Lbo+CSOT` | — | 已按 Touch 排除 |
| 52 | `5M11Q32459` | 历史 | `MECH_ASM 14.0WUXGA,AR,FHD,Lbo+CSOT,WL/WL` | — | 已按 Touch 排除 |
| 53 | `5M11R91395` | 历史 | `MECH_ASM ASM Touch module 12.2" Lab+CSOT` | — | 已按 Touch 排除 |
| 54 | `5M11S53577` | 历史 | `MECH_ASM ARAS 400N TS 5MP IR BK-CSOT+MT` | — | 待核 |
| 55 | `5M11S53580` | 历史 | `MECH_ASM AG 400N TS 5MP IR BK-CSOT+LB` | — | 已按 Touch 排除 |

## 原待查供应商（2）

编号 56 已按 Lab（莱宝）标识归 Touch 排除；编号 57 仍待核实厂商，属于华星再补型号。

| 编号 | PN | 来源 | 原始描述 | 旧表候选 | 状态 |
| --- | --- | --- | --- | --- | --- |
| 56 | `5M11H44112` | 历史 | `MECH_ASM 14"WQUXGA,TCH,RGBIR,CV,Wv,Lb+CS` | — | 已按 Touch 排除 |
| 57 | `5M11H62180` | 历史 | `MECH_ASM ASM YG 1W 2.0T IR BK L13 CST+ M` | — | 待核 |

## 仅缺版本尾码（5）

已有型号族，暂按原描述保留，请补充连字符后的版本。

| 编号 | PN | 来源 | 原始描述 | 旧表候选 | 状态 |
| --- | --- | --- | --- | --- | --- |
| 58 | `5D11P49501` | 两期 | `DISPLAY FRU CSO MNG007DA6 16WQX Color` | — | 待核 |
| 59 | `5D11U65111` | 两期 | `DISPLAY FRU CSO MNE507ZA2 14.5 3K FCC` | — | 待核 |
| 60 | `5D11L55842` | 历史 | `DISPLAY FRU MNG007DA1 16WQX CSO FCC2` | `MNG007DA1-N` | 待核 |
| 61 | `5D11N43581` | 历史 | `DISPLAY FRU MNG007ZA1 16 3.2K CSO FCC2` | — | 待核 |
| 62 | `5D11S56743` | 历史 | `DISPLAY FRU CSW MNG007ZA1 16 3.2K Color` | — | 待核 |

## Chromebook 备查（2）

仅供料号维护，不计入 NB 汇总。

| 编号 | PN | 来源 | 原始描述 | 旧表候选 | 状态 |
| --- | --- | --- | --- | --- | --- |
| 63 | `5D10S40412` | 本期 | `DISPLAY LCD MODULE H 83HH CSOT` | `PNA957QT1-1` | 待核 |
| 64 | `5D11R88664` | 本期 | `DISPLAY LCD module H 82W2_Mutto+CSOT` | — | 待核 |

## 更新记录

- 2026-12-16 建立清单。后续按用户回复逐项登记确认日期、型号及必要的适用范围，保留原编号。已确认的一对一型号写入 `config/rules.yaml` 的 `model_overrides`，再刷新映射与报表。
- 2026-12-17 确认 Lab / Laibao / LB / LBO 均属莱宝 Touch；更新编号 12、18、19、29、37、38、39、42、51、52、53、55、56 状态、本期任务计数和原清单分类统计。
